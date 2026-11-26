"""
Module 2 — Supreme Court of India Adapter
Source: sci.gov.in / official SC judgment search

API policy: Uses official SC search infrastructure where accessible.
Returns authority_level=primary. Never fabricates case names, citations, or judges.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import get_settings
from app.legal_sources.base import LegalSourceProvider
from app.ai.source_verifier import source_verifier

settings = get_settings()
logger = logging.getLogger(__name__)

SC_BASE = "https://www.sci.gov.in"
SC_SEARCH_URL = f"{SC_BASE}/judgments"
TIMEOUT = 15


def _build_sc_meta(url: str, content: str = "") -> Dict[str, Any]:
    return source_verifier.build_source_record(
        source_name="Supreme Court of India",
        source_type="SUPREME_COURT_JUDGMENT",
        authority_level="primary",
        url=url,
        jurisdiction="India",
        content=content or url,
    )


class SupremeCourtProvider(LegalSourceProvider):

    def __init__(self):
        self.unavailable = False
        self.last_status = "READY"
        self.last_error: Optional[str] = None

    @property
    def name(self) -> str:
        return "supreme_court"

    @property
    def authority_level(self) -> str:
        return "primary"

    def _get(self, url: str, params: Optional[Dict] = None) -> Optional[Any]:
        if self.unavailable:
            logger.info("[LEGAL] SC -> status=SOURCE_UNAVAILABLE (skipped)")
            return None
        headers = {"User-Agent": "NyaySahayak/1.0 (Indian Legal Research)"}
        if settings.INDIA_CODE_API_KEY:
            headers["Authorization"] = f"Bearer {settings.INDIA_CODE_API_KEY}"
        try:
            resp = httpx.get(url, params=params, headers=headers, timeout=TIMEOUT)
            logger.info("[LEGAL] SC -> status=%s url=%s", resp.status_code, url)
            if resp.status_code == 200:
                self.last_status = "SUCCESS"
                self.last_error = None
                try:
                    return resp.json()
                except Exception:
                    return {"html": resp.text[:1500], "url": url}
            self.last_status = "SOURCE_UNAVAILABLE"
            self.last_error = f"HTTP {resp.status_code}"
            self.unavailable = resp.status_code == 404
            logger.warning("[LEGAL] SC -> status=%s body=%s", resp.status_code, resp.text[:500])
        except (httpx.TimeoutException, httpx.RequestError) as exc:
            self.last_status = "SOURCE_UNAVAILABLE"
            self.last_error = f"{type(exc).__name__}: {exc}"
            logger.warning("[LEGAL] SC -> failure exception=%s: %s", type(exc).__name__, exc)
        return None

    def search_acts(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """SC does not maintain Acts — delegate to india_code."""
        return []

    def get_act(self, act_name: str) -> Optional[Dict[str, Any]]:
        return None

    def get_section(self, act_name: str, section: str) -> Optional[Dict[str, Any]]:
        return None

    def search_judgments(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Search SC judgments."""
        filters = filters or {}
        logger.info("SupremeCourt.search_judgments: query='%s'", query)

        # Try official SC search (API endpoint subject to availability)
        params = {
            "searchText": query,
            "court": "Supreme Court of India",
            "pageSize": "5",
        }
        if filters.get("date_from"):
            params["fromDate"] = filters["date_from"]
        if filters.get("date_to"):
            params["toDate"] = filters["date_to"]

        data = self._get(f"{SC_BASE}/api/judgments/search", params=params)

        if data and isinstance(data, dict) and "judgments" in data:
            return self._parse_judgments(data["judgments"])

        logger.info("SC API unavailable; no judgment evidence for query '%s'.", query)
        return []

    def _parse_judgments(self, items: List[Dict]) -> List[Dict[str, Any]]:
        results = []
        for item in items[:5]:
            j_url = item.get("url", SC_SEARCH_URL)
            results.append({
                "case_name": item.get("caseName", item.get("title", "Unknown")),
                "court": "Supreme Court of India",
                "date": item.get("date", item.get("judgmentDate", "")),
                "citation": item.get("citation", item.get("neutralCitation", "")),
                "legal_issue": item.get("legalIssue", ""),
                "why_relevant": item.get("summary", ""),
                "source_url": j_url,
                "legal_provisions": item.get("acts", []),
                **_build_sc_meta(j_url, item.get("summary", "")),
            })
        return results

    def get_judgment(self, citation: str) -> Optional[Dict[str, Any]]:
        logger.info("SupremeCourt.get_judgment: '%s'", citation)
        data = self._get(f"{SC_BASE}/api/judgments/citation", params={"citation": citation})
        if not data:
            return None
        j_url = data.get("url", SC_SEARCH_URL)
        return {
            "case_name": data.get("caseName", ""),
            "court": "Supreme Court of India",
            "date": data.get("date", ""),
            "citation": citation,
            "text": data.get("text", ""),
            "source_url": j_url,
            **_build_sc_meta(j_url, data.get("text", "")),
        }

    def health_check(self) -> bool:
        try:
            resp = httpx.get(SC_BASE, timeout=5)
            return resp.status_code < 500
        except Exception:
            return False


supreme_court_provider = SupremeCourtProvider()
