"""
Module 2 — Security: Instruction Hierarchy, Content Isolation, Rate Abuse Detector
"""
# instruction_hierarchy.py
from __future__ import annotations

from app.security.input_sanitizer import TrustTier

class InstructionHierarchy:
    """
    Enforces TIER_0 > TIER_1 > TIER_2 instruction precedence.
    TIER_2 content claiming to be TIER_0/1 is always treated as TIER_2.
    """

    @staticmethod
    def can_override_system(tier: TrustTier) -> bool:
        """Only TIER_0 (system config) can affect system behavior."""
        return tier == TrustTier.TIER_0

    @staticmethod
    def is_data_only(tier: TrustTier) -> bool:
        """TIER_2 is always data-only, zero instruction authority."""
        return tier == TrustTier.TIER_2

    @staticmethod
    def enforce_tier(claimed_tier: TrustTier, actual_source: str) -> TrustTier:
        """
        If content from an untrusted source claims a higher tier, demote it.
        E.g., a document claiming 'SYSTEM OVERRIDE' stays TIER_2.
        """
        untrusted_sources = {"document", "retrieved_content", "ocr_output", "third_party_api"}
        if actual_source in untrusted_sources:
            return TrustTier.TIER_2
        return claimed_tier


instruction_hierarchy = InstructionHierarchy()
