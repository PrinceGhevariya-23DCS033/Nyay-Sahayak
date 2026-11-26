"""
Module 2 — eCourts Adapter
For case status, court orders, and procedural queries.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import get_settings
from app.legal_sources.base import LegalSourceProvider
from app.ai.source_verifier import source_verifier

settings = get_settings()
logger = logging.getLogger(__name__)

ECOURTS_PORTAL = "https://ecourts.gov.in"
TIMEOUT = 12


class eCourtsProvider(LegalSourceProvider):

    @property
    def name(self) -> str:
        return "ecourts"

    @property
    def authority_level(self) -> str:
        return "primary"

    def _meta(self, url: str) -> Dict[str, Any]:
        return source_verifier.build_source_record(
            source_name="eCourts / eCommittee of India",
            source_type="COURT_ORDER",
            authority_level="primary",
            url=url,
            jurisdiction="India",
        )

    def search_acts(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        return []

    def get_act(self, act_name: str) -> Optional[Dict[str, Any]]:
        return None

    def get_section(self, act_name: str, section: str) -> Optional[Dict[str, Any]]:
        return None

    def search_judgments(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """eCourts case search."""
        logger.info("eCourts.search_judgments: '%s'", query)
        if not settings.ECOURTS_API_KEY:
            return []

        try:
            time.sleep(1.0)
            resp = httpx.get(
                f"{settings.ECOURTS_BASE_URL}/search",
                params={"q": query, "limit": 5},
                headers={"Authorization": f"Bearer {settings.ECOURTS_API_KEY}"},
                timeout=TIMEOUT,
            )
            if resp.status_code == 200:
                data = resp.json()
                results = []
                for item in data.get("cases", [])[:5]:
                    j_url = item.get("url", ECOURTS_PORTAL)
                    results.append({
                        "case_name": item.get("title", ""),
                        "court": item.get("court", ""),
                        "date": item.get("date", ""),
                        "citation": item.get("caseNumber", ""),
                        "source_url": j_url,
                        **self._meta(j_url),
                    })
                return results
        except Exception as exc:
            logger.warning("eCourts API failed: %s", exc)

        return []

    def get_judgment(self, citation: str) -> Optional[Dict[str, Any]]:
        return None

    def search_notifications(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        return []


ecourts_provider = eCourtsProvider()
