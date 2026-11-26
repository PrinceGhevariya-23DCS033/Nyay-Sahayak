"""
Module 2 — Legal Search: Act Search
Searches Indian Acts via India Code with caching.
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


def _cache_key(query: str, filters: Dict) -> str:
    raw = f"act_search:{query}:{json.dumps(filters, sort_keys=True)}"
    return hashlib.sha256(raw.encode()).hexdigest()[:64]


def _get_db_cache(key: str) -> Optional[Dict]:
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
            logger.info("Act cache HIT for key=%s", key[:16])
            return row.content
        return None
    except Exception as exc:
        logger.warning("Act cache read failed: %s", exc)
        return None
    finally:
        db.close()


def _set_db_cache(key: str, content: Any, provider: str, ttl_secs: int):
    from app.db.base import SessionLocal
    from app.models.legal_models import LegalCache
    expires = datetime.utcnow() + timedelta(seconds=ttl_secs)
    db = SessionLocal()
    try:
        existing = db.query(LegalCache).filter(LegalCache.cache_key == key).first()
        if existing:
            existing.content = content
            existing.expires_at = expires
        else:
            db.add(LegalCache(
                provider=provider,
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
        logger.warning("Cache write failed: %s", exc)
    finally:
        db.close()


class ActSearch:
    """
    Searches Indian Acts from India Code.
    Checks DB cache first (7-day TTL for statute text).
    Never invents act content.
    """

    def search(
        self,
        query: str,
        state: Optional[str] = None,
        section: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> List[Dict[str, Any]]:

        filters = {"state": state, "section": section}
        key = _cache_key(query, filters)

        # Cache check
        cached = _get_db_cache(key)
        if cached:
            return cached

        results = source_registry.search(
            source_type=LegalSourceType.ACT,
            query=query,
            filters=filters,
        )

        # A state Act may exist only as a listed/scanned record. Preserve that
        # metadata but never treat it as verified statutory text.
        if not results and state:
            results = source_registry.search(
                source_type=LegalSourceType.ACT,
                query=query,
                filters={**filters, "listed_only": True},
            )

        # Add section if specified
        if section and results:
            section_results = source_registry.search(
                source_type=LegalSourceType.SECTION,
                query=f"{query} section {section}",
                filters=filters,
            )
            if section_results:
                results = section_results + results

        # Verify sources
        results = source_verifier.verify_all(results)

        # Cache write
        if results:
            _set_db_cache(key, results, "india_code", settings.LEGAL_CACHE_TTL_STATUTE)

        logger.info("ActSearch: query='%s' → %d results", query, len(results))
        return results

    def get_section(
        self,
        act_name: str,
        section: str,
        db: Optional[Session] = None,
    ) -> Optional[Dict[str, Any]]:
        from app.legal_sources.indiacode_ecourts import indiacode_ecourts_provider
        result = indiacode_ecourts_provider.get_section(act_name, section)
        if result:
            source_verifier.verify(result)
        return result


act_search = ActSearch()
