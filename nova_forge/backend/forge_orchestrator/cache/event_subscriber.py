"""Redis event subscriber helpers.""" 

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from typing import Iterator, Mapping, Optional, Sequence

from redis import Redis
from redis.exceptions import ConnectionError as RedisConnectionErrorRaw, TimeoutError

from .redis_client import RedisConnectionError, RedisManager


@dataclass
class SubscriptionMessage:
    """Structured representation of incoming Pub/Sub events."""

    channel: str
    data: Mapping[str, object]
    raw: Mapping[str, object]


class RedisEventSubscriber:
    """Utility wrapper that listens to Redis Pub/Sub channels with auto-reconnect."""

    def __init__(
        self,
        manager: RedisManager,
        *,
        prefix: str = "forge",
        logger: Optional[logging.Logger] = None,
        reconnect_backoff_seconds: float = 0.5,
    ) -> None:
        self._manager = manager
        self._prefix = prefix
        self._logger = logger or logging.getLogger("nova_forge.redis.subscriber")
        self._reconnect_backoff_seconds = max(0.0, reconnect_backoff_seconds)

    def listen(self, channels: Sequence[str], *, patterns: bool = False) -> Iterator[SubscriptionMessage]:
        formatted_channels = [self._format_channel(channel) for channel in channels]
        backoff = self._reconnect_backoff_seconds
        while True:
            client = self._manager.try_get_client()
            if client is None:
                self._logger.warning("Redis subscriber unable to obtain client; retrying")
                time.sleep(backoff)
                continue
            pubsub = client.pubsub(ignore_subscribe_messages=True)
            try:
                subscribe_fn = pubsub.psubscribe if patterns else pubsub.subscribe
                subscribe_fn(*formatted_channels)
                for message in pubsub.listen():
                    if message.get("type") not in {"message", "pmessage"}:
                        continue
                    try:
                        data = self._parse_payload(message.get("data"))
                    except Exception:
                        self._logger.debug("Failed to decode Redis message", exc_info=True)
                        continue
                    channel_name = message.get("channel") or message.get("pattern")
                    yield SubscriptionMessage(
                        channel=str(channel_name),
                        data=data,
                        raw=message,
                    )
            except (RedisConnectionErrorRaw, TimeoutError, RedisConnectionError) as exc:
                self._logger.warning("Redis subscription lost: %s", exc)
                self._manager.reset()
                time.sleep(backoff)
            finally:
                try:
                    pubsub.close()
                except Exception:
                    self._logger.debug("Error closing Redis pubsub", exc_info=True)

    def _format_channel(self, channel: str) -> str:
        return f"{self._prefix}:{channel}" if self._prefix else channel

    @staticmethod
    def _parse_payload(payload: object) -> Mapping[str, object]:
        if isinstance(payload, (bytes, bytearray)):
            payload = payload.decode("utf-8")
        if isinstance(payload, str):
            return json.loads(payload)
        if isinstance(payload, Mapping):
            return payload
        raise ValueError("Unsupported Redis payload type")


__all__ = ["RedisEventSubscriber", "SubscriptionMessage"]
