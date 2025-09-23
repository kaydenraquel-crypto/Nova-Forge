"""In-memory registry for Nova Forge connectors."""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, Iterable, List, Optional

from .base import BaseConnector


class ConnectorRegistry:
    """Simple registry that indexes connectors by name and capability."""

    def __init__(self) -> None:
        self._by_name: Dict[str, BaseConnector] = {}
        self._by_capability: Dict[str, List[BaseConnector]] = defaultdict(list)

    def register(self, connector: BaseConnector) -> None:
        self._by_name[connector.name] = connector
        for capability in connector.capabilities:
            self._by_capability[capability].append(connector)

    def get(self, name: str) -> Optional[BaseConnector]:
        return self._by_name.get(name)

    def get_by_capability(self, capability: str) -> Iterable[BaseConnector]:
        return list(self._by_capability.get(capability, []))

    def list_connectors(self) -> List[BaseConnector]:
        return list(self._by_name.values())


__all__ = ["ConnectorRegistry"]