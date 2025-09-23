"""Redis-backed event publishing utilities.""" 

from __future__ import annotations

import json
import logging
import time
from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, Mapping, Optional, Sequence

from redis import Redis
from redis.exceptions import ConnectionError as RedisConnectionErrorRaw, TimeoutError

from .redis_client import RedisClientConfig, RedisConnectionError, RedisManager, SentinelEndpoint

JsonDumps = Callable[[Mapping[str, Any]], str]


class BaseEventPublisher(ABC):
    """Minimal interface for Nova Forge event emitters."""

    @abstractmethod
    def publish(self, channel: str, event: Mapping[str, Any]) -> None:
        """Publish an event to a channel."""


class NullEventPublisher(BaseEventPublisher):
    """Fallback publisher that discards events."""

    def publish(self, channel: str, event: Mapping[str, Any]) -> None:  # pragma: no cover
        return None


class RedisEventPublisher(BaseEventPublisher):
    """Redis Pub/Sub based publisher with retry and backoff behaviour."""

    def __init__(
        self,
        client_manager: RedisManager,
        *,
        prefix: str = "forge",
        max_retries: int = 3,
        retry_backoff_seconds: float = 0.2,
        json_dumps: Optional[JsonDumps] = None,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self._manager = client_manager
        self._prefix = prefix
        self._max_retries = max(1, max_retries)
        self._retry_backoff_seconds = max(0.0, retry_backoff_seconds)
        self._json_dumps = json_dumps or (lambda payload: json.dumps(payload, default=str))
        self._logger = logger or logging.getLogger("nova_forge.redis.publisher")

    def publish(self, channel: str, event: Mapping[str, Any]) -> None:
        payload = self._json_dumps(event)
        formatted_channel = self._format_channel(channel)
        backoff = self._retry_backoff_seconds
        for attempt in range(1, self._max_retries + 1):
            client = self._manager.try_get_client()
            if client is None:
                self._logger.warning(
                    "Redis publisher unable to acquire client (attempt %s/%s)",
                    attempt,
                    self._max_retries,
                )
                time.sleep(backoff * attempt)
                continue
            try:
                client.publish(formatted_channel, payload)
                return
            except (RedisConnectionErrorRaw, TimeoutError) as exc:
                self._logger.warning(
                    "Redis publish to %s failed on attempt %s/%s: %s",
                    formatted_channel,
                    attempt,
                    self._max_retries,
                    exc,
                )
                self._manager.reset()
                time.sleep(backoff * attempt)
            except Exception:
                self._logger.debug("Unexpected error while publishing", exc_info=True)
                raise
        raise RedisConnectionError(
            f"Failed to publish to channel {formatted_channel!r} after {self._max_retries} attempts"
        )

    def _format_channel(self, channel: str) -> str:
        return f"{self._prefix}:{channel}" if self._prefix else channel

    @classmethod
    def from_url(
        cls,
        url: str,
        *,
        prefix: str = "forge",
        config_overrides: Optional[Dict[str, Any]] = None,
    ) -> "RedisEventPublisher":
        config = RedisClientConfig(url=url)
        if config_overrides:
            for key, value in config_overrides.items():
                if hasattr(config, key):
                    setattr(config, key, value)
        manager = RedisManager(config)
        return cls(manager, prefix=prefix)

    @classmethod
    def from_client(
        cls,
        client: Redis,
        *,
        prefix: str = "forge",
    ) -> "RedisEventPublisher":
        manager = RedisManager.from_client(client)
        return cls(manager, prefix=prefix)


def get_event_publisher(
    *,
    url: Optional[str] = None,
    prefix: str = "forge",
    sentinel_endpoints: Optional[Mapping[str, int]] = None,
    sentinel_service: Optional[str] = None,
    password: Optional[str] = None,
    sentinel_password: Optional[str] = None,
    ssl: bool = False,
    socket_timeout: float = 5.0,
    retry_attempts: int = 3,
    retry_backoff_seconds: float = 0.2,
) -> BaseEventPublisher:
    """Convenience factory to create a Redis-backed publisher when configuration is simple."""

    if not url and not sentinel_endpoints:
        return NullEventPublisher()
    sentinel_list: Sequence[SentinelEndpoint] = ()
    if sentinel_endpoints:
        sentinel_list = tuple(
            SentinelEndpoint(host=host, port=port) for host, port in sentinel_endpoints.items()
        )
    config = RedisClientConfig(
        url=url,
        password=password,
        sentinel_endpoints=sentinel_list,
        sentinel_service=sentinel_service,
        sentinel_password=sentinel_password,
        ssl=ssl,
        socket_timeout=socket_timeout,
        retry_attempts=retry_attempts,
        retry_backoff_seconds=retry_backoff_seconds,
    )
    manager = RedisManager(config)
    return RedisEventPublisher(manager, prefix=prefix)


__all__ = [
    "BaseEventPublisher",
    "NullEventPublisher",
    "RedisEventPublisher",
    "get_event_publisher",
]
