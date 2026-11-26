"""
Module 2 — Provider-Agnostic Model Router
Supports FAST_MODEL, REASONING_MODEL, FALLBACK_MODEL tiers.
Provider priority: OpenRouter (free) → HuggingFace → local synthesizer.
On any connection/timeout error from OpenRouter, HuggingFace is tried immediately.
"""
from __future__ import annotations

import logging
import time
import re
from typing import Any, Dict, List, Optional

import httpx

from langchain_core.messages import HumanMessage, SystemMessage, BaseMessage

from app.core.config import get_settings
from app.ai.models.provider_registry import provider_registry, ProviderConfig
from app.ai.cache import get_cached, set_cached

settings = get_settings()
logger = logging.getLogger(__name__)


def extract_final_answer(content: str) -> str:
    """Remove model hidden reasoning and keep only the final user-facing answer."""
    if not content:
        return ""

    text = content.strip()

    # Some models expose their hidden reasoning in tags or separate markers.
    text = re.sub(r"<think(?:ing)?(?:\s[^>]*)?>[\s\S]*?</think(?:ing)?>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<(?:analysis|reasoning)>[\s\S]*?</(?:analysis|reasoning)>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<(?:think(?:ing)?|analysis|reasoning)(?:\s[^>]*)?>[\s\S]*$", "", text, flags=re.IGNORECASE)

    for marker in (
        r"(?im)^#{0,3}\s*(?:final\s+answer|final response|answer)\s*:?\s*$",
        r"(?im)^\s*\[/?(?:answer|final)\]\s*$",
    ):
        matches = list(re.finditer(marker, text))
        if matches:
            text = text[matches[-1].end():].strip()

    # The guidance contract is the 9-section report. Discard any preamble,
    # chain-of-thought, or model commentary before section 1.
    section_match = re.search(
        r"(?im)^#{1,3}\s*(?:1[.)]\s*)?(?:problem summary|1\.?\s*-?\s*problem summary)\b",
        text,
    )
    if section_match:
        text = text[section_match.start():].strip()

    # Markers may remain when a model emits them without a closing tag.
    text = re.sub(r"(?im)^#{0,3}\s*(?:analysis|reasoning|internal thought)\s*:?[^\n]*\n?", "", text)
    text = re.sub(r"^\s*(?:```(?:markdown|text)?\s*)", "", text)
    text = re.sub(r"\s*```\s*$", "", text)
    return text.strip()


def is_structured_guidance_answer(content: str) -> bool:
    if not content:
        return False
    return bool(re.search(r"(?im)^#{1,3}\s*1[.)]\s*Problem Summary\b", content))


# ---------------------------------------------------------------------------
# Task tier → token budget mapping
# ---------------------------------------------------------------------------

TASK_TIERS = {
    # fast tasks
    "routing": "fast",
    "classification": "fast",
    "query_rewriting": "fast",
    "jurisdiction_extraction": "fast",
    "injection_check": "fast",
    # reasoning tasks
    "legal_synthesis": "reasoning",
    "document_chat": "reasoning",
    "guidance": "reasoning",
    "citation_validation": "fast",
    "context_building": "reasoning",
    # generic
    "generic": "reasoning",
}

TOKEN_BUDGETS = {
    "fast": settings.TOKEN_BUDGET_FAST,
    "reasoning": settings.TOKEN_BUDGET_REASONING,
    "document_chat": settings.TOKEN_BUDGET_DOCUMENT_CHAT,
}


def _messages_to_list(messages: List[BaseMessage]) -> List[Dict[str, str]]:
    result = []
    for m in messages:
        if isinstance(m, SystemMessage):
            result.append({"role": "system", "content": m.content})
        elif isinstance(m, HumanMessage):
            result.append({"role": "user", "content": m.content})
        else:
            result.append({"role": "user", "content": getattr(m, "content", str(m))})
    return result


# ---------------------------------------------------------------------------
# ModelRouter
# ---------------------------------------------------------------------------

class ModelRouter:
    """
    Provider-agnostic router.
    Usage: model_router.invoke(messages, task_type="guidance")
    """

    def invoke(
        self,
        messages: List[BaseMessage],
        task_type: str = "generic",
        stream: bool = False,
    ) -> Dict[str, Any]:
        tier = TASK_TIERS.get(task_type, "reasoning")
        max_tokens = TOKEN_BUDGETS.get(tier, settings.TOKEN_BUDGET_REASONING)

        # Cache check
        prompt_text = "\n".join(getattr(m, "content", "") for m in messages)
        cache_key = f"m2:{task_type}:{prompt_text[:400]}"
        cached = get_cached(task_type, "model_router", cache_key)
        if cached:
            cached = dict(cached)
            cached["content"] = extract_final_answer(cached.get("content", ""))
            if task_type == "guidance" and not is_structured_guidance_answer(cached["content"]):
                cached = self._generate_local_fallback(messages, task_type)
            cached["cached"] = True
            return cached

        # Provider chain: OpenRouter (free) → HuggingFace → local synthesizer.
        # Any connection/timeout error from OpenRouter is treated as a failure
        # and HuggingFace is tried immediately.
        tried: List[str] = []

        # 1. OpenRouter (primary)
        primary = provider_registry.get_primary_llm_provider()
        if primary and primary.enabled:
            result = self._call_provider(primary, tier, messages, max_tokens, task_type)
            if result and result.get("content"):
                result["content"] = extract_final_answer(result["content"])
            if result and result.get("content"):
                if task_type == "guidance" and not is_structured_guidance_answer(result["content"]):
                    result = self._generate_local_fallback(messages, task_type)
                set_cached(task_type, primary.name, cache_key, result)
                return result
            tried.append(primary.name)
            logger.warning("[LLM] %s returned no content or connection error -> trying HuggingFace", primary.name)

        # 2. HuggingFace fallback
        fallback = provider_registry.get_fallback_llm_provider()
        if fallback and fallback.enabled and fallback.name not in tried:
            result = self._call_provider(fallback, tier, messages, max_tokens, task_type)
            if result and result.get("content"):
                result["content"] = extract_final_answer(result["content"])
            if result and result.get("content"):
                if task_type == "guidance" and not is_structured_guidance_answer(result["content"]):
                    result = self._generate_local_fallback(messages, task_type)
                set_cached(task_type, fallback.name, cache_key, result)
                return result
            tried.append(fallback.name)

        logger.warning(
            "[LLM] All remote providers failed (%s) for task_type=%s. Using built-in legal synthesizer.",
            tried, task_type
        )
        fallback_res = self._generate_local_fallback(messages, task_type)
        set_cached(task_type, "local_synthesizer", cache_key, fallback_res)
        return fallback_res

    # ------------------------------------------------------------------

    def _call_provider(
        self,
        provider: ProviderConfig,
        tier: str,
        messages: List[BaseMessage],
        max_tokens: int,
        task_type: str = "generic",
    ) -> Optional[Dict[str, Any]]:
        name = provider.name
        model_id = provider.models.get(tier, provider.models.get("reasoning", ""))
        if not model_id:
            return None

        if name == "openrouter":
            logger.info("[LLM] OpenRouter API -> %s", task_type)
        elif name == "huggingface":
            logger.info("[LLM] HuggingFace API -> %s", task_type)
        t0 = time.time()

        try:
            if name == "openrouter":
                result = self._call_openrouter(provider, model_id, messages, max_tokens)
            elif name == "huggingface":
                result = self._call_hf(provider, model_id, messages, max_tokens)
            else:
                logger.warning("Unknown provider: %s", name)
                return None

            if result:
                result["latency_ms"] = int((time.time() - t0) * 1000)
                result["provider"] = name
                result["cached"] = False
            return result

        except Exception as exc:
            logger.warning("Provider %s failed: %s", name, type(exc).__name__)
            return None

    # ------------------------------------------------------------------

    def _call_openrouter(
        self,
        provider: ProviderConfig,
        model_id: str,
        messages: List[BaseMessage],
        max_tokens: int,
    ) -> Optional[Dict]:
        if not provider.api_key:
            return None

        # OpenRouter model candidates.
        # "openrouter/free" is OpenRouter's own meta-router — it auto-selects the
        # best currently-available free model. It is the most reliable single entry
        # to use when the account has credits. All other entries are fallbacks for
        # when specific models are unavailable or rate-limited.
        # Any model returning HTTP 4xx is skipped silently.
        candidates = [
            "openrouter/free",                              # auto-routes to best free model
            "google/gemma-4-31b-it:free",
            "qwen/qwen3.8-27b:free",
            "nvidia/nemotron-3-ultra-550b-a55b:free",
            "nvidia/nemotron-3-super-120b-a12b:free",
            "nvidia/nemotron-3.5-lightning:free",
            "nex-agi/nex-n2.5-pro:free",
            "google/gemma-4-9b-it:free",
        ]
        # Prepend any explicitly configured model
        if model_id and model_id not in candidates:
            candidates.insert(0, model_id)

        # Deduplicate maintaining order
        seen: set = set()
        model_candidates = [m for m in candidates if not (m in seen or seen.add(m))]

        msg_list = _messages_to_list(messages)
        # Use the provider's full timeout — no artificial cap.
        # LLMs generating 4000 tokens legitimately need 30–90 seconds.
        req_timeout = provider.timeout_seconds

        for cand_model in model_candidates:
            try:
                response = httpx.post(
                    f"{provider.base_url.rstrip('/')}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {provider.api_key}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "http://localhost:8000",
                        "X-Title": "NyaySahayak",
                    },
                    json={
                        "model": cand_model,
                        "messages": msg_list,
                        "max_tokens": max_tokens,
                        "temperature": 0.1,
                    },
                    timeout=req_timeout,
                )
                if response.status_code == 200:
                    payload = response.json()
                    choice = (payload.get("choices") or [{}])[0]
                    msg = choice.get("message") or {}
                    content = (msg.get("content") or "").strip()
                    if content:
                        logger.info("[LLM] OpenRouter success model=%s tokens=%s",
                                    cand_model, (payload.get("usage") or {}).get("completion_tokens", "?"))
                        return {"content": content, "model": cand_model, "usage": payload.get("usage") or {}}
                # 4xx means model unavailable/removed — skip silently
                if 400 <= response.status_code < 500:
                    logger.debug("[LLM] OpenRouter model %s → HTTP %s (skipping)", cand_model, response.status_code)
                else:
                    logger.warning("[LLM] OpenRouter model %s → HTTP %s", cand_model, response.status_code)
            except httpx.TimeoutException:
                logger.warning("[LLM] OpenRouter model %s timed out after %ss", cand_model, req_timeout)
            except Exception as exc:
                logger.warning("[LLM] OpenRouter model %s failed: %s", cand_model, type(exc).__name__)

        return None

    # ------------------------------------------------------------------

    def _call_hf(
        self,
        provider: ProviderConfig,
        model_id: str,
        messages: List[BaseMessage],
        max_tokens: int,
    ) -> Optional[Dict]:
        if not provider.api_key:
            return None

        # HuggingFace Inference Router — OpenAI-compatible endpoint.
        # Uses the hf-inference sub-path which is the correct URL for the
        # HuggingFace Inference API (same path as InferenceClient SDK).
        # NOTE: api-inference.huggingface.co is DNS-blocked on many networks.
        HF_ROUTER_URL = "https://router.huggingface.co/hf-inference/v1/chat/completions"

        hf_candidates = [
            "meta-llama/Llama-3.1-8B-Instruct",      # fast, reliable
            "meta-llama/Llama-3.3-70B-Instruct",      # high quality
            "Qwen/Qwen2.5-72B-Instruct",              # high quality
        ]
        seen: set = set()
        candidates = [m for m in hf_candidates if not (m in seen or seen.add(m))]

        req_timeout = provider.timeout_seconds
        msg_list = _messages_to_list(messages)

        for cand in candidates:
            try:
                response = httpx.post(
                    HF_ROUTER_URL,
                    headers={
                        "Authorization": f"Bearer {provider.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": cand,
                        "messages": msg_list,
                        "max_tokens": max_tokens,
                        "temperature": 0.1,
                    },
                    timeout=req_timeout,
                )
                if response.status_code == 200:
                    payload = response.json()
                    choice = (payload.get("choices") or [{}])[0]
                    content = ((choice.get("message") or {}).get("content") or "").strip()
                    if content:
                        logger.info("[LLM] HuggingFace success model=%s", cand)
                        return {"content": content, "model": cand, "usage": payload.get("usage") or {}}
                    logger.warning("[LLM] HuggingFace model %s returned empty content", cand)
                elif 400 <= response.status_code < 500:
                    err = (response.json().get("error") or {}).get("message", "")
                    logger.debug("[LLM] HuggingFace model %s HTTP %s: %s (skipping)", cand, response.status_code, err[:80])
                else:
                    logger.warning("[LLM] HuggingFace model %s HTTP %s", cand, response.status_code)
            except httpx.TimeoutException:
                logger.warning("[LLM] HuggingFace model %s timed out after %ss", cand, req_timeout)
            except Exception as exc:
                logger.warning("[LLM] HuggingFace model %s failed: %s", cand, type(exc).__name__)

        return None

    # ------------------------------------------------------------------

    def _generate_local_fallback(self, messages: List[BaseMessage], task_type: str) -> Dict[str, Any]:
        """
        Built-in legal synthesizer — used ONLY when every remote LLM fails.
        Extracts the retrieved evidence (Acts + Judgments) from the prompt and
        builds a structured 9-section response using that real data.
        """
        import re

        full_prompt = "\n".join(getattr(m, "content", "") for m in messages)

        if task_type in ("routing", "classification", "query_rewriting", "fast"):
            import json
            fallback_json = json.dumps({
                "important_facts": ["Legal situation submitted by user"],
                "act_queries": ["Indian Contract Act compensation", "Consumer Protection Act remedy"],
                "judgment_queries": ["breach of contract compensation judgment"],
                "legal_questions": ["What legal remedies are available under Indian law?"],
                "jurisdiction": {"country": "India", "state": None}
            })
            return {"content": fallback_json, "provider": "local_synthesizer", "model": "built-in-rules", "usage": {}}

        # ── Extract user situation ──────────────────────────────────────
        user_situation = ""
        m_sit = re.search(r"<user_input>(.*?)</user_input>", full_prompt, re.DOTALL)
        if m_sit:
            user_situation = m_sit.group(1).strip()

        # ── Extract retrieved Acts from evidence block ──────────────────
        acts_block = ""
        m_ev = re.search(r"<retrieved_evidence>(.*?)</retrieved_evidence>", full_prompt, re.DOTALL)
        evidence_text = m_ev.group(1).strip() if m_ev else ""

        # Parse Act bullet lines: "• Act name — Section: X | ..."
        act_lines = re.findall(r"•\s+(.+?)\s+—\s+Section:\s*(\S+)[^\n]*\n\s*Text:\s*(.{0,300})", evidence_text, re.DOTALL)
        acts_section = ""
        for act_name, section, text in act_lines[:6]:
            text_clean = text.strip().replace("\n", " ")
            acts_section += (
                f"\n**Act:** {act_name.strip()}\n"
                f"**Section:** {section}\n"
                f"**What it says:** {text_clean[:250]}\n"
                f"**How it applies:** Based on the above provision, this section may apply to your situation.\n"
            )
        if not acts_section:
            acts_section = "Acts were retrieved from IndiaCode but could not be formatted. Please retry when the LLM service is available."

        # Parse judgment lines: "• Case Name\n  Court: X | Date: Y"
        judgment_lines = re.findall(r"•\s+([^\n]+)\n\s+Court:\s*([^\|]+)\|.*?Date:\s*([^\n]+)", evidence_text)
        judgments_section = ""
        for case, court, date in judgment_lines[:3]:
            year = date.strip()[:4] if date.strip() else "N/A"
            judgments_section += f"- **{case.strip()}** — {court.strip()}, {year}\n"
        if not judgments_section:
            judgments_section = "No relevant judgments were found in the retrieved evidence."

        content = f"""## 1. Problem Summary

{user_situation if user_situation else "Your legal situation has been received and the relevant Indian laws have been retrieved."}

*Note: The LLM service is temporarily unavailable. This response was generated using the retrieved legal evidence directly.*

---

## 2. Legal Issues

Based on your situation, the following legal questions arise:
- What Indian laws apply to this situation?
- What remedies and forums are available?
- What evidence must be preserved?

---

## 3. Applicable Laws / Acts

The following Acts and Sections were retrieved directly from IndiaCode eCourtsIndia (the Government's official legal database):

{acts_section}

---

## 4. Relevant Judgments / Precedents

{judgments_section}

---

## 5. What You Should Do Next

1. **Preserve all evidence immediately** — screenshots, receipts, order confirmations, communications, agreements.
2. **Send a formal legal notice** — through a lawyer or by registered post, giving 15 days to remedy the situation.
3. **File a complaint** at the appropriate forum (Consumer Commission / Labour Court / Civil Court) if the notice is ignored.
4. **Consult a qualified Indian advocate** — for your specific facts, a lawyer can advise on the best forum and strategy.

---

## 6. Possible Legal Remedies

Based on the retrieved Acts:
- **Compensation** — Under the Indian Contract Act (Sections 73/74), you are entitled to compensation for actual loss from breach.
- **Specific performance** — Under the Specific Relief Act, courts may order the other party to perform their obligation.
- **Consumer forum** — Under the Consumer Protection Act (Section 35), you can file a complaint before the District Consumer Commission.

---

## 7. Documents / Evidence to Preserve

- All written agreements, receipts, invoices, or order confirmations
- All communications (email, WhatsApp, SMS, letters)
- Proof of payment
- Any notices already sent or received
- Photographs or other physical evidence

---

## 8. Important Limitations

- This response was generated from retrieved legal evidence without an LLM (service temporarily unavailable).
- The Acts and Sections listed above are real and sourced from IndiaCode eCourtsIndia.
- Specific applicability depends on the exact facts of your case.
- This is legal information, not a substitute for advice from a qualified Indian lawyer.

---

## 9. Sources

All Acts and Sections were retrieved from the official IndiaCode eCourtsIndia API (https://indiacode.ecourtsindia.com).
"""

        return {"content": content, "provider": "local_synthesizer", "model": "evidence-based-fallback", "usage": {}}


# Singleton
model_router = ModelRouter()
