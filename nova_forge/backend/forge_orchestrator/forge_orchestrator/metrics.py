"""Prometheus-compatible metrics helpers (optional)."""

from __future__ import annotations

from typing import Optional

try:  # pragma: no cover - optional dependency
    from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, generate_latest
except ImportError:  # pragma: no cover
    CollectorRegistry = None  # type: ignore
    Counter = None  # type: ignore
    CONTENT_TYPE_LATEST = "text/plain; version=0.0.4"
    generate_latest = None  # type: ignore


if CollectorRegistry is not None:  # pragma: no cover - optional path
    registry = CollectorRegistry()
    RUN_COUNTER = Counter(
        "forge_runs_total",
        "Total number of forge runs",
        ["status"],
        registry=registry,
    )
    CONNECTOR_COUNTER = Counter(
        "forge_connector_runs_total",
        "Total number of connector executions",
        ["connector", "status"],
        registry=registry,
    )
else:
    registry = None
    RUN_COUNTER = None
    CONNECTOR_COUNTER = None


def record_run(status: str) -> None:
    if RUN_COUNTER is not None:
        RUN_COUNTER.labels(status=status).inc()


def record_connector(connector: str, status: str) -> None:
    if CONNECTOR_COUNTER is not None:
        CONNECTOR_COUNTER.labels(connector=connector, status=status).inc()


def metrics_payload() -> tuple[str, bytes]:
    if registry is None or generate_latest is None:
        return CONTENT_TYPE_LATEST, b""
    return CONTENT_TYPE_LATEST, generate_latest(registry)


__all__ = ["record_run", "record_connector", "metrics_payload", "registry"]