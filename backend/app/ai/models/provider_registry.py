"""
Module 2 — Provider Registry
Pluggable LLM and embedding provider configuration.
"""
from __future__ import annotations
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class ProviderConfig:
    name: str
    enabled: bool
    api_key: str = ""
    base_url: str = ""
    models: Dict[str, str] = field(default_factory=dict)  # tier -> model_id
    supports_streaming: bool = True
    max_retries: int = 2
    timeout_seconds: int = 30


@dataclass  
class EmbeddingProviderConfig:
    name: str
    model_id: str
    dimensions: int = 768
    multilingual: bool = True
    api_key: str = ""
    base_url: str = ""


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

class ProviderRegistry:
    """
    Reads provider configs from Settings.
    The router uses this to select providers; it never hardcodes model IDs.
    """

    def __init__(self):
        self._llm_providers: Dict[str, ProviderConfig] = {}
        self._embedding_config: Optional[EmbeddingProviderConfig] = None
        self._load()

    # ------------------------------------------------------------------
    def _load(self):
        # OpenRouter — OpenAI-compatible remote chat API.
        # Always uses "openrouter/free" which auto-selects the best available free model.
        openrouter_enabled = bool(settings.OPENROUTER_API_KEY)
        self._llm_providers["openrouter"] = ProviderConfig(
            name="openrouter",
            enabled=openrouter_enabled,
            api_key=settings.OPENROUTER_API_KEY,
            base_url=settings.OPENROUTER_BASE_URL,
            models={
                "fast": "openrouter/free",
                "reasoning": "openrouter/free",
                "fallback": "openrouter/free",
            },
            # 90 s: generating a full 4000-token 9-section legal response can take 60–90 s
            # on free-tier models. Never cap this lower — that's what was causing timeouts.
            timeout_seconds=90,
        )

        # ---- HuggingFace ----
        # Endpoint: router.huggingface.co/hf-inference/v1 (OpenAI-compatible).
        # This is the correct hf-inference sub-path used by the InferenceClient SDK.
        # DO NOT use api-inference.huggingface.co — DNS-blocked on many networks.
        hf_enabled = bool(settings.HF_API_TOKEN)
        self._llm_providers["huggingface"] = ProviderConfig(
            name="huggingface",
            enabled=hf_enabled,
            api_key=settings.HF_API_TOKEN,
            base_url="https://router.huggingface.co/hf-inference/v1",
            models={
                "fast": "meta-llama/Llama-3.1-8B-Instruct",
                "reasoning": "meta-llama/Llama-3.3-70B-Instruct",
                "fallback": "Qwen/Qwen2.5-72B-Instruct",
            },
            timeout_seconds=90,
        )

        # ---- Embedding ----
        self._embedding_config = EmbeddingProviderConfig(
            name=settings.EMBEDDING_PROVIDER,
            model_id=settings.EMBEDDING_MODEL,
            multilingual=True,
            api_key=settings.HF_API_TOKEN,
        )

        logger.info(
            "ProviderRegistry loaded. LLM providers: %s | Embedding: %s",
            [k for k, v in self._llm_providers.items() if v.enabled],
            self._embedding_config.model_id,
        )

    # ------------------------------------------------------------------
    def get_llm_provider(self, name: str) -> Optional[ProviderConfig]:
        return self._llm_providers.get(name)

    def get_primary_llm_provider(self) -> Optional[ProviderConfig]:
        prov = self._llm_providers.get(settings.LLM_PRIMARY_PROVIDER)
        if prov and prov.enabled:
            return prov
        # auto-fallback to first enabled
        for p in self._llm_providers.values():
            if p.enabled:
                logger.warning(
                    "Primary provider '%s' unavailable; using '%s'",
                    settings.LLM_PRIMARY_PROVIDER, p.name
                )
                return p
        return None

    def get_fallback_llm_provider(self) -> Optional[ProviderConfig]:
        prov = self._llm_providers.get(settings.LLM_FALLBACK_PROVIDER)
        if prov and prov.enabled:
            return prov
        return None

    def get_embedding_config(self) -> Optional[EmbeddingProviderConfig]:
        return self._embedding_config

    def list_enabled_providers(self) -> List[str]:
        return [k for k, v in self._llm_providers.items() if v.enabled]


# Singleton
provider_registry = ProviderRegistry()
