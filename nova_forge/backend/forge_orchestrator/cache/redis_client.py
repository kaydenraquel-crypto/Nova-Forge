"""Redis connection management utilities."""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
import threading
import time
from typing import Optional, Sequence

from redis import Redis
from redis.exceptions import ConnectionError as RedisConnectionErrorRaw, TimeoutError
from redis.sentinel import MasterNotFoundError, Sentinel


@dataclass(frozen=True)
class SentinelEndpoint:
    """Redis Sentinel host/port pair."""

    host: str
    port: int = 26379

    @classmethod
    def parse(cls, value: str) -> "SentinelEndpoint":
        host, _, port_text = value.partition(":")
        port = int(port_text or 26379)
        return cls(host=host.strip(), port=port)


@dataclass
class RedisClientConfig:
    """Configuration options controlling how we connect to Redis."""

    url: Optional[str] = None
    host: str = "localhost"
    port: int = 6379
    db: int = 0
    password: Optional[str] = None
    sentinel_endpoints: Sequence[SentinelEndpoint] = field(default_factory=tuple)
    sentinel_service: Optional[str] = None
    sentinel_password: Optional[str] = None
    ssl: bool = False
    decode_responses: bool = True
    socket_timeout: float = 5.0
    retry_attempts: int = 3
    retry_backoff_seconds: float = 0.5

    def uses_sentinel(self) -> bool:
        return bool(self.sentinel_service and self.sentinel_endpoints)


class RedisConnectionError(RuntimeError):
    """Raised when Redis connectivity cannot be established."""


class _StaticRedisProvider:
    """Adapter that exposes a fixed Redis client through the manager interface."""

    def __init__(self, client: Redis) -> None:
        self._client = client

    def get_client(self) -> Redis:
        return self._client

    def close(self) -> None:
        try:
            self._client.close()
        except Exception:
            pass


class RedisManager:
    """Centralised Redis connection manager with retry and failover support."""

    def __init__(
        self,
        config: RedisClientConfig,
        *,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self._config = config
        self._logger = logger or logging.getLogger("nova_forge.redis")
        self._lock = threading.RLock()
        self._client: Optional[Redis] = None
        self._sentinel: Optional[Sentinel] = None
        self._static_provider: Optional[_StaticRedisProvider] = None

    @classmethod
    def from_client(cls, client: Redis) -> "RedisManager":
        manager = cls(RedisClientConfig())
        manager._client = client
        manager._sentinel = None
        manager._static_provider = _StaticRedisProvider(client)
        return manager

    def get_client(self) -> Redis:
        """Return a healthy Redis client, reconnecting if required."""

        with self._lock:
            client = self._client
            if client is not None:
                if self._is_healthy(client):
                    return client
                self._logger.debug("Existing Redis connection unhealthy; reconnecting")
                self._close_client(client)
            self._client = self._connect_with_retries()
            return self._client

    def try_get_client(self) -> Optional[Redis]:
        try:
            return self.get_client()
        except RedisConnectionError:
            return None

    def reset(self) -> None:
        """Force the next call to obtain a brand-new connection."""

        with self._lock:
            if self._client is not None:
                self._close_client(self._client)
            self._client = None

    def close(self) -> None:
        with self._lock:
            if self._client is not None:
                self._close_client(self._client)
                self._client = None

    def health_check(self) -> bool:
        client = self.try_get_client()
        return bool(client)

    def _connect_with_retries(self) -> Redis:
        attempts = max(1, self._config.retry_attempts)
        delay = max(0.0, self._config.retry_backoff_seconds)
        last_error: Optional[Exception] = None
        for attempt in range(1, attempts + 1):
            try:
                client = self._create_client()
                client.ping()
                self._logger.info("Connected to Redis (attempt %s)", attempt)
                return client
            except (RedisConnectionErrorRaw, TimeoutError, MasterNotFoundError) as exc:
                last_error = exc
                self._logger.warning(
                    "Redis connection attempt %s/%s failed: %s", attempt, attempts, exc
                )
                time.sleep(delay * attempt)
        raise RedisConnectionError("Unable to connect to Redis") from last_error

    def _create_client(self) -> Redis:
        if self._static_provider is not None:
            return self._static_provider.get_client()
        if self._config.uses_sentinel():
            endpoints = [(endpoint.host, endpoint.port) for endpoint in self._config.sentinel_endpoints]
            self._sentinel = Sentinel(
                endpoints,
                socket_timeout=self._config.socket_timeout,
                password=self._config.sentinel_password,
                ssl=self._config.ssl,
            )
            client = self._sentinel.master_for(
                self._config.sentinel_service or "mymaster",
                db=self._config.db,
                password=self._config.password,
                ssl=self._config.ssl,
                socket_timeout=self._config.socket_timeout,
                decode_responses=self._config.decode_responses,
            )
            return client
        if self._config.url:
            return Redis.from_url(
                self._config.url,
                socket_timeout=self._config.socket_timeout,
                decode_responses=self._config.decode_responses,
            )
        return Redis(
            host=self._config.host,
            port=self._config.port,
            db=self._config.db,
            password=self._config.password,
            socket_timeout=self._config.socket_timeout,
            ssl=self._config.ssl,
            decode_responses=self._config.decode_responses,
        )

    def _close_client(self, client: Redis) -> None:
        try:
            client.close()
        except Exception:
            self._logger.debug("Ignoring Redis close error", exc_info=True)

    @staticmethod
    def _is_healthy(client: Redis) -> bool:
        try:
            client.ping()
            return True
        except Exception:
            return False


__all__ = [
    "RedisClientConfig",
    "RedisConnectionError",
    "RedisManager",
    "SentinelEndpoint",
]
