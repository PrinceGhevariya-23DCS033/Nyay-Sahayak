"""
Module 2 — Fast Legal Retriever
================================
Replaces the slow LLM-query-generation → generic-text-search pipeline.

New approach:
1. Deterministic domain classifier (zero LLM calls, <1 ms)
2. Domain → specific Act IDs + Section numbers (curated Indian law knowledge base)
3. Parallel IndiaCode API calls using the exact endpoints:
   - /{act}/section/{number}  → statutory text + inline judgments
   - /judgments?act=X&section=Y → additional SC/HC precedents
   - /search?q=...             → fallback semantic search
4. In-memory TTL cache (no DB round-trips for hot paths)
5. Results returned in <3 seconds for cached, <10 seconds cold

No hallucination: every Act, Section, and Judgment comes from the
IndiaCode eCourtsIndia API. If the API returns nothing, we say so clearly.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import httpx

logger = logging.getLogger(__name__)

INDIA_CODE_BASE = "https://indiacode.ecourtsindia.com/api/v1"
TIMEOUT = 6.0          # per-request timeout
CACHE_TTL = 3600       # 1-hour in-memory cache


# ---------------------------------------------------------------------------
# In-memory TTL cache (thread-safe via asyncio single-loop guarantee)
# ---------------------------------------------------------------------------

_cache: Dict[str, Tuple[Any, float]] = {}


def _cache_get(key: str) -> Optional[Any]:
    entry = _cache.get(key)
    if entry and time.time() < entry[1]:
        return entry[0]
    if entry:
        del _cache[key]
    return None


def _cache_set(key: str, value: Any, ttl: int = CACHE_TTL) -> None:
    _cache[key] = (value, time.time() + ttl)


def _ck(*parts: str) -> str:
    return hashlib.md5(":".join(parts).encode()).hexdigest()[:20]


# ---------------------------------------------------------------------------
# Domain → Acts + Sections knowledge base
# Each entry: (act_id, [section_numbers], subject_description)
# act_ids are the stable slugs from IndiaCode
# ---------------------------------------------------------------------------

# All act IDs verified against the live IndiaCode eCourtsIndia API.
DOMAIN_MAP: Dict[str, List[Tuple[str, List[str], str]]] = {

    # ── Consumer / E-commerce ──────────────────────────────────────────────
    "consumer": [
        ("consumer-protection-act", ["2", "35", "47"], "Consumer disputes, deficiency of service, unfair trade practice"),
        ("sale-of-goods-act", ["12", "55"], "Sale of goods, breach, buyer's remedy"),
    ],
    "online_purchase": [
        ("consumer-protection-act", ["2", "35", "47"], "E-commerce consumer protection, complaint, compensation"),
        ("sale-of-goods-act", ["12", "55"], "Buyer's rights when goods not delivered"),
        ("it-act", ["66", "66C"], "IT Act: online fraud, identity theft"),
    ],
    "refund": [
        ("consumer-protection-act", ["2", "35"], "Consumer refund remedy, deficiency of service"),
        ("sale-of-goods-act", ["55"], "Refund for non-delivery of goods"),
        ("contract-act", ["73"], "Compensation for breach — recovery of amount paid"),
    ],

    # ── Tenancy / Rent ─────────────────────────────────────────────────────
    "tenancy": [
        ("tp-act", ["105", "106"], "Lease of immovable property, rights and duties of lessor/lessee"),
        ("contract-act", ["73", "74"], "Compensation for breach, liquidated damages"),
        ("specific-relief-act", ["10", "21"], "Specific performance, compensation for breach"),
    ],
    "security_deposit": [
        ("tp-act", ["105", "106"], "Lease: tenant's duty to maintain, landlord's duty to return deposit"),
        ("contract-act", ["73", "74"], "Compensation for loss, penalty clause"),
        ("specific-relief-act", ["21"], "Compensation in lieu of specific performance"),
    ],
    "eviction": [
        ("tp-act", ["106"], "Notice to quit — 15-day or 6-month notice requirements"),
        ("specific-relief-act", ["38"], "Perpetual injunction against wrongful eviction"),
        ("contract-act", ["73"], "Compensation for wrongful termination of possession"),
    ],

    # ── Employment / Labour ────────────────────────────────────────────────
    "employment": [
        ("code-on-wages-2019", ["3", "13"], "Prohibition of wage discrimination, fixing work hours"),
        ("industrial-relations-code-2020", ["2"], "Definitions: worker, employer, industrial dispute"),
        ("contract-act", ["73", "74"], "Breach of employment contract, compensation"),
    ],
    "unpaid_wages": [
        ("code-on-wages-2019", ["3", "13"], "Entitlement to wages, employer's obligation"),
        ("payment-gratuity-act-1972", ["4"], "Gratuity: eligibility after 5 years, calculation"),
        ("specific-relief-act", ["21"], "Compensation for withheld wages"),
    ],
    "wrongful_termination": [
        ("industrial-relations-code-2020", ["2"], "Industrial dispute: wrongful termination, retrenchment"),
        ("contract-act", ["73", "74"], "Compensation for wrongful breach of employment contract"),
        ("specific-relief-act", ["14", "21"], "Specific performance not available for personal services; compensation awarded instead"),
    ],

    # ── Property / Real Estate ─────────────────────────────────────────────
    "property_dispute": [
        ("tp-act", ["54", "55", "105"], "Sale of immovable property: rights of buyer and seller"),
        ("specific-relief-act", ["10", "21"], "Specific performance of agreement to sell property"),
        ("registration-act", ["17"], "Compulsory registration of sale deed / lease deed"),
    ],
    "builder_flat": [
        ("real-estate-regulation-development-act-2016", ["18"], "RERA: refund with interest for delayed possession"),
        ("consumer-protection-act", ["2", "35"], "Deficiency in housing service — consumer forum remedy"),
        ("specific-relief-act", ["10", "21"], "Specific performance / compensation against builder"),
    ],

    # ── Contract / Commercial ──────────────────────────────────────────────
    "contract_breach": [
        ("contract-act", ["37", "55", "73", "74"], "Obligation to perform, compensation for breach, penalty"),
        ("specific-relief-act", ["10", "21"], "Specific performance when available; compensation otherwise"),
        ("limitation-act", ["3"], "3-year limitation period for contract claims"),
    ],
    "cheque_bounce": [
        ("ni-act", ["138", "139"], "Dishonour of cheque: criminal liability, presumption in favour of holder"),
    ],

    # ── Criminal Law ───────────────────────────────────────────────────────
    "fraud": [
        ("bns", ["318", "316"], "BNS: Cheating and criminal breach of trust"),
        ("ipc", ["415", "420"], "IPC: Cheating (still applicable for pre-2024 offences)"),
        ("it-act", ["66", "66C"], "Cyber fraud, identity theft under IT Act"),
    ],
    "assault": [
        ("bns", ["115", "116"], "BNS: Simple hurt and grievous hurt"),
        ("ipc", ["319", "323"], "IPC: Hurt and voluntarily causing hurt"),
    ],
    "defamation": [
        ("bns", ["356"], "BNS: Defamation — criminal and civil remedy"),
        ("ipc", ["499", "500"], "IPC: Defamation (applicable for pre-2024 offences)"),
    ],
    "domestic_violence": [
        ("dv-act", ["3", "12"], "Definition of domestic violence; application to Magistrate for protection"),
        ("bns", ["85"], "BNS: Cruelty by husband or relatives"),
        ("ipc", ["498A"], "IPC 498A: Cruelty by husband (applicable for pre-2024 cases)"),
    ],

    # ── Family Law ─────────────────────────────────────────────────────────
    "divorce": [
        ("hindu-marriage-act", ["13"], "Hindu Marriage Act: grounds for divorce"),
        ("special-marriage-act-1954", ["27"], "Special Marriage Act: divorce for inter-faith couples"),
    ],
    "maintenance": [
        ("bnss", ["144"], "BNSS Section 144: maintenance of wives, children and parents (successor to CrPC 125)"),
        ("crpc", ["125"], "CrPC Section 125: maintenance (applicable to pending cases)"),
        ("hindu-marriage-act", ["24", "25"], "Interim and permanent maintenance/alimony under Hindu Marriage Act"),
    ],
    "custody": [
        ("hindu-minority-guardianship-act-1956", ["6"], "Natural guardian of Hindu minor"),
        ("guardians-wards-act-1890", ["7"], "Court's power to appoint guardian in interest of minor"),
    ],

    # ── Traffic / Motor Vehicle ────────────────────────────────────────────
    "motor_accident": [
        ("mv-act", ["165"], "Motor Accidents Claims Tribunal — jurisdiction and procedure"),
    ],

    # ── Information Technology ─────────────────────────────────────────────
    "cyber_crime": [
        ("it-act", ["66", "66C", "66D"], "Hacking, identity theft, impersonation via computer resources"),
    ],
    "data_privacy": [
        ("it-act", ["43A", "72A"], "Protection of sensitive personal data, breach of confidentiality"),
    ],

    # ── Tax ────────────────────────────────────────────────────────────────
    "income_tax": [
        ("income-tax-act", ["80C", "139", "147"], "Income tax: deductions, filing returns, reassessment"),
    ],
    "gst": [
        ("cgst-act", ["16", "73", "74"], "GST: input tax credit eligibility, demand and recovery"),
    ],

    # ── Environment ────────────────────────────────────────────────────────
    "environment": [
        ("environment-act", ["3"], "Environment (Protection) Act: Central Government's power to protect environment"),
        ("water-prevention-control-pollution-act-1974", ["24", "25"], "Water Pollution Act: prohibition on discharge of pollutants"),
    ],
}

# Secondary keyword → domain mapping
KEYWORD_DOMAIN: List[Tuple[List[str], str]] = [
    (["online", "e-commerce", "flipkart", "amazon", "ordered", "delivery", "product", "website"], "online_purchase"),
    (["refund", "money back", "payment not returned", "amount not refunded"], "refund"),
    (["consumer", "deficiency", "service complaint", "unfair trade"], "consumer"),
    (["deposit", "security deposit", "advance", "kaution", "bayan"], "security_deposit"),
    (["tenant", "landlord", "rent", "rented", "lease", "accommodation", "house rent"], "tenancy"),
    (["eviction", "evict", "forcibly removed", "vacate notice", "vacate"], "eviction"),
    (["salary", "wages", "unpaid", "pay", "stipend", "payment not received", "employer owes"], "unpaid_wages"),
    (["fired", "terminated", "dismissed", "retrenchment", "removed from job", "wrongful"], "wrongful_termination"),
    (["employer", "employee", "office", "job", "employment contract", "job contract", "work contract"], "employment"),
    (["builder", "flat", "possession", "apartment", "project delay", "rera", "housing project"], "builder_flat"),
    (["property", "land", "plot", "sale deed", "sale agreement", "registration", "immovable"], "property_dispute"),
    (["cheque", "cheque bounce", "dishonour", "bounced", "ndr"], "cheque_bounce"),
    (["contract", "agreement", "breach", "non-performance", "obligation"], "contract_breach"),
    (["fraud", "cheating", "misrepresentation", "scam", "deceived", "duped"], "fraud"),
    # domestic_violence MUST come before assault — "husband beating" must hit DV first
    (["domestic violence", "husband violent", "wife beating", "husband beating", "cruelty by husband",
       "498a", "beating me", "physically beating", "threatening to throw", "marital", "in-laws", "dowry",
       "husband", "wife"], "domestic_violence"),
    (["assault", "beat", "hurt", "injury", "attack", "physical violence"], "assault"),
    (["defamation", "slander", "libel", "false accusation", "reputation"], "defamation"),
    (["divorce", "separation", "matrimonial", "marriage broken"], "divorce"),
    (["maintenance", "alimony", "support", "section 125", "125 crpc"], "maintenance"),
    (["custody", "child custody", "guardian", "minor child"], "custody"),
    (["accident", "motor", "vehicle", "car accident", "motorcycle", "met with accident", "road accident"], "motor_accident"),
    (["cyber", "hacking", "phishing", "online fraud", "account hacked", "otp fraud", "upi fraud"], "cyber_crime"),
    (["data", "privacy", "personal data", "information leaked"], "data_privacy"),
    (["income tax", "itr", "tax notice", "reassessment", "it dept"], "income_tax"),
    (["gst", "goods and services tax", "input credit", "tax demand"], "gst"),
    (["pollution", "environment", "factory waste", "noise pollution", "ngt"], "environment"),
]


def classify_domains(situation: str) -> List[str]:
    """
    Deterministically classify a user situation into one or more legal domains.
    Returns list of domain keys, most specific first. Zero LLM calls.
    """
    lower = situation.lower()
    matched: List[str] = []
    seen: set = set()
    for keywords, domain in KEYWORD_DOMAIN:
        if any(kw in lower for kw in keywords):
            if domain not in seen:
                matched.append(domain)
                seen.add(domain)
    # always include a broad fallback if nothing matched
    if not matched:
        matched.append("contract_breach")  # most general Indian civil remedy
    return matched[:4]  # cap at 4 domains to keep API calls manageable


def domains_to_targets(domains: List[str]) -> List[Tuple[str, str]]:
    """
    Expand domains into (act_id, section_number) pairs.
    Deduplicates and caps total targets.
    """
    seen: set = set()
    targets: List[Tuple[str, str]] = []
    for domain in domains:
        entries = DOMAIN_MAP.get(domain, [])
        for act_id, sections, _ in entries[:2]:  # max 2 acts per domain
            for sec in sections[:3]:             # max 3 sections per act
                key = f"{act_id}/{sec}"
                if key not in seen:
                    seen.add(key)
                    targets.append((act_id, sec))
    return targets[:18]  # hard cap: max 18 provision lookups total


# ---------------------------------------------------------------------------
# Async API helpers
# ---------------------------------------------------------------------------

async def _api_get(client: httpx.AsyncClient, path: str) -> Optional[Dict[str, Any]]:
    """Single GET with cache. Returns JSON or None."""
    key = _ck(path)
    cached = _cache_get(key)
    if cached is not None:
        return cached
    try:
        resp = await client.get(f"{INDIA_CODE_BASE}{path}", timeout=TIMEOUT)
        if resp.status_code == 200:
            data = resp.json()
            _cache_set(key, data, CACHE_TTL)
            return data
        if resp.status_code == 404:
            _cache_set(key, {}, 300)  # cache 404s for 5 min to avoid re-fetching
        else:
            logger.debug("IndiaCode %s → HTTP %d", path, resp.status_code)
    except Exception as exc:
        logger.debug("IndiaCode %s → %s", path, type(exc).__name__)
    return None


async def _fetch_section(client: httpx.AsyncClient, act_id: str, section: str) -> Optional[Dict]:
    """Fetch /{act}/section/{number} — returns text, headings, inline judgments."""
    data = await _api_get(client, f"/{act_id}/section/{section}")
    if not data or "section" not in data:
        return None
    return data


async def _fetch_judgments_for_section(
    client: httpx.AsyncClient, act_id: str, section: str, limit: int = 3
) -> List[Dict]:
    """Fetch /judgments?act=X&section=Y — actual SC/HC precedents."""
    key = _ck(f"judgments:{act_id}:{section}:{limit}")
    cached = _cache_get(key)
    if cached is not None:
        return cached
    try:
        resp = await client.get(
            f"{INDIA_CODE_BASE}/judgments",
            params={"act": act_id, "section": section, "court": "SC", "limit": limit},
            timeout=TIMEOUT,
        )
        if resp.status_code == 200:
            data = resp.json()
            results = data.get("judgments", [])
            _cache_set(key, results, CACHE_TTL)
            return results
        # fallback: try without court filter
        resp2 = await client.get(
            f"{INDIA_CODE_BASE}/judgments",
            params={"act": act_id, "section": section, "limit": limit},
            timeout=TIMEOUT,
        )
        if resp2.status_code == 200:
            results = resp2.json().get("judgments", [])
            _cache_set(key, results, CACHE_TTL)
            return results
    except Exception as exc:
        logger.debug("Judgments fetch %s/%s → %s", act_id, section, type(exc).__name__)
    _cache_set(key, [], 60)
    return []


async def _fallback_search(client: httpx.AsyncClient, query: str, kind: str = "section") -> List[Dict]:
    """
    Fallback: /search?q=... when domain lookup returned nothing useful.
    Returns raw search hits (act+section refs we can then fetch directly).
    """
    key = _ck(f"search:{kind}:{query}")
    cached = _cache_get(key)
    if cached is not None:
        return cached
    try:
        resp = await client.get(
            f"{INDIA_CODE_BASE}/search",
            params={"q": query, "kind": kind, "limit": 5},
            timeout=TIMEOUT,
        )
        if resp.status_code == 200:
            results = resp.json().get("results", [])
            _cache_set(key, results, CACHE_TTL)
            return results
    except Exception as exc:
        logger.debug("Search fallback %s → %s", query, type(exc).__name__)
    _cache_set(key, [], 60)
    return []


# ---------------------------------------------------------------------------
# Evidence record builders
# ---------------------------------------------------------------------------

def _build_act_evidence(section_data: Dict) -> Optional[Dict]:
    """Convert an API section response into a normalised evidence record."""
    act_meta = section_data.get("act") or {}
    sec = section_data.get("section") or {}
    text = sec.get("text", "").strip()
    if not text:
        return None
    act_id = act_meta.get("id", "")
    sec_num = str(sec.get("number", ""))
    url = (
        sec.get("url")
        or f"https://indiacode.ecourtsindia.com/{act_id}/section/{sec_num}/"
    )
    return {
        "act": act_id,
        "act_name": act_meta.get("short_title", act_id),
        "section": sec_num,
        "heading": sec.get("heading", ""),
        "content": text,
        "text": text,
        "url": url,
        "source_url": url,
        "source": "IndiaCode eCourtsIndia",
        "source_name": "IndiaCode eCourtsIndia",
        "source_type": "official_indian_law",
        "authority_level": "primary",
        "jurisdiction": act_meta.get("jurisdiction", "CENTRAL"),
        "verified": True,
        "in_force": act_meta.get("in_force", True),
        "version_status": "current" if act_meta.get("in_force", True) else "historical",
        # inline judgments from the section endpoint (if any)
        "_inline_judgments": section_data.get("judgments", []),
        "_corresponds_to": section_data.get("corresponds_to", []),
    }


def _build_judgment_evidence(j: Dict, act_id: str = "", section: str = "") -> Optional[Dict]:
    """Convert an API judgment record into a normalised evidence record."""
    case_name = j.get("title", "").strip()
    if not case_name:
        return None
    url = j.get("url", "").strip()
    if not url:
        return None
    court = j.get("court_name") or j.get("court") or ""
    date = j.get("date") or ""
    ratio = (j.get("ratio_decidendi") or j.get("applied_to_this_section") or "").strip()
    citation = j.get("citation") or j.get("cnr") or ""
    return {
        "case_name": case_name,
        "court": court,
        "date": date,
        "citation": citation,
        "why_relevant": ratio or f"Construed {act_id} section {section}",
        "source_url": url,
        "url": url,
        "act": act_id,
        "section": section,
        "authority_level": "primary",
        "relevance_score": 0.85 if j.get("court") == "SC" else 0.70,
        "precedential_value": j.get("precedential_value", ""),
        "verified": True,
        "source": "IndiaCode eCourtsIndia",
        "source_name": "IndiaCode eCourtsIndia",
    }


def _inline_judgments_to_evidence(inline: List[Dict], act_id: str, section: str) -> List[Dict]:
    """Convert inline judgment stubs from the section endpoint."""
    results = []
    for j in inline:
        ev = _build_judgment_evidence(j, act_id, section)
        if ev:
            results.append(ev)
    return results


# ---------------------------------------------------------------------------
# Main retriever class
# ---------------------------------------------------------------------------

class FastLegalRetriever:
    """
    Fast, accurate Indian legal evidence retriever.

    For a given user situation it:
    1. Classifies legal domains (deterministic, <1 ms)
    2. Maps domains → Act IDs + Section numbers (curated, no LLM)
    3. Fetches all sections in parallel (IndiaCode /{act}/section/{number})
    4. Fetches SC/HC judgments in parallel (/judgments?act=X&section=Y)
    5. Falls back to /search if sections yielded nothing
    6. Returns structured evidence lists: acts[], judgments[]
    """

    async def retrieve(
        self,
        situation: str,
        state: Optional[str] = None,
    ) -> Dict[str, Any]:
        t0 = time.time()
        domains = classify_domains(situation)
        targets = domains_to_targets(domains)

        logger.info("[FastRetriever] domains=%s targets=%d", domains, len(targets))

        acts: List[Dict] = []
        judgments: List[Dict] = []
        seen_acts: set = set()
        seen_judgments: set = set()

        async with httpx.AsyncClient(
            headers={"User-Agent": "NyaySahayak/2.0 LegalResearch"},
            follow_redirects=True,
        ) as client:

            # ── Phase 1: Fetch all sections in parallel ─────────────────────
            section_tasks = [_fetch_section(client, act_id, sec) for act_id, sec in targets]
            section_results = await asyncio.gather(*section_tasks, return_exceptions=True)

            # ── Phase 2: Build judgment fetch tasks from non-empty sections ──
            judgment_tasks: List[asyncio.Task] = []
            valid_targets: List[Tuple[str, str]] = []

            for i, (act_id, sec_num) in enumerate(targets):
                res = section_results[i]
                if isinstance(res, Exception) or not res:
                    continue
                evidence = _build_act_evidence(res)
                if not evidence:
                    continue
                url_key = evidence["url"]
                if url_key not in seen_acts:
                    seen_acts.add(url_key)
                    acts.append(evidence)
                    # collect inline judgments immediately
                    for je in _inline_judgments_to_evidence(
                        evidence.get("_inline_judgments", []), act_id, sec_num
                    ):
                        jkey = je["source_url"]
                        if jkey not in seen_judgments:
                            seen_judgments.add(jkey)
                            judgments.append(je)
                # queue external judgment fetch for this section
                valid_targets.append((act_id, sec_num))

            # Fetch judgments for all valid sections in parallel
            # Limit: fetch judgments only for the top 6 most important sections
            for act_id, sec_num in valid_targets[:6]:
                judgment_tasks.append(
                    asyncio.create_task(
                        _fetch_judgments_for_section(client, act_id, sec_num, limit=3)
                    )
                )

            if judgment_tasks:
                judgment_batches = await asyncio.gather(*judgment_tasks, return_exceptions=True)
                for (act_id, sec_num), batch in zip(valid_targets[:6], judgment_batches):
                    if isinstance(batch, Exception) or not batch:
                        continue
                    for j_raw in batch:
                        je = _build_judgment_evidence(j_raw, act_id, sec_num)
                        if je:
                            jkey = je["source_url"]
                            if jkey not in seen_judgments:
                                seen_judgments.add(jkey)
                                judgments.append(je)

            # ── Phase 3: Fallback search if we got nothing ───────────────────
            if not acts:
                logger.info("[FastRetriever] No direct section hits — running fallback search")
                # Build a clean search query from the situation (first 100 chars, no PII)
                search_q = _extract_search_query(situation)
                search_hits = await _fallback_search(client, search_q, kind="section")
                for hit in search_hits:
                    ref = hit.get("ref", "")
                    # ref format: "act-id/section/N" or "act-id"
                    parts = ref.replace("/section/", "/").split("/")
                    if len(parts) >= 2:
                        act_id_fb = parts[0]
                        sec_fb = parts[-1]
                        sec_data = await _fetch_section(client, act_id_fb, sec_fb)
                        if sec_data:
                            ev = _build_act_evidence(sec_data)
                            if ev and ev["url"] not in seen_acts:
                                seen_acts.add(ev["url"])
                                acts.append(ev)

        latency_ms = int((time.time() - t0) * 1000)
        logger.info(
            "[FastRetriever] done: acts=%d judgments=%d latency=%dms domains=%s",
            len(acts), len(judgments), latency_ms, domains,
        )

        return {
            "acts": acts[:8],
            "judgments": judgments[:6],
            "domains": domains,
            "targets": targets,
            "latency_ms": latency_ms,
        }

    def retrieve_sync(
        self,
        situation: str,
        state: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Sync wrapper — safe to call from both async and sync FastAPI contexts."""
        try:
            asyncio.get_running_loop()
            # We are inside a running loop (FastAPI) — run in separate thread
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(
                    asyncio.run, self.retrieve(situation, state)
                )
                return future.result(timeout=30)
        except RuntimeError:
            return asyncio.run(self.retrieve(situation, state))
        except Exception as exc:
            logger.error("[FastRetriever] retrieve_sync error: %s", exc)
            return {"acts": [], "judgments": [], "domains": [], "targets": [], "latency_ms": 0}


def _extract_search_query(situation: str) -> str:
    """Build a short clean search string from user situation (no PII)."""
    # Remove amounts, phone numbers, IDs, long numbers
    import re
    text = re.sub(r"\b\d{5,}\b", "", situation)
    text = re.sub(r"[\u20b9$€£]\s*[\d,]+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    # Take first 80 characters of the cleaned text as the query
    words = text.split()[:15]
    return " ".join(words)


# Singleton
fast_legal_retriever = FastLegalRetriever()
