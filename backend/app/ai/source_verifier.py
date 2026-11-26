"""
Module 2 — Source Verifier
Validates that every retrieved legal source has required metadata.
"""
from __future__ import annotations

import hashlib
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

REQUIRED_FIELDS = ["source_name", "source_type", "authority_level", "url", "jurisdiction"]


class SourceVerifier:
    """
    Validates source metadata.
    Every retrieved legal source must have a minimum set of fields.
    """

    def verify(self, source: Dict[str, Any]) -> Dict[str, Any]:
        """
        Returns the source with a 'verified' flag and any issues noted.
        Does NOT remove the source — caller decides.
        """
        issues = []
        for field in REQUIRED_FIELDS:
            if not source.get(field):
                issues.append(f"missing_{field}")

        # Compute content_hash if content present and hash absent
        if "content" in source and not source.get("content_hash"):
            raw = str(source["content"])
            source["content_hash"] = hashlib.sha256(raw.encode()).hexdigest()

        source["_verified"] = len(issues) == 0
        source["_verification_issues"] = issues

        if issues:
            logger.debug(
                "Source '%s' has verification issues: %s",
                source.get("source_name", "unknown"), issues
            )
        return source

    def verify_all(self, sources: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [self.verify(s) for s in sources]

    def filter_verified(self, sources: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Returns only fully verified sources."""
        return [s for s in sources if s.get("_verified")]

    def build_source_record(
        self,
        source_name: str,
        source_type: str,
        authority_level: str,
        url: str,
        jurisdiction: str = "India",
        retrieved_at: Optional[str] = None,
        publication_date: Optional[str] = None,
        last_updated: Optional[str] = None,
        content: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Helper to construct a properly formed source dict."""
        import datetime
        record: Dict[str, Any] = {
            "source_name": source_name,
            "source_type": source_type,
            "authority_level": authority_level,
            "url": url,
            "jurisdiction": jurisdiction,
            "retrieved_at": retrieved_at or datetime.datetime.utcnow().isoformat(),
        }
        if publication_date:
            record["publication_date"] = publication_date
        if last_updated:
            record["last_updated"] = last_updated
        if content:
            record["content_hash"] = hashlib.sha256(content.encode()).hexdigest()
        return record


# Singleton
source_verifier = SourceVerifier()
