"""
Module 2 — Legal RAG
Layer 1: Dynamic retrieval of Indian Acts, Constitution, Judgments.
Combines parallel retrieval with BM25 + vector similarity.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.ai.legal_search.act_search import act_search
from app.ai.legal_search.constitution_search import constitution_search
from app.ai.legal_search.judgment_search import judgment_search
from app.ai.source_verifier import source_verifier
from app.legal_sources.indiacode_ecourts import indiacode_ecourts_provider

logger = logging.getLogger(__name__)


class LegalRAG:
    """
    Layer 1 RAG: dynamic retrieval from Indian legal sources.
    Retrieves Acts, Constitution, Judgments in parallel.
    """

    async def retrieve(
        self,
        plan: Dict[str, Any],
        db: Optional[Session] = None,
        limit_per_type: int = 5,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Executes parallel retrieval from all relevant source types.
        Returns dict with 'acts', 'constitutional_refs', 'judgments'.
        """
        situation = " ".join(plan.get("legal_questions", []))
        state = (plan.get("jurisdiction") or {}).get("state")
        act_queries = plan.get("act_queries", [])
        judgment_queries = plan.get("judgment_queries", [])
        rule_queries = plan.get("rule_queries", [])
        const_queries = plan.get("constitutional_queries", [])

        # Run all retrievals concurrently (I/O-bound)
        tasks = []

        # Acts — cap at 2 (avoid redundant searches)
        for q in act_queries[:2]:
            tasks.append(("act", q, self._run_act_search(q, state, db)))

        # Constitution (only if relevant)
        for q in const_queries[:2]:
            tasks.append(("constitution", q, self._run_const_search(q, situation, db)))

        # Judgments — cap at 2
        for q in judgment_queries[:2]:
            tasks.append(("judgment", q, self._run_judgment_search(q, state, db)))

        # Rules — cap at 2
        for q in rule_queries[:2]:
            tasks.append(("rule", q, self._run_rule_search(q, state, db)))

        # Await all
        acts: List[Dict] = []
        constitutional_refs: List[Dict] = []
        judgments: List[Dict] = []
        rules: List[Dict] = []
        current_law_checks: List[Dict] = []
        retrieval_errors: List[str] = []
        source_statuses = {
            "indiacode": indiacode_ecourts_provider.last_status,
        }

        if tasks:
            # Each task is individually time-bounded (8 s) so a slow source
            # cannot block the entire request. Other sources continue normally.
            async def _bounded(coro, timeout: float = 8.0):
                try:
                    return await asyncio.wait_for(coro, timeout=timeout)
                except asyncio.TimeoutError:
                    raise asyncio.TimeoutError("retrieval timeout")

            coroutines = [_bounded(t[2]) for t in tasks]
            results = await asyncio.gather(*coroutines, return_exceptions=True)
            for i, (rtype, query, _) in enumerate(tasks):
                res = results[i]
                if isinstance(res, Exception):
                    logger.warning("RAG retrieval error for %s '%s': %s", rtype, query, res)
                    retrieval_errors.append(f"{rtype}: {type(res).__name__}")
                    continue
                if rtype == "act":
                    acts.extend(res or [])
                elif rtype == "constitution":
                    constitutional_refs.extend(res or [])
                elif rtype == "judgment":
                    judgments.extend(res or [])
                elif rtype == "rule":
                    rules.extend(res or [])

        try:
            current_law_checks = await indiacode_ecourts_provider.current_law_checks(
                plan.get("situation", situation)
            )
        except Exception as exc:
            logger.warning("IndiaCode current-law check failed: %s", type(exc).__name__)
            retrieval_errors.append(f"current_law_checks: {type(exc).__name__}")

        source_statuses["indiacode"] = indiacode_ecourts_provider.last_status
        if indiacode_ecourts_provider.last_status == "INDIACODE_ERROR":
            retrieval_errors.append("INDIACODE_ERROR")

        # Deduplicate by URL
        acts = [
            act for act in self._dedup(acts)
            if act.get("verified") and act.get("content") and act.get("source_url")
        ][:limit_per_type]
        constitutional_refs = self._dedup(constitutional_refs)[:3]
        judgments = [
            judgment for judgment in self._dedup(judgments)
            if judgment.get("authority_level") == "primary"
            and judgment.get("case_name")
            and judgment.get("court")
            and judgment.get("source_url")
            and not judgment.get("retrieval_note")
        ][:limit_per_type]
        
        rules = [
            rule for rule in self._dedup(rules)
            if rule.get("verified") and rule.get("content") and rule.get("source_url")
        ][:limit_per_type]

        logger.info(
            "LegalRAG retrieved: acts=%d, const=%d, judgments=%d, rules=%d",
            len(acts), len(constitutional_refs), len(judgments), len(rules)
        )
        logger.info(
            "[RAG] retrieval -> result_count=%d statuses=%s",
            len(acts) + len(constitutional_refs) + len(judgments) + len(rules), source_statuses,
        )
        logger.info(
            "[LEGAL] verified sources -> count=%d",
            len(acts) + len(constitutional_refs) + len(judgments) + len(rules),
        )

        return {
            "acts": acts,
            "constitutional_refs": constitutional_refs,
            "judgments": judgments,
            "rules": rules,
            "current_law_checks": current_law_checks,
            "retrieval_errors": retrieval_errors,
            "source_statuses": source_statuses,
            "total": len(acts) + len(constitutional_refs) + len(judgments) + len(rules),
        }

    # ------------------------------------------------------------------
    # Sync wrappers for asyncio.gather

    async def _run_act_search(self, query: str, state: Optional[str], db) -> List[Dict]:
        results = await asyncio.to_thread(act_search.search, query, state=state, db=db)
        verified = [item for item in results if item.get("verified") and item.get("content")]
        if state and not verified:
            logger.info("[LEGAL] India-wide fallback -> %s", query)
            return await asyncio.to_thread(act_search.search, query, state=None, db=db)
        if state:
            logger.info("[LEGAL] State search -> %s (%s)", state, query)
        return results

    async def _run_const_search(self, query: str, situation: str, db) -> List[Dict]:
        return await asyncio.to_thread(constitution_search.search, query, situation, db)

    async def _run_judgment_search(self, query: str, state: Optional[str], db) -> List[Dict]:
        results = await asyncio.to_thread(judgment_search.search, query, state=state, db=db)
        verified = [item for item in results if item.get("authority_level") == "primary" and item.get("source_url")]
        if state and not verified:
            logger.info("[LEGAL] India-wide fallback -> judgment %s", query)
            return await asyncio.to_thread(judgment_search.search, query, state=None, db=db)
        return results

    async def _run_rule_search(self, query: str, state: Optional[str], db) -> List[Dict]:
        results = await asyncio.to_thread(indiacode_ecourts_provider.search_rules, query, filters={"state": state})
        verified = [item for item in results if item.get("verified")]
        if state and not verified:
            logger.info("[LEGAL] India-wide fallback -> rule %s", query)
            return await asyncio.to_thread(indiacode_ecourts_provider.search_rules, query, filters={"state": None})
        return results

    # ------------------------------------------------------------------

    def _dedup(self, items: List[Dict]) -> List[Dict]:
        seen = set()
        unique = []
        for item in items:
            key = item.get("url", "") or str(item.get("act_name", item.get("case_name", id(item))))
            if key not in seen:
                seen.add(key)
                unique.append(item)
        return unique

    def retrieve_sync(
        self,
        plan: Dict[str, Any],
        db: Optional[Session] = None,
        limit_per_type: int = 5,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Synchronous wrapper for non-async contexts."""
        try:
            try:
                asyncio.get_running_loop()
            except RuntimeError:
                return asyncio.run(self.retrieve(plan, db, limit_per_type))
            else:
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(asyncio.run, self.retrieve(plan, db, limit_per_type))
                    return future.result()
        except Exception as exc:
            logger.error("LegalRAG.retrieve_sync error: %s", exc)
            return {
                "acts": [], "constitutional_refs": [], "judgments": [], "rules": [],
                "current_law_checks": [], "retrieval_errors": [type(exc).__name__],
                "source_statuses": {"rag": "RETRIEVAL_ERROR"},
                "total": 0,
            }


legal_rag = LegalRAG()
