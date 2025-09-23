"""Tracing helpers for Nova Forge."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Iterable, Optional, Sequence

from fastapi import FastAPI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SpanProcessor
from opentelemetry.trace import Span
from sqlalchemy.engine import Engine

from .sampling import classify_route

logger = logging.getLogger(__name__)

__all__ = [
    "TracingConfig",
    "create_tracer_provider",
    "instrument_fastapi",
    "instrument_sqlalchemy",
    "instrument_redis",
    "instrument_http_clients",
]


@dataclass(frozen=True)
class TracingConfig:
    """Configuration for Nova Forge tracing."""

    service_name: str
    service_version: str
    environment: str
    excluded_urls: Sequence[str] = field(default_factory=tuple)
    capture_headers: Sequence[str] = field(
        default_factory=lambda: ("x-request-id", "x-correlation-id", "x-trace-id")
    )

    def resource(self) -> Resource:
        return Resource.create(
            {
                "service.name": self.service_name,
                "service.version": self.service_version,
                "deployment.environment": self.environment,
            }
        )


def create_tracer_provider(resource: Resource, sampler, processors: Iterable[SpanProcessor]) -> TracerProvider:
    provider = TracerProvider(resource=resource, sampler=sampler)
    for processor in processors:
        provider.add_span_processor(processor)
    return provider


_instrumented_apps: set[int] = set()
_instrumented_engines: set[int] = set()
_http_clients_instrumented = False
_redis_instrumented = False


def _extract_headers(scope) -> dict[str, str]:
    headers = {}
    for key, value in scope.get("headers", []) or []:
        try:
            key_str = key.decode("latin-1").lower()
            value_str = value.decode("latin-1")
        except Exception:  # pragma: no cover - defensive
            continue
        headers[key_str] = value_str
    return headers


def instrument_fastapi(app: FastAPI, tracer_provider: TracerProvider, config: TracingConfig) -> None:
    if id(app) in _instrumented_apps:
        return

    excluded = ",".join(config.excluded_urls) if config.excluded_urls else None

    def server_request_hook(span: Span, scope) -> None:  # type: ignore[override]
        if span is None:
            return
        span.set_attribute("forge.environment", config.environment)
        route = classify_route(scope.get("path", ""), {"http.route": scope.get("path", "")})
        if route:
            span.set_attribute("forge.route", route)
        headers = _extract_headers(scope)
        for header in config.capture_headers:
            value = headers.get(header.lower())
            if value:
                span.set_attribute(f"http.request.header.{header.lower()}", value)
        client = scope.get("client")
        if client:
            span.set_attribute("forge.client.address", client[0])
            span.set_attribute("forge.client.port", client[1])

    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=tracer_provider,
        server_request_hook=server_request_hook,
        excluded_urls=excluded,
    )

    _instrumented_apps.add(id(app))


def instrument_sqlalchemy(engine: Engine, tracer_provider: TracerProvider) -> None:
    if id(engine) in _instrumented_engines:
        return
    try:
        SQLAlchemyInstrumentor().instrument(engine=engine)
        _instrumented_engines.add(id(engine))
    except Exception as exc:  # pragma: no cover - instrumentation failure
        logger.warning("SQLAlchemy instrumentation unavailable: %s", exc)


def instrument_http_clients() -> None:
    global _http_clients_instrumented
    if _http_clients_instrumented:
        return
    try:
        RequestsInstrumentor().instrument()
        HTTPXClientInstrumentor().instrument()
        _http_clients_instrumented = True
    except Exception as exc:  # pragma: no cover
        logger.warning("HTTP client instrumentation unavailable: %s", exc)


def instrument_redis() -> None:
    global _redis_instrumented
    if _redis_instrumented:
        return
    try:
        RedisInstrumentor().instrument()
        _redis_instrumented = True
    except Exception as exc:  # pragma: no cover
        logger.warning("Redis instrumentation unavailable: %s", exc)

