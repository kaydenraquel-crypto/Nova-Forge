"""Lightweight telemetry helpers for Nova Forge."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock
from typing import Any, Dict, Set, Tuple

logger = logging.getLogger("nova_forge.telemetry")


@dataclass
class TelemetryEvent:
    """Represents a structured telemetry event."""

    event: str
    payload: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def as_dict(self) -> Dict[str, Any]:
        data = {
            "event": self.event,
            "timestamp": self.timestamp,
        }
        data.update(self.payload)
        return data

    def as_json(self) -> str:
        return json.dumps(self.as_dict(), default=str)


class TelemetryEmitter:
    """Emits telemetry events to the configured logger and live subscribers."""

    def __init__(self, *, queue_size: int = 256, metrics_handler: Any | None = None) -> None:
        self._queue_size = queue_size
        self._subscribers: Set[Tuple[asyncio.AbstractEventLoop, asyncio.Queue[str]]] = set()
        self._lock = Lock()
        self._metrics_handler = metrics_handler

    def set_metrics_handler(self, handler: Any | None) -> None:
        """Attach a metrics handler that can consume emitted events."""

        self._metrics_handler = handler

    def emit(self, event: str, **payload: Any) -> None:
        record = TelemetryEvent(event=event, payload=payload)
        message = record.as_json()
        logger.info(message)

        metrics_handler = self._metrics_handler
        if metrics_handler is not None:
            try:
                metrics_handler.record_event(event, payload)
            except Exception:  # pragma: no cover - defensive logging
                logger.exception("Failed to record telemetry metrics for event %s", event)

        with self._lock:
            subscribers = list(self._subscribers)
        for loop, queue in subscribers:
            if loop.is_closed():
                self.unsubscribe(queue)
                continue
            loop.call_soon_threadsafe(self._enqueue_message, queue, message)

    def subscribe(self) -> asyncio.Queue[str]:
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=self._queue_size)
        with self._lock:
            self._subscribers.add((loop, queue))
        return queue

    def unsubscribe(self, queue: asyncio.Queue[str]) -> None:
        with self._lock:
            self._subscribers = {sub for sub in self._subscribers if sub[1] is not queue}

    @staticmethod
    def _enqueue_message(queue: asyncio.Queue[str], message: str) -> None:
        if queue.maxsize and queue.qsize() >= queue.maxsize:
            try:
                queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        queue.put_nowait(message)


__all__ = ["TelemetryEmitter", "TelemetryEvent"]
