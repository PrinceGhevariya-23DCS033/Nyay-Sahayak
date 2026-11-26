"""
Module 2 — Legal Source Registry
Dynamically selects providers based on source type.
Never tightly couples the application to one provider.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Type

from app.legal_sources.base import LegalSourceProvider
from app.legal_sources.indiacode_ecourts import indiacode_ecourts_provider
from app.ai.legal_source_router import LegalSourceType

logger = logging.getLogger(__name__)


class LegalSourceRegistry:
    """
    Routes source queries to the appropriate provider.
    Uses authority-priority ordering: primary > licensed > secondary.
    """

    def __init__(self):
        self._providers: Dict[str, LegalSourceProvider] = {
            "indiacode_ecourts": indiacode_ecourts_provider,
        }

        # Source type → ordered list of provider names
        self._routing: Dict[LegalSourceType, List[str]] = {
            source_type: ["indiacode_ecourts"] for source_type in LegalSourceType
        }

    def get_provider(self, name: str) -> Optional[LegalSourceProvider]:
        return self._providers.get(name)

    def get_providers_for_type(self, source_type: LegalSourceType) -> List[LegalSourceProvider]:
        names = self._routing.get(source_type, [])
        return [self._providers[n] for n in names if n in self._providers]

    def search(
        self,
        source_type: LegalSourceType,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        provider_name: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Execute a search against the appropriate provider(s).
        Stops at the first provider that returns results.
        """
        if provider_name:
            providers = [self._providers[provider_name]] if provider_name in self._providers else []
        else:
            providers = self.get_providers_for_type(source_type)

        if not providers:
            logger.warning("No provider found for source_type=%s", source_type)
            return []

        for provider in providers:
            try:
                if source_type in (
                    LegalSourceType.SUPREME_COURT_JUDGMENT,
                    LegalSourceType.HIGH_COURT_JUDGMENT,
                    LegalSourceType.COURT_ORDER,
                    LegalSourceType.CASE,
                ):
                    results = provider.search_judgments(query, filters)
                elif source_type in (LegalSourceType.NOTIFICATION, LegalSourceType.CIRCULAR):
                    results = provider.search_notifications(query, filters)
                elif source_type in (LegalSourceType.RULE, LegalSourceType.REGULATION):
                    results = provider.search_rules(query, filters)
                else:
                    results = provider.search_acts(query, filters)

                if results:
                    logger.info(
                        "Registry: %s returned %d results for type=%s",
                        provider.name, len(results), source_type
                    )
                    return results

            except Exception as exc:
                logger.warning("Provider %s failed for %s: %s", provider.name, source_type, exc)
                continue

        return []

    def list_providers(self) -> List[str]:
        return list(self._providers.keys())


# Singleton
source_registry = LegalSourceRegistry()
