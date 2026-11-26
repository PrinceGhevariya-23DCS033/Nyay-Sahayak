"""
Module 2 — Legal Search: Constitution Search
Only invoked when the Constitution is actually relevant — not forced into every answer.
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
from app.ai.source_verifier import source_verifier

settings = get_settings()
logger = logging.getLogger(__name__)

# Constitution of India articles for quick reference routing
CONSTITUTION_KEYWORDS = {
    "fundamental rights": "Part III (Articles 12-35)",
    "right to equality": "Article 14-18",
    "right to freedom": "Article 19-22",
    "right against exploitation": "Article 23-24",
    "right to religion": "Article 25-28",
    "cultural educational rights": "Article 29-30",
    "right to constitutional remedies": "Article 32",
    "directive principles": "Part IV (Articles 36-51)",
    "fundamental duties": "Article 51A",
    "president": "Articles 52-78",
    "parliament": "Articles 79-122",
    "judiciary": "Articles 124-147",
    "state legislature": "Articles 168-212",
    "high courts": "Articles 214-231",
    "supreme court": "Articles 124-147",
    "writ": "Article 32, Article 226",
    "habeas corpus": "Article 21, Article 32",
    "discrimination": "Article 14, Article 15, Article 16",
    "speech freedom": "Article 19(1)(a)",
    "privacy": "Article 21",
    "life liberty": "Article 21",
    "property": "Article 300A",
    "emergency": "Articles 352-360",
    "amendment": "Article 368",
    "scheduled tribes": "Articles 342, Fifth Schedule",
    "scheduled castes": "Articles 341, Seventeenth Schedule",
    "trade commerce": "Articles 301-307",
    "citizenship": "Articles 5-11",
}


def _is_constitutionally_relevant(query: str, situation: str = "") -> bool:
    """
    Heuristic: only recommend constitutional search when the query
    touches constitutional themes. Prevents forcing citations every answer.
    """
    combined = (query + " " + situation).lower()
    triggers = [
        "government", "state", "authority", "fundamental right", "article",
        "constitution", "discriminat", "writ", "habeas", "mandamus",
        "certiorari", "prohibition", "public", "civil rights", "freedom",
        "liberty", "equality", "property right", "amendment", "emergency",
        "parliament", "judiciary", "high court", "supreme court",
        "citizenship", "scheduled", "tribe", "caste",
    ]
    return any(t in combined for t in triggers)


class ConstitutionSearch:
    """
    Searches the Constitution of India.
    Invoked ONLY when constitutional provisions are actually relevant.
    """

    def should_search(self, query: str, situation: str = "") -> bool:
        return _is_constitutionally_relevant(query, situation)

    def search(
        self,
        query: str,
        situation: str = "",
        db: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:
        if not self.should_search(query, situation):
            logger.info("Constitution search skipped — not constitutionally relevant.")
            return []

        logger.info("ConstitutionSearch: query='%s'", query)

        # Check cache
        key = hashlib.sha256(f"constitution:{query}".encode()).hexdigest()[:64]
        from app.db.base import SessionLocal
        from app.models.legal_models import LegalCache
        from sqlalchemy import func

        db_cache = SessionLocal()
        try:
            row = db_cache.query(LegalCache).filter(
                LegalCache.cache_key == key,
                LegalCache.expires_at > func.now(),
            ).first()
            if row:
                return row.content
        except Exception as exc:
            logger.warning("Constitution cache read error: %s", exc)
        finally:
            db_cache.close()

        results = source_registry.search(
            source_type=LegalSourceType.CONSTITUTION,
            query=query,
        )

        # Verify
        results = source_verifier.verify_all(results)

        # Cache
        if results:
            db_cache = SessionLocal()
            expires = datetime.utcnow() + timedelta(seconds=settings.LEGAL_CACHE_TTL_STATUTE)
            try:
                db_cache.add(LegalCache(
                    provider="india_code",
                    cache_key=key,
                    content=results,
                    expires_at=expires,
                ))
                db_cache.commit()
            except Exception:
                try:
                    db_cache.rollback()
                except Exception:
                    pass
            finally:
                db_cache.close()

        return results


constitution_search = ConstitutionSearch()
