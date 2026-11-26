"""
Module 2 — Legal Sources Base Interface
Every provider must implement this interface.
"""
from __future__ import annotations

import abc
from typing import Any, Dict, List, Optional


class LegalSourceProvider(abc.ABC):
    """
    Abstract base class for all Indian legal source adapters.
    Never create an adapter that invents APIs or bypasses access controls.
    """

    @property
    @abc.abstractmethod
    def name(self) -> str:
        """Unique provider identifier."""

    @property
    @abc.abstractmethod
    def authority_level(self) -> str:
        """primary | licensed | secondary"""

    @abc.abstractmethod
    def search_acts(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Search for Acts by keyword/topic."""

    @abc.abstractmethod
    def get_act(self, act_name: str) -> Optional[Dict[str, Any]]:
        """Retrieve a specific Act by name."""

    @abc.abstractmethod
    def get_section(self, act_name: str, section: str) -> Optional[Dict[str, Any]]:
        """Retrieve a specific section of an Act."""

    @abc.abstractmethod
    def search_judgments(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Search for court judgments."""

    @abc.abstractmethod
    def get_judgment(self, citation: str) -> Optional[Dict[str, Any]]:
        """Retrieve a specific judgment by citation."""

    def search_rules(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Search subordinate legislation / rules. Override if supported."""
        return []

    def search_notifications(self, query: str, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Search government circulars / notifications. Override if supported."""
        return []

    def health_check(self) -> bool:
        """Returns True if the provider is reachable. Override for network providers."""
        return True
