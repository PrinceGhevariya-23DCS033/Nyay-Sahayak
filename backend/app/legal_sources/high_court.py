"""
Module 2 — High Court Adapter
Routes queries to the relevant state High Court via eCourts infrastructure.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus

import httpx

from app.legal_sources.base import LegalSourceProvider
from app.ai.source_verifier import source_verifier

logger = logging.getLogger(__name__)

# Official High Court websites (eCourts portal)
HC_PORTALS: Dict[str, str] = {
    "gujarat": "https://gujarathighcourt.nic.in",
    "delhi": "https://delhihighcourt.nic.in",
    "bombay": "https://bombayhighcourt.nic.in",
    "madras": "https://www.hcmadras.tn.nic.in",
    "calcutta": "https://calcuttahighcourt.gov.in",
    "karnataka": "https://karnatakahighcourt.nic.in",
    "rajasthan": "https://hcraj.nic.in",
    "allahabad": "https://www.allahabadhighcourt.in",
    "punjab": "https://highcourtchd.gov.in",
    "kerala": "https://www.hckerala.gov.in",
    "hyderabad": "https://hc.ts.nic.in",
    "default": "https://ecourts.gov.in",
}

TIMEOUT = 12
REQUEST_DELAY = 1.5


def _state_to_hc(state: str) -> str:
    if not state:
        return "default"
    s = state.lower().strip()
    # Common mappings
    mapping = {
        "gujarat": "gujarat",
        "maharashtra": "bombay",
        "goa": "bombay",
        "delhi": "delhi",
        "tamil nadu": "madras",
        "west bengal": "calcutta",
        "karnataka": "karnataka",
        "rajasthan": "rajasthan",
        "uttar pradesh": "allahabad",
        "uttarakhand": "allahabad",
        "punjab": "punjab",
        "haryana": "punjab",
        "kerala": "kerala",
        "telangana": "hyderabad",
        "andhra pradesh": "hyderabad",
    }
    for key, hc in mapping.items():
        if key in s:
            return hc
    return "default"


class HighCourtProvider(LegalSourceProvider):

    @property
    def name(self) -> str:
        return "high_court"

    @property
    def authority_level(self) -> str:
        return "primary"

    def _build_meta(self, url: str, state: str = "") -> Dict[str, Any]:
        hc_name = f"High Court ({state.title()})" if state else "High Court"
        return source_verifier.build_source_record(
            source_name=hc_name,
            source_type="HIGH_COURT_JUDGMENT",
            authority_level="primary",
            url=url,
            jurisdiction="India",
        )

    def search_acts(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        return []  # HC does not maintain Acts

    def get_act(self, act_name: str) -> Optional[Dict[str, Any]]:
        return None

    def get_section(self, act_name: str, section: str) -> Optional[Dict[str, Any]]:
        return None

    def search_judgments(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        filters = filters or {}
        state = filters.get("state", "")
        hc_key = _state_to_hc(state)
        hc_url = HC_PORTALS.get(hc_key, HC_PORTALS["default"])
        search_url = f"{hc_url}/search?q={quote_plus(query)}"

        logger.info("HighCourt.search_judgments: hc=%s query='%s'", hc_key, query)

        # Try eCourts API if API key configured
        from app.core.config import get_settings
        s = get_settings()
        if s.ECOURTS_API_KEY:
            try:
                time.sleep(REQUEST_DELAY)
                resp = httpx.get(
                    f"{s.ECOURTS_BASE_URL}/hc/search",
                    params={"q": query, "state": state, "limit": 5},
                    headers={"Authorization": f"Bearer {s.ECOURTS_API_KEY}"},
                    timeout=TIMEOUT,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return self._parse(data.get("judgments", []), hc_key)
            except Exception as exc:
                logger.warning("eCourts HC API failed: %s", exc)

        logger.info("High Court unavailable; no judgment evidence for query '%s'.", query)
        return []

    def _parse(self, items: List[Dict], hc_key: str) -> List[Dict[str, Any]]:
        results = []
        hc_url = HC_PORTALS.get(hc_key, HC_PORTALS["default"])
        for item in items[:5]:
            j_url = item.get("url", hc_url)
            results.append({
                "case_name": item.get("caseName", ""),
                "court": f"High Court ({hc_key.title()})",
                "date": item.get("date", ""),
                "citation": item.get("citation", ""),
                "legal_issue": item.get("legalIssue", ""),
                "why_relevant": item.get("summary", ""),
                "source_url": j_url,
                **self._build_meta(j_url),
            })
        return results

    def get_judgment(self, citation: str) -> Optional[Dict[str, Any]]:
        return None  # Requires case-specific lookup


high_court_provider = HighCourtProvider()
