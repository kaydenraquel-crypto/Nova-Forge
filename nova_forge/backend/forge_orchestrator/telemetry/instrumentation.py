"""Telemetry instrumentation bootstrap for Nova Forge."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional, Sequence

from fastapi import FastAPI
from opentelemetry import metrics as otel_metrics
from opentelemetry import trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.trace import TracerProvider
from sqlalchemy.engine import Engine

from .exporters import ExporterConfig, MetricExporterConfig, build_metric_readers, build_span_processors
from .metrics import MetricAttributes, TelemetryMetrics
from .performance_impact import estimate_provider_overhead
from .sampling import SamplingConfig, build_sampler
from .tracing import (
    TracingConfig,
    create_tracer_provider,
    instrument_fastapi,
    instrument_http_clients,
    instrument_redis,
    instrument_sqlalchemy,
)

logger = logging.getLogger(__name__)

__all__ = ["TelemetrySettings", "TelemetryRuntime", "configure_telemetry"]


@dataclass(frozen=True)
class TelemetrySettings:
    """Aggregate telemetry configuration."""

    service_name: str
    service_version: str
    environment: str
    sampling: SamplingConfig = field(default_factory=SamplingConfig)
    exporters: ExporterConfig = field(default_factory=ExporterConfig)
    metrics: MetricExporterConfig = field(default_factory=MetricExporterConfig)
    excluded_urls: Sequence[str] = field(default_factory=tuple)
    capture_headers: Sequence[str] = field(
        default_factory=lambda: ("x-request-id", "x-correlation-id", "x-trace-id")
    )
    instrument_sqlalchemy: bool = True
    instrument_redis: bool = True
    instrument_http_clients: bool = True


@dataclass
class TelemetryRuntime:
    """Holds references to active telemetry primitives."""

    tracer_provider: TracerProvider
    meter_provider: Optional[MeterProvider]
    metrics: Optional[TelemetryMetrics]

    def shutdown(self) -> None:
        if self.meter_provider is not None:
            self.meter_provider.shutdown()
        self.tracer_provider.shutdown()


def configure_telemetry(
    *,
    settings: TelemetrySettings,
    app: FastAPI | None = None,
    engine: Engine | None = None,
) -> TelemetryRuntime:
    """Configure tracing and metrics for the orchestrator."""

    tracing_config = TracingConfig(
        service_name=settings.service_name,
        service_version=settings.service_version,
        environment=settings.environment,
        excluded_urls=settings.excluded_urls,
        capture_headers=settings.capture_headers,
    )

    resource = tracing_config.resource()
    sampler = build_sampler(settings.sampling)
    processors = build_span_processors(settings.exporters)
    tracer_provider = create_tracer_provider(resource, sampler, processors)
    trace.set_tracer_provider(tracer_provider)

    if app is not None:
        instrument_fastapi(app, tracer_provider, tracing_config)
    if engine is not None and settings.instrument_sqlalchemy:
        instrument_sqlalchemy(engine, tracer_provider)
    if settings.instrument_http_clients:
        instrument_http_clients()
    if settings.instrument_redis:
        instrument_redis()

    meter_provider: MeterProvider | None = None
    telemetry_metrics: TelemetryMetrics | None = None

    metric_readers = build_metric_readers(settings.metrics)
    if metric_readers:
        meter_provider = MeterProvider(resource=resource, metric_readers=metric_readers)
        otel_metrics.set_meter_provider(meter_provider)
        meter = meter_provider.get_meter(settings.service_name)
        telemetry_metrics = TelemetryMetrics(
            meter,
            MetricAttributes(
                service_name=settings.service_name,
                environment=settings.environment,
            ),
        )

    runtime = TelemetryRuntime(
        tracer_provider=tracer_provider,
        meter_provider=meter_provider,
        metrics=telemetry_metrics,
    )

    try:
        impact = estimate_provider_overhead(tracer_provider)
    except Exception as exc:  # pragma: no cover - defensive
        logger.debug("Failed to estimate instrumentation overhead: %s", exc)
    else:
        if impact is not None:
            if telemetry_metrics is not None:
                telemetry_metrics.record_instrumentation_overhead(impact.overhead_ratio)
            if impact.overhead_ratio > settings.metrics.overhead_warning_ratio:
                logger.warning(
                    "Tracing overhead %.2f%% exceeds configured threshold %.2f%%",
                    impact.overhead_percent,
                    settings.metrics.overhead_warning_ratio * 100.0,
                )
            else:
                logger.info(
                    "Tracing overhead estimate: %.2f%% over baseline",
                    impact.overhead_percent,
                )

    return runtime

