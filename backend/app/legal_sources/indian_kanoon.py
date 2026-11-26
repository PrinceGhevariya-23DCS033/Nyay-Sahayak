"""Indian Kanoon discovery adapter; results require verification before strong claims."""
from __future__ import annotations

import logging
import re
from html import unescape
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus

import httpx

from app.ai.source_verifier import source_verifier
from app.legal_sources.base import LegalSourceProvider

logger = logging.getLogger(__name__)
BASE_URL = "https://indiankanoon.org"


class IndianKanoonProvider(LegalSourceProvider):
    @property
    def name(self) -> str:
        return "indian_kanoon"

    @property
    def authority_level(self) -> str:
        return "secondary"

    def _search_url(self, query: str) -> str:
        return f"{BASE_URL}/search/?formInput={quote_plus(query)}"

    def search(self, query: str) -> List[Dict[str, Any]]:
        url = self._search_url(query)
        try:
            response = httpx.get(url, headers={"User-Agent": "NyaySahayak/1.0"}, timeout=15)
            if response.status_code != 200:
                return []
            html = response.text
        except Exception as exc:
            logger.warning("Indian Kanoon search failed: %s", exc)
            return []
        results = []
        for match in re.finditer(r'href="(/doc/(\d+)/?)"[^>]*>(.*?)</a>', html, re.I | re.S):
            title = re.sub(r"<[^>]+>", " ", unescape(match.group(3))).strip()
            doc_url = BASE_URL + match.group(1)
            results.append({
                "case_name": re.sub(r"\s+", " ", title),
                "court": None,
                "date": None,
                "citation": None,
                "snippet": None,
                "full_text_url": doc_url,
                "source_url": doc_url,
                "matched_terms": query.split(),
                "metadata": {"discovery_source": "Indian Kanoon"},
                "authority_level": "secondary",
                **source_verifier.build_source_record(
                    "Indian Kanoon", "CASE_DISCOVERY", "secondary", doc_url, "India"
                ),
            })
        return results[:10]

    def search_by_act(self, act: str) -> List[Dict[str, Any]]:
        return self.search(act)

    def search_by_section(self, section: str) -> List[Dict[str, Any]]:
        return self.search(section)

    def search_by_phrase(self, phrase: str) -> List[Dict[str, Any]]:
        return self.search(phrase)

    def _get_judgment(self, url_or_id: str) -> Optional[Dict[str, Any]]:
        url = url_or_id if url_or_id.startswith("http") else f"{BASE_URL}/doc/{url_or_id}/"
        try:
            response = httpx.get(url, headers={"User-Agent": "NyaySahayak/1.0"}, timeout=15)
            if response.status_code != 200:
                return None
            text = re.sub(r"<[^>]+>", " ", unescape(response.text))
            return {"case_name": None, "court": None, "date": None, "citation": None, "text": re.sub(r"\s+", " ", text), "source_url": url, **source_verifier.build_source_record("Indian Kanoon", "CASE_DISCOVERY", "secondary", url, "India")}
        except Exception:
            return None

    def search_acts(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        return []

    def get_act(self, act_name: str) -> Optional[Dict[str, Any]]:
        return None

    def get_section(self, act_name: str, section: str) -> Optional[Dict[str, Any]]:
        return None

    def search_judgments(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        return self.search(query)

    def get_judgment(self, citation: str) -> Optional[Dict[str, Any]]:
        return self._get_judgment(citation)


indian_kanoon_provider = IndianKanoonProvider()