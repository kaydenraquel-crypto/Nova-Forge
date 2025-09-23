"""Base classes for Nova Forge connector implementations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Dict, Any

from .protocols import ConnectorRequest, ConnectorResult


class BaseConnector(ABC):
    """Abstract connector definition providing lifecycle hooks."""

    name: str
    capabilities: List[str]

    def __init__(self, name: str, capabilities: List[str]) -> None:
        self.name = name
        self.capabilities = capabilities

    @abstractmethod
    def execute(self, request: ConnectorRequest) -> ConnectorResult:
        """Execute the connector against the provided request."""

    def health(self) -> bool:
        """Return True if the connector is ready to accept work."""
        return True

    def close(self) -> None:
        """Optional hook for releasing connector resources."""
        return None

    # Additional methods that may be expected by some parts of the system
    async def authenticate(self) -> bool:
        """Authenticate with the agent - default implementation"""
        return True

    async def get_capabilities(self) -> Dict[str, Any]:
        """Get agent-specific capabilities - default implementation"""
        return {
            "name": self.name,
            "capabilities": self.capabilities,
            "type": "mcp_connector"
        }

    async def validate_message(self, message: Any) -> bool:
        """Validate agent-specific message format - default implementation"""
        return True


__all__ = ["BaseConnector"]