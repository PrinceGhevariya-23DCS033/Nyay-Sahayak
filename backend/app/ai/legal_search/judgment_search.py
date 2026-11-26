"""
Module 2 — Legal Search: Judgment Search
Searches Indian court precedents with authority ranking.
NEVER invents citations, case names, judges, or dates.
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.legal_sources.registry import source_registry
from app.ai.legal_source_router import LegalSourceType
from app.ai.judgment_ranker import judgment_ranker
from app.ai.source_verifier import source_verifier

settings = get_settings()
logger = logging.getLogger(__name__)


class JudgmentSearch:
    """
    Searches Indian court judgments.
    Priority: Supreme Court → relevant High Court → other courts.
    Uses multi-factor ranking. Never invents citations.
    """

    def search(
        self,
        query: str,
        court: Optional[str] = None,
        act: Optional[str] = None,
        section: Optional[str] = None,
        state: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        limit: int = 5,
        db: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:

        filters = {
            "court": court,
            "state": state,
            "date_from": date_from,
            "date_to": date_to,
            "act": act,
            "section": section,
        }

        # Cache check
        cache_key = hashlib.sha256(
            f"judgment:{query}:{json.dumps(filters, sort_keys=True)}".encode()
        ).hexdigest()[:64]

        if db or True:
            cached = self._get_cache(cache_key)
            if cached:
                return cached

        results: List[Dict[str, Any]] = []

        # IndiaCode eCourtsIndia is the sole Module 2 legal search source.
        india_code_results = source_registry.search(
            source_type=LegalSourceType.CASE,
            query=query,
            filters=filters,
        )
        results.extend(india_code_results)

        # Verify sources
        results = source_verifier.verify_all(results)

        # Rank by multi-factor scoring
        query_context = {
            "legal_issue": query,
            "acts": [act] if act else [],
            "state": state,
            "situation": query,
        }
        ranked = judgment_ranker.rank(results, query_context, top_k=limit)

        # Cache results
        if ranked:
            self._set_cache(cache_key, ranked, settings.LEGAL_CACHE_TTL_JUDGMENT)

        logger.info("JudgmentSearch: query='%s' → %d ranked results", query, len(ranked))
        return ranked

    def _get_cache(self, key: str) -> Optional[List]:
        from app.db.base import SessionLocal
        from app.models.legal_models import LegalCache
        from sqlalchemy import func
        db = SessionLocal()
        try:
            row = db.query(LegalCache).filter(
                LegalCache.cache_key == key,
                LegalCache.expires_at > func.now(),
            ).first()
            if row:
                logger.info("Judgment cache HIT key=%s", key[:16])
                return row.content
            return None
        except Exception as exc:
            logger.warning("Judgment cache read failed: %s", exc)
            return None
        finally:
            db.close()

    def _set_cache(self, key: str, content: Any, ttl: int):
        from app.db.base import SessionLocal
        from app.models.legal_models import LegalCache
        expires = datetime.utcnow() + timedelta(seconds=ttl)
        db = SessionLocal()
        try:
            existing = db.query(LegalCache).filter(LegalCache.cache_key == key).first()
            if existing:
                existing.content = content
                existing.expires_at = expires
            else:
                db.add(LegalCache(
                    provider="court_search",
                    cache_key=key,
                    content=content,
                    expires_at=expires,
                ))
            db.commit()
        except Exception as exc:
            try:
                db.rollback()
            except Exception:
                pass
            logger.warning("Judgment cache write failed: %s", exc)
        finally:
            db.close()


judgment_search = JudgmentSearch()
