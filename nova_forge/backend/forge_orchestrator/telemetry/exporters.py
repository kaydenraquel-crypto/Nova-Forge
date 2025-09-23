"""Exporter utilities for Nova Forge OpenTelemetry setup."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Iterable, List, Sequence

from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics.export import (
    ConsoleMetricExporter,
    MetricReader,
    PeriodicExportingMetricReader,
)
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanProcessor,
)

logger = logging.getLogger(__name__)

__all__ = [
    "ExporterConfig",
    "MetricExporterConfig",
    "build_span_processors",
    "build_metric_readers",
]


@dataclass(frozen=True)
class ExporterConfig:
    """Span exporter configuration."""

    enable_console: bool = False
    jaeger_host: str | None = None
    jaeger_port: int = 6831
    otlp_endpoint: str | None = None
    otlp_insecure: bool = True
    otlp_headers: Sequence[str] = field(default_factory=tuple)


@dataclass(frozen=True)
class MetricExporterConfig:
    """Metric exporter configuration."""

    enabled: bool = True
    otlp_endpoint: str | None = None
    otlp_insecure: bool = True
    otlp_headers: Sequence[str] = field(default_factory=tuple)
    enable_console: bool = False
    export_interval_millis: int = 60000
    export_timeout_millis: int = 10000
    overhead_warning_ratio: float = 0.05


def _parse_headers(headers: Sequence[str]) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for item in headers:
        if not item:
            continue
        if ":" not in item:
            continue
        key, value = item.split(":", 1)
        parsed[key.strip()] = value.strip()
    return parsed


def build_span_processors(config: ExporterConfig) -> List[SpanProcessor]:
    """Construct span processors for the configured exporters."""

    processors: List[SpanProcessor] = []

    if config.enable_console:
        processors.append(SimpleSpanProcessor(ConsoleSpanExporter()))

    if config.jaeger_host:
        try:
            exporter = JaegerExporter(agent_host_name=config.jaeger_host, agent_port=config.jaeger_port)
            processors.append(BatchSpanProcessor(exporter))
        except Exception as exc:  # pragma: no cover - exporter misconfiguration
            logger.warning("Failed to initialise Jaeger exporter: %s", exc)

    if config.otlp_endpoint:
        try:
            headers = _parse_headers(config.otlp_headers)
            exporter = OTLPSpanExporter(endpoint=config.otlp_endpoint, insecure=config.otlp_insecure, headers=headers or None)
            processors.append(BatchSpanProcessor(exporter))
        except Exception as exc:  # pragma: no cover - exporter misconfiguration
            logger.warning("Failed to initialise OTLP span exporter: %s", exc)

    return processors


def build_metric_readers(config: MetricExporterConfig) -> List[MetricReader]:
    """Construct metric readers for the configured exporters."""

    if not config.enabled:
        return []

    readers: List[MetricReader] = []

    if config.otlp_endpoint:
        try:
            headers = _parse_headers(config.otlp_headers)
            exporter = OTLPMetricExporter(
                endpoint=config.otlp_endpoint,
                insecure=config.otlp_insecure,
                headers=headers or None,
            )
            readers.append(
                PeriodicExportingMetricReader(
                    exporter=exporter,
                    export_interval_millis=config.export_interval_millis,
                    export_timeout_millis=config.export_timeout_millis,
                )
            )
        except Exception as exc:  # pragma: no cover
            logger.warning("Failed to initialise OTLP metric exporter: %s", exc)

    if config.enable_console:
        readers.append(
            PeriodicExportingMetricReader(
                exporter=ConsoleMetricExporter(),
                export_interval_millis=config.export_interval_millis,
                export_timeout_millis=config.export_timeout_millis,
            )
        )

    return readers
