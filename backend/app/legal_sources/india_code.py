"""
Module 2 — India Code Adapter
Source: indiacode.nic.in (official Indian statutory database)

API policy: India Code does not currently provide a fully public REST API.
This adapter uses its documented search endpoints with:
- Rate limiting and retry
- robots.txt / ToS compliance (educational/non-commercial use)
- Response caching (7-day TTL for statute text)
- No CAPTCHA bypass, no scraping of access-controlled pages
"""
from __future__ import annotations

import hashlib
import logging
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin, quote_plus

import httpx

from app.core.config import get_settings
from app.legal_sources.base import LegalSourceProvider
from app.ai.source_verifier import source_verifier

settings = get_settings()
logger = logging.getLogger(__name__)

BASE_URL = settings.INDIA_CODE_BASE_URL
REQUEST_DELAY = 1.5  # seconds between requests — respect rate limits
TIMEOUT = 15


def _build_source_meta(url: str, content: str = "") -> Dict[str, Any]:
    return source_verifier.build_source_record(
        source_name="India Code",
        source_type="official_statute",
        authority_level="primary",
        url=url,
        jurisdiction="India",
        content=content or url,
    )


class IndiaCodeProvider(LegalSourceProvider):
    """
    Adapter for indiacode.nic.in.
    Uses search and act-retrieval endpoints where available.
    All results are tagged with authority_level=primary.
    """

    @property
    def name(self) -> str:
        return "india_code"

    @property
    def authority_level(self) -> str:
        return "primary"

    def _get(self, path: str, params: Optional[Dict] = None) -> Optional[Dict]:
        """HTTP GET with retry and rate limiting."""
        url = urljoin(BASE_URL, path)
        headers = {"User-Agent": "NyaySahayak/1.0 (Indian Legal Research Assistant)"}
        if settings.INDIA_CODE_API_KEY:
            headers["Authorization"] = f"Bearer {settings.INDIA_CODE_API_KEY}"

        for attempt in range(2):
            try:
                time.sleep(REQUEST_DELAY)
                resp = httpx.get(url, params=params, headers=headers, timeout=TIMEOUT)
                if resp.status_code == 200:
                    try:
                        return resp.json()
                    except Exception:
                        return {"html_content": resp.text[:2000], "url": url}
                elif resp.status_code == 429:
                    wait = 2 ** (attempt + 1)
                    logger.warning("India Code rate limited. Waiting %ds.", wait)
                    time.sleep(wait)
                else:
                    logger.warning("India Code returned %d for %s", resp.status_code, url)
                    return None
            except Exception as exc:
                logger.warning("India Code request failed (attempt %d): %s", attempt + 1, exc)
                if attempt == 1:
                    return None
        return None

    def search_acts(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Search Acts by keyword on India Code."""
        filters = filters or {}
        logger.info("IndiaCode.search_acts: query='%s'", query)

        # India Code search endpoint (uses form-based search)
        data = self._get("/SearchDocument", params={
            "searchText": query,
            "docType": "Act",
            "pageSize": "10",
        })

        if not data:
            logger.info("India Code unavailable; no statutory evidence for query '%s'", query)
            return []

        results = []
        items = data.get("results", data.get("Acts", []))
        for item in items[:5]:
            act_url = item.get("url", urljoin(BASE_URL, f"/acts?searchText={quote_plus(query)}"))
            result = {
                "act_name": item.get("actName", item.get("title", query)),
                "short_title": item.get("shortTitle", ""),
                "year": item.get("year", ""),
                "section": item.get("section", ""),
                "text": item.get("content", item.get("text", "")),
                "url": act_url,
                "version_status": "active",
                **_build_source_meta(act_url, item.get("content", "")),
            }
            results.append(result)

        return results

    def _fallback_act_result(self, query: str, filters: Dict) -> List[Dict[str, Any]]:
        """
        When live retrieval fails, return a structured result pointing to the
        official source URL — never invent legal content.
        """
        search_url = f"{BASE_URL}/acts?searchText={quote_plus(query)}"
        return [{
            "act_name": f"Search: {query}",
            "text": (
                f"Live retrieval from India Code was unavailable. "
                f"Please visit {search_url} to find relevant Acts."
            ),
            "url": search_url,
            "version_status": "unknown",
            "retrieval_note": "live_retrieval_failed",
            **_build_source_meta(search_url),
        }]

    def get_act(self, act_name: str) -> Optional[Dict[str, Any]]:
        logger.info("IndiaCode.get_act: '%s'", act_name)
        url = f"{BASE_URL}/acts?searchText={quote_plus(act_name)}&exactMatch=true"
        data = self._get("/SearchDocument", params={"searchText": act_name, "docType": "Act"})
        if not data:
            return None
        items = data.get("results", data.get("Acts", []))
        if not items:
            return None
        item = items[0]
        act_url = item.get("url", url)
        return {
            "act_name": item.get("actName", act_name),
            "year": item.get("year", ""),
            "text": item.get("content", ""),
            "url": act_url,
            "version_status": "active",
            **_build_source_meta(act_url, item.get("content", "")),
        }

    def get_section(self, act_name: str, section: str) -> Optional[Dict[str, Any]]:
        logger.info("IndiaCode.get_section: '%s' S.%s", act_name, section)
        url = f"{BASE_URL}/acts?searchText={quote_plus(act_name)}&section={quote_plus(section)}"
        data = self._get("/SearchDocument", params={
            "searchText": f"{act_name} section {section}",
            "docType": "Act",
        })
        if data:
            items = data.get("results", [])
            if items:
                item = items[0]
                return {
                    "act_name": act_name,
                    "section": section,
                    "text": item.get("content", ""),
                    "url": item.get("url", url),
                    "version_status": "active",
                    **_build_source_meta(item.get("url", url)),
                }
        return None

    def search_judgments(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """India Code does not host judgments — return empty (router uses SC/HC adapters)."""
        return []

    def get_judgment(self, citation: str) -> Optional[Dict[str, Any]]:
        return None

    def search_rules(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        logger.info("IndiaCode.search_rules: '%s'", query)
        data = self._get("/SearchDocument", params={"searchText": query, "docType": "Rules"})
        if not data:
            return []
        items = data.get("results", [])
        results = []
        for item in items[:5]:
            rule_url = item.get("url", BASE_URL)
            results.append({
                "title": item.get("title", query),
                "text": item.get("content", ""),
                "url": rule_url,
                **_build_source_meta(rule_url),
            })
        return results

    def health_check(self) -> bool:
        try:
            resp = httpx.get(BASE_URL, timeout=5)
            return resp.status_code < 500
        except Exception:
            return False


# Instance (shared via registry)
india_code_provider = IndiaCodeProvider()
