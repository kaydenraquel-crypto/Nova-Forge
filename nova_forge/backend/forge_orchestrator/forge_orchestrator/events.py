"""Deprecated event helpers retained for backwards compatibility."""

from __future__ import annotations

import warnings
from typing import Optional

from redis import Redis

from .cache.event_publisher import BaseEventPublisher, NullEventPublisher, RedisEventPublisher
from .cache.redis_client import RedisManager


def get_event_publisher(client: Optional[Redis]) -> BaseEventPublisher:
    """Create a RedisEventPublisher from a plain redis client."""

    warnings.warn(
        "backend.forge_orchestrator.events.get_event_publisher() is deprecated; "
        "use RedisEventPublisher.from_client() or RedisManager directly.",
        DeprecationWarning,
        stacklevel=2,
    )
    if client is None:
        return NullEventPublisher()
    manager = RedisManager.from_client(client)
    return RedisEventPublisher(manager)


__all__ = [
    "BaseEventPublisher",
    "NullEventPublisher",
    "RedisEventPublisher",
    "get_event_publisher",
]
