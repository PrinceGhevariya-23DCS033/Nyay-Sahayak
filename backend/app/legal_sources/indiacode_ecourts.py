"""IndiaCode by eCourtsIndia API provider for Module 2 legal evidence."""
from __future__ import annotations

import asyncio
import hashlib
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional
from urllib.parse import urljoin

import httpx

from app.core.config import get_settings
from app.legal_sources.base import LegalSourceProvider
from app.ai.source_verifier import source_verifier

logger = logging.getLogger(__name__)
settings = get_settings()

API_BASE_URL = settings.INDIA_CODE_ECOURTS_BASE_URL.rstrip("/")
BASE_URL = API_BASE_URL.removesuffix("/api/v1")
TIMEOUT = 2.5          # fail fast (2.5s) — LLM can still answer without legal source hits
# Single attempt only: retrying a slow external API just adds latency
MAX_RETRIES = 1
DEFAULT_PAGE_SIZE = 20
MAX_PAGES = 3          # cap at 3 pages to avoid runaway pagination


class IndiaCodeEcourtsProvider(LegalSourceProvider):
    """Async-first targeted client with sync methods for the existing registry."""

    def __init__(self) -> None:
        self._cache: Dict[str, Dict[str, Any]] = {}
        self.last_status = "READY"
        self.last_error: Optional[str] = None

    @property
    def name(self) -> str:
        return "indiacode_ecourtsindia"

    @property
    def authority_level(self) -> str:
        return "primary"

    def _url(self, path: str) -> str:
        if path.startswith("http"):
            return path
        return urljoin(f"{API_BASE_URL}/", path.lstrip("/"))

    async def _get_json(self, path: str, params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        url = self._url(path)
        query = tuple(sorted((str(key), str(value)) for key, value in (params or {}).items() if value is not None))
        cache_key = url + "?" + "&".join(f"{key}={value}" for key, value in query)
        cached = self._cache.get(cache_key)
        headers = {"User-Agent": "NyaySahayak/1.0 IndiaCodeResearch"}
        if cached and cached.get("etag"):
            headers["If-None-Match"] = cached["etag"]
        query_label = str((params or {}).get("q", ""))[:120]
        kind_label = (params or {}).get("kind", "all")
        offset_label = (params or {}).get("offset", 0)

        for attempt in range(MAX_RETRIES):
            try:
                async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=True) as client:
                    response = await client.get(url, params=dict(query), headers=headers)
                logger.info(
                    '[LEGAL] IndiaCode query="%s" kind=%s offset=%s attempt=%d status=%s',
                    query_label, kind_label, offset_label, attempt + 1, response.status_code,
                )
                if response.status_code == 304 and cached:
                    self.last_status = "SUCCESS"
                    self.last_error = None
                    return cached["data"]
                if response.status_code == 200:
                    try:
                        data = response.json()
                    except ValueError:
                        self.last_status = "INDIACODE_ERROR"
                        self.last_error = "invalid JSON response"
                        logger.warning("[LEGAL] IndiaCode -> status=200 params=%s body=%s", dict(query), response.text[:500])
                        return None
                    self._cache[cache_key] = {
                        "data": data,
                        "etag": response.headers.get("ETag"),
                        "expires_at": datetime.utcnow() + timedelta(seconds=settings.LEGAL_CACHE_TTL_SEARCH),
                    }
                    self.last_status = "SUCCESS"
                    self.last_error = None
                    return data
                body = response.text[:500]
                logger.warning(
                    "[LEGAL] IndiaCode -> status=%s url=%s params=%s body=%s",
                    response.status_code, url, dict(query), body,
                )
                if 400 <= response.status_code < 500:
                    self.last_status = "INDIACODE_ERROR"
                    self.last_error = f"HTTP {response.status_code}"
                    return None
                if response.status_code >= 500:
                    self.last_status = "INDIACODE_ERROR"
                    self.last_error = f"HTTP {response.status_code}"
                    await asyncio.sleep(2 ** attempt)
                    continue
                self.last_status = "INDIACODE_ERROR"
                self.last_error = f"HTTP {response.status_code}"
                return None
            except (httpx.TimeoutException, httpx.RequestError) as exc:
                self.last_status = "INDIACODE_ERROR"
                self.last_error = f"{type(exc).__name__}: {exc}"
                logger.warning(
                    '[LEGAL] IndiaCode query="%s" kind=%s offset=%s attempt=%d status=%s',
                    query_label, kind_label, offset_label, attempt + 1, "TIMEOUT" if isinstance(exc, httpx.TimeoutException) else "ERROR",
                )
                if attempt < MAX_RETRIES - 1:
                    await asyncio.sleep(2 ** attempt)
        logger.error(
            '[LEGAL] IndiaCode query="%s" kind=%s offset=%s status=ERROR error=%s',
            query_label, kind_label, offset_label,
            (self.last_error.split(":", 1)[0] if isinstance(self.last_error, str) else self.last_error),
        )
        return None

    async def _paginate(self, path: str, params: Optional[Dict[str, Any]] = None, key: str = "results") -> List[Dict[str, Any]]:
        current: Optional[str] = path
        current_params = dict(params or {})
        current_params.setdefault("offset", 0)
        records: List[Dict[str, Any]] = []
        for _ in range(MAX_PAGES):
            if not current:
                break
            payload = await self._get_json(current, current_params)
            if self.last_status == "INDIACODE_ERROR":
                logger.error("[LEGAL] IndiaCode pagination stopped after INDIACODE_ERROR")
                break
            current_params = None
            if not payload:
                break
            values = payload.get(key, [])
            if isinstance(values, list):
                records.extend(value for value in values if isinstance(value, dict))
            current = payload.get("next")
        if self.last_status == "SUCCESS":
            pass # Removed log here to merge with final query log
        return records

    def _run(self, coroutine: Any) -> Any:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(coroutine)
        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coroutine).result()

    def _record(self, content: str, source_url: str, **fields: Any) -> Dict[str, Any]:
        record = {
            "source": "IndiaCode eCourtsIndia",
            "source_url": source_url,
            "url": source_url,
            "content": content,
            "verified": bool(content and source_url),
            **fields,
        }
        record["source_id"] = hashlib.sha256(source_url.encode()).hexdigest()[:20]
        record.update(source_verifier.build_source_record(
            source_name="IndiaCode eCourtsIndia",
            source_type="official_indian_law",
            authority_level="primary",
            url=source_url,
            jurisdiction=fields.get("jurisdiction") or "India",
            content=content or source_url,
        ))
        record["_verified"] = record["verified"]
        return record

    async def meta(self) -> Optional[Dict[str, Any]]:
        return await self._get_json("/meta")

    async def search(self, query: str, limit: int = 20, kind: Optional[str] = None) -> List[Dict[str, Any]]:
        params = {"q": query, "kind": kind, "limit": min(limit, 100), "offset": 0}
        if kind:
            params["kind"] = kind
        else:
            params.pop("kind")
        results = await self._paginate("/search", params, "results")
        if self.last_status == "SUCCESS" and not results:
            self.last_status = "NO_RESULTS"
        
        logger.info(
            '[LEGAL] IndiaCode query="%s" kind=%s offset=0 status=%s results=%d',
            query, kind or "all", self.last_status, len(results),
        )
        return results

    async def acts(self, **params: Any) -> List[Dict[str, Any]]:
        return await self._paginate("/acts", params, "acts")

    async def act(self, act_id: str) -> Optional[Dict[str, Any]]:
        return await self._get_json(f"/acts/{act_id}")

    async def section(self, act_id: str, number: str) -> Optional[Dict[str, Any]]:
        return await self._get_json(f"/{act_id}/section/{number}")

    async def instruments(self, **params: Any) -> List[Dict[str, Any]]:
        return await self._paginate("/instruments", params, "instruments")

    async def instrument(self, key: str) -> Optional[Dict[str, Any]]:
        return await self._get_json(f"/instruments/{key}")

    async def judgments(self, **params: Any) -> List[Dict[str, Any]]:
        return await self._paginate("/judgments", params, "judgments")

    async def judgment_by_cnr(self, cnr: str) -> Optional[Dict[str, Any]]:
        return await self._get_json("/judgments", {"cnr": cnr, "limit": 1})

    async def mappings(self, **params: Any) -> List[Dict[str, Any]]:
        return await self._paginate("/mappings", params, "mappings")

    async def listed_acts(self, **params: Any) -> List[Dict[str, Any]]:
        return await self._paginate("/listed-acts", params, "acts")

    async def jurisdictions(self) -> List[Dict[str, Any]]:
        payload = await self._get_json("/jurisdictions")
        return (payload or {}).get("results", [])

    async def subjects(self, **params: Any) -> List[Dict[str, Any]]:
        return await self._paginate("/subjects", params, "subjects")

    async def repeals(self, **params: Any) -> List[Dict[str, Any]]:
        return await self._paginate("/repeals", params, "repeals")

    async def unenforced(self, **params: Any) -> List[Dict[str, Any]]:
        return await self._paginate("/unenforced", params, "acts")

    async def offences(self, **params: Any) -> List[Dict[str, Any]]:
        return await self._paginate("/offences", params, "offences")

    async def xrefs(self, act_id: str, **params: Any) -> List[Dict[str, Any]]:
        return await self._paginate(f"/acts/{act_id}/xrefs", params, "xrefs")

    async def rates(self, **params: Any) -> List[Dict[str, Any]]:
        return await self._paginate("/rates", params, "rates")

    async def tariff(self, **params: Any) -> List[Dict[str, Any]]:
        return await self._paginate("/tariff", params, "tariff")

    async def forms(self, **params: Any) -> List[Dict[str, Any]]:
        return await self._paginate("/forms", params, "forms")

    async def cpc_schedule(self) -> Optional[Dict[str, Any]]:
        return await self._get_json("/cpc/schedule")

    async def cpc_order(self, order: str) -> Optional[Dict[str, Any]]:
        return await self._get_json(f"/cpc/order/{order}")

    async def cpc_rule(self, order: str, rule: str) -> Optional[Dict[str, Any]]:
        return await self._get_json(f"/cpc/order/{order}/rule/{rule}")

    async def search_evidence(
        self,
        query: str,
        limit: int = 20,
        state: Optional[str] = None,
        kind: Optional[str] = "section",
    ) -> List[Dict[str, Any]]:
        hits = await self.search(query, limit=limit, kind=kind)
        evidence: List[Dict[str, Any]] = []
        for hit in hits[:5]:
            if hit.get("kind") == "section" and hit.get("ref", "").count("/") >= 1:
                act_id, number = hit["ref"].rsplit("/", 1)
                provision = await self.section(act_id, number)
                jurisdiction = str((provision.get("act") or {}).get("jurisdiction") or "").lower()
                allowed_jurisdictions = {"central", "india", ""}
                if state:
                    allowed_jurisdictions.add(state.lower())
                if provision and jurisdiction in allowed_jurisdictions:
                    evidence.append(self._section_record(provision))
            elif hit.get("kind") == "act" and hit.get("ref"):
                act_payload = await self.act(hit["ref"])
                if act_payload:
                    act_record = self._act_record(act_payload)
                    if act_record.get("verified"):
                        evidence.append(act_record)
        return evidence

    async def current_law_checks(self, text: str) -> List[Dict[str, Any]]:
        lowered = text.lower()
        pairs = []
        if "ipc" in lowered or "indian penal code" in lowered:
            pairs.append(("ipc-bns", "IPC"))
        if "crpc" in lowered or "code of criminal procedure" in lowered:
            pairs.append(("crpc-bnss", "CrPC"))
        if "evidence act" in lowered or "indian evidence act" in lowered:
            pairs.append(("iea-bsa", "Evidence Act"))
        checks: List[Dict[str, Any]] = []
        for pair, label in pairs:
            mappings = await self.mappings(pair=pair, limit=20)
            checks.extend({"kind": "mapping", "pair": label, "verified": True, **mapping} for mapping in mappings)
        return checks

    def _act_record(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        act = payload.get("act", payload)
        url = act.get("url") or f"{BASE_URL}/{act.get('id', '')}/"
        return self._record(
            content="",
            source_url=url,
            act=act.get("id"),
            section=None,
            jurisdiction=act.get("jurisdiction") or "India",
            title=act.get("short_title") or act.get("long_title"),
            metadata=act,
            verified=False,
        )

    def _section_record(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        act = payload.get("act", {})
        section = payload.get("section", {})
        url = section.get("url") or f"{BASE_URL}/{act.get('id', '')}/section/{section.get('number', '')}/"
        return self._record(
            content=section.get("text") or "",
            source_url=url,
            act=act.get("id"),
            section=str(section.get("number")) if section.get("number") is not None else None,
            heading=section.get("heading"),
            classification=section.get("classification"),
            instruments=section.get("instruments", []),
            judgments=section.get("judgments", []),
            corresponds_to=section.get("corresponds_to"),
            jurisdiction=act.get("jurisdiction") or "India",
            title=act.get("short_title"),
        )

    def _judgment_record(self, judgment: Dict[str, Any]) -> Dict[str, Any]:
        url = judgment.get("url")
        return self._record(
            content=judgment.get("ratio_decidendi") or judgment.get("applied_to_this_section") or "",
            source_url=url or "",
            act=judgment.get("act"),
            section=judgment.get("section"),
            court=judgment.get("court_name") or judgment.get("court"),
            date=judgment.get("date"),
            citation=judgment.get("citation"),
            case_name=judgment.get("title"),
            cnr=judgment.get("cnr"),
            authority_level=judgment.get("precedential_value"),
            metadata=judgment,
        )

    def _judgment_cnr_records(self, payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        base = {
            "cnr": payload.get("cnr"),
            "title": payload.get("title"),
            "date": payload.get("date"),
            "url": payload.get("url"),
            "citation": payload.get("citation"),
            "court_name": payload.get("court_name"),
            "court": payload.get("court"),
        }
        decisions = payload.get("decides") or []
        if not decisions:
            return [self._judgment_record(base)]
        return [self._judgment_record({**base, **decision, "ratio_decidendi": decision.get("applied")}) for decision in decisions]

    def search_acts(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        filters = filters or {}
        evidence = self._run(self.search_evidence(
            query,
            limit=int(filters.get("limit", 20)),
            state=filters.get("state"),
            kind="section",
        ))
        listed = []
        if filters.get("state"):
            listed = self._run(self.listed_acts(jurisdiction=filters["state"], q=query, limit=20))
        if evidence:
            return evidence + [self._act_record({"act": result}) for result in listed]
        acts = self._run(self.acts(q=query, jurisdiction=filters.get("state"), limit=20))
        return [self._act_record({"act": result}) for result in acts] + [self._act_record({"act": result}) for result in listed]

    def get_act(self, act_name: str) -> Optional[Dict[str, Any]]:
        payload = self._run(self.act(act_name))
        return self._act_record(payload) if payload else None

    def get_section(self, act_name: str, section: str) -> Optional[Dict[str, Any]]:
        payload = self._run(self.section(act_name, str(section)))
        return self._section_record(payload) if payload else None

    def search_judgments(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        filters = filters or {}
        hits = self._run(self.search(query, limit=int(filters.get("limit", 20)), kind="judgment"))
        
        logger.info(
            '[LEGAL] IndiaCode judgments query="%s" status=%s results=%d',
            query, self.last_status, len(hits)
        )
        
        records: List[Dict[str, Any]] = []
        for hit in hits[:5]:
            reference = str(hit.get("ref", ""))
            parts = reference.split("/")
            if len(parts) > 1:
                payload = self._run(self.judgment_by_cnr(parts[1]))
                if payload:
                    records.extend(self._judgment_cnr_records(payload))
        if records:
            return records
        params = {key: filters.get(key) for key in ("act", "section", "court", "precedential", "limit", "offset") if filters.get(key) is not None}
        payload = self._run(self._get_json("/judgments", params))
        return self._judgment_cnr_records(payload) if payload else []

    def get_judgment(self, citation: str) -> Optional[Dict[str, Any]]:
        return None

    def search_rules(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        filters = filters or {}
        instruments = self._run(self.instruments(q=query, **{key: filters.get(key) for key in ("act", "section") if filters.get(key)}))
        return [self._record(item.get("snippet") or "", item.get("url") or "", act=item.get("act"), section=filters.get("section"), title=item.get("title"), jurisdiction=item.get("jurisdiction") or "India", verified=bool(item.get("has_text") and item.get("url"))) for item in instruments]

    def health_check(self) -> bool:
        return self._run(self._get_json("/meta")) is not None


indiacode_ecourts_provider = IndiaCodeEcourtsProvider()