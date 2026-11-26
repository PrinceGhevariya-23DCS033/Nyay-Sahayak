"""
Module 2 — Guidance Engine  (v2 — fast + accurate)
====================================================
Pipeline (new):
1. Security: sanitize + trust-tier tag
2. Fast deterministic domain classification (no LLM call needed)
3. Parallel IndiaCode targeted API retrieval:
   - /{act}/section/{number}     → statutory text + inline judgments
   - /judgments?act=X&section=Y  → SC/HC precedents
4. Context building (evidence → structured prompt)
5. Single LLM call for synthesis  (OpenRouter → HF fallback → local)
6. Output guard
7. Structured response

Key improvements over v1:
- No LLM call to generate search queries (was the biggest latency source)
- Targeted section lookups instead of generic text search (much more accurate)
- Parallel API calls (was sequential in v1)
- In-memory TTL cache for repeated questions
- Fixed 'has_evidence' NameError from v1
- Removed redundant research refinement loop (was only adding latency)
"""
from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.ai.fast_legal_retriever import fast_legal_retriever, classify_domains
from app.ai.situation_analyzer import situation_analyzer
from app.ai.procedure_planner import procedure_planner
from app.ai.citation_validator import citation_validator
from app.ai.context_builder import context_builder
from app.ai.judgment_ranker import judgment_ranker
from app.ai.rag.document_rag import document_rag
from app.ai.models.model_router import model_router
from app.security.input_sanitizer import input_sanitizer
from app.security.output_guard import output_guard

settings = get_settings()
logger = logging.getLogger(__name__)


def _build_response(
    request_id: str,
    summary: str,
    domains: List[str],
    acts: List[Dict],
    rules: List[Dict],
    constitutional_refs: List[Dict],
    judgments: List[Dict],
    sources: List[Dict],
    confidence: float,
    questions_to_clarify: List[str],
    warnings: List[str],
    latency_ms: int,
    facts: Optional[Dict[str, Any]] = None,
    procedure_plan: Optional[Dict[str, Any]] = None,
    research_status: str = "NO_RESULTS",
) -> Dict[str, Any]:
    """Normalize all results into the Module 2 final response schema."""

    action_plan = (procedure_plan or {}).get("steps", [])

    legal_issues = [
        {"issue": domain.replace("_", " ").title(), "confidence": confidence}
        for domain in domains
    ]

    relevant_laws = []
    for a in acts:
        relevant_laws.append({
            "act": a.get("act_name", a.get("title", "")),
            "section": str(a.get("section", "")),
            "relevance": a.get("heading", "Retrieved from India Code"),
            "source": a.get("source_name", "IndiaCode eCourtsIndia"),
            "url": a.get("url", ""),
            "status": a.get("version_status", "current"),
        })

    judgment_list = []
    for j in judgments:
        judgment_list.append({
            "case_name": j.get("case_name", ""),
            "court": j.get("court", ""),
            "date": j.get("date", ""),
            "citation": j.get("citation", ""),
            "why_relevant": j.get("why_relevant", ""),
            "source_url": j.get("source_url", ""),
            "relevance_score": float(j.get("relevance_score", 0.0)),
        })

    limitations = [
        "This is legal information, not legal advice. Consult a qualified Indian lawyer for your specific situation.",
        "Retrieved legal sources may not reflect the most recent amendments. Always verify with the official Gazette.",
    ]
    if warnings:
        limitations.extend(warnings)

    return {
        "request_id": request_id,
        "summary": summary,
        "legal_issues": legal_issues,
        "relevant_laws": relevant_laws,
        "rules": rules,
        "constitutional_references": constitutional_refs,
        "judgments": judgment_list,
        "action_plan": action_plan,
        "questions_to_clarify": questions_to_clarify,
        "limitations": limitations,
        "confidence": confidence,
        "sources": sources,
        "latency_ms": latency_ms,
        "facts": facts or {},
        "procedure_plan": procedure_plan or {},
        "research_status": research_status,
    }


class GuidanceEngine:
    """
    Orchestrates the full Module 2 pipeline for a given user situation.
    Optimised for speed (<10 s cold, <2 s cached) and accuracy.
    """

    def analyze(
        self,
        situation: str,
        state: Optional[str] = None,
        language: str = "en",
        document_id: Optional[int] = None,
        conversation_history: Optional[List[Dict]] = None,
        user_id: Optional[int] = None,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:

        request_id = str(uuid.uuid4())[:8]
        t_start = time.time()
        warnings: List[str] = []
        all_sources: List[Dict] = []

        # ------------------------------------------------------------------
        # STEP 1 — Security: sanitize user input
        # ------------------------------------------------------------------
        sanitized = input_sanitizer.sanitize_user_input(
            situation, user_id=user_id, request_id=request_id
        )
        if sanitized.injection_detected:
            warnings.append(sanitized.warning or "Part of input filtered for security.")
        situation_clean = sanitized.text

        # Deterministic fact extraction (no LLM)
        facts = situation_analyzer.analyze(situation_clean, state=state)
        resolved_state = facts.get("state") or state

        # ------------------------------------------------------------------
        # STEP 2 — Domain classification (deterministic, <1 ms)
        # ------------------------------------------------------------------
        domains = classify_domains(situation_clean)
        logger.info("[GUIDANCE] request_id=%s domains=%s", request_id, domains)

        # ------------------------------------------------------------------
        # STEP 3 — Fast parallel legal retrieval from IndiaCode
        # (targeted section lookups + judgment fetches, all in parallel)
        # ------------------------------------------------------------------
        retrieved = fast_legal_retriever.retrieve_sync(situation_clean, state=resolved_state)
        acts: List[Dict] = retrieved.get("acts", [])
        judgments: List[Dict] = retrieved.get("judgments", [])
        retrieval_latency_ms = retrieved.get("latency_ms", 0)

        logger.info(
            "[GUIDANCE] retrieval done: acts=%d judgments=%d latency=%dms",
            len(acts), len(judgments), retrieval_latency_ms
        )

        # ------------------------------------------------------------------
        # STEP 4 — Judgment ranking (score-based sort)
        # ------------------------------------------------------------------
        if judgments:
            q_context = {
                "legal_issue": situation_clean,
                "acts": [a.get("act", "") for a in acts],
                "state": resolved_state,
            }
            judgments = judgment_ranker.rank(judgments, q_context, top_k=5)

        # ------------------------------------------------------------------
        # STEP 5 — Citation validation (remove any unverifiable judgments)
        # ------------------------------------------------------------------
        original_judgment_count = len(judgments)
        judgments = citation_validator.filter_judgments(judgments, judgments)
        removed = original_judgment_count - len(judgments)
        if removed > 0:
            warnings.append(citation_validator.build_safe_disclaimer(removed))

        # ------------------------------------------------------------------
        # STEP 6 — Document RAG (optional, when document_id provided)
        # ------------------------------------------------------------------
        document_clauses: List[Dict] = []
        if document_id:
            try:
                doc_sanitized = input_sanitizer.sanitize_document_content(
                    situation_clean, user_id=user_id, request_id=request_id
                )
                document_clauses = document_rag.retrieve(
                    doc_sanitized.text, document_id=document_id, top_k=5
                )
            except Exception as exc:
                logger.warning("[GUIDANCE] Document RAG failed: %s", exc)

        # ------------------------------------------------------------------
        # STEP 7 — Context building + LLM synthesis (single call)
        # ------------------------------------------------------------------
        # Build pseudo-plan to keep context_builder interface stable
        pseudo_plan = {
            "legal_questions": [
                f"What Indian laws apply to: {', '.join(domains)}?",
                "What is the user's best legal remedy?",
                "What are the practical next steps?",
            ],
            "facts_to_clarify": facts.get("missing_facts", []),
            "jurisdiction": {"country": "India", "state": resolved_state},
            "potential_legal_domains": domains,
        }

        messages = context_builder.build_guidance_context(
            user_situation=situation_clean,
            acts=acts,
            judgments=judgments,
            constitutional_refs=None,
            document_clauses=document_clauses or None,
            conversation_history=conversation_history,
            state=resolved_state,
            language=language,
            situation_facts=facts,
            legal_questions=pseudo_plan["legal_questions"],
            current_law_checks=[],
        )

        llm_result = model_router.invoke(messages, task_type="guidance")
        llm_content = llm_result.get("content", "")
        if not llm_content:
            fallback = model_router._generate_local_fallback(messages, task_type="guidance")
            llm_content = fallback.get("content", "")
            warnings.append("LLM provider unavailable; built-in legal knowledge used.")

        logger.info(
            "[LLM] provider=%s model=%s answer_length=%d",
            llm_result.get("provider", "?"),
            llm_result.get("model", "?"),
            len(llm_content),
        )

        # ------------------------------------------------------------------
        # STEP 8 — Output guard
        # ------------------------------------------------------------------
        safe_content, guard_warnings = output_guard.validate(
            llm_content, expected_type="guidance",
            user_id=user_id, request_id=request_id
        )
        warnings.extend(guard_warnings)

        # ------------------------------------------------------------------
        # STEP 9 — Build source list
        # ------------------------------------------------------------------
        for a in acts:
            if a.get("url"):
                all_sources.append({
                    "source_name": a.get("source_name", "IndiaCode eCourtsIndia"),
                    "source_type": "ACT",
                    "url": a.get("url", ""),
                    "authority_level": "primary",
                    "jurisdiction": "India",
                })
        for j in judgments:
            if j.get("source_url"):
                all_sources.append({
                    "source_name": j.get("source_name", "Supreme Court / High Court"),
                    "source_type": "JUDGMENT",
                    "url": j.get("source_url", ""),
                    "authority_level": "primary",
                    "jurisdiction": "India",
                })

        # ------------------------------------------------------------------
        # STEP 10 — Procedure plan + confidence
        # ------------------------------------------------------------------
        procedure_plan = procedure_planner.plan(
            facts=facts,
            jurisdiction=pseudo_plan["jurisdiction"],
            legal_issues=pseudo_plan["legal_questions"],
            retrieved_law=acts,
            retrieved_procedure=[],
            user_goal=facts.get("user_goal", ""),
        )

        has_evidence = bool(acts or judgments or document_clauses)
        confidence = 0.3
        if acts:
            confidence += 0.35
        if judgments:
            confidence += 0.20
        if document_clauses:
            confidence += 0.10
        confidence = min(confidence, 1.0)

        # Determine research_status
        if llm_result.get("error"):
            research_status = "LLM_PROVIDER_ERROR"
        elif has_evidence:
            research_status = "VERIFIED_RESULTS"
        else:
            research_status = "NO_RESULTS"

        latency_ms = int((time.time() - t_start) * 1000)
        logger.info(
            "[GUIDANCE] DONE request_id=%s latency=%dms acts=%d judgments=%d "
            "confidence=%.2f research_status=%s provider=%s",
            request_id, latency_ms, len(acts), len(judgments),
            confidence, research_status, llm_result.get("provider", "?"),
        )

        return _build_response(
            request_id=request_id,
            summary=safe_content,
            domains=domains,
            acts=acts,
            rules=[],
            constitutional_refs=[],
            judgments=judgments,
            sources=all_sources,
            confidence=confidence,
            questions_to_clarify=facts.get("missing_facts", []),
            warnings=warnings,
            latency_ms=latency_ms,
            facts=facts,
            procedure_plan=procedure_plan,
            research_status=research_status,
        )


# Singleton
guidance_engine = GuidanceEngine()
