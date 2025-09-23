"""OpenTelemetry metric primitives for Nova Forge."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Mapping

from opentelemetry.metrics import Meter

logger = logging.getLogger(__name__)

__all__ = ["TelemetryMetrics", "MetricAttributes"]


@dataclass(frozen=True)
class MetricAttributes:
    """Common metric attributes for Nova Forge."""

    service_name: str
    environment: str

    def as_dict(self) -> dict[str, str]:
        return {
            "service.name": self.service_name,
            "deployment.environment": self.environment,
        }


class TelemetryMetrics:
    """Records Nova Forge business metrics via OpenTelemetry."""

    def __init__(self, meter: Meter, attributes: MetricAttributes) -> None:
        self._meter = meter
        self._attributes = attributes.as_dict()

        self._task_events = meter.create_counter(
            name="forge_task_events_total",
            unit="1",
            description="Total task mutations processed by the orchestrator.",
        )
        self._run_events = meter.create_counter(
            name="forge_runs_total",
            unit="1",
            description="Total runs completed grouped by status.",
        )
        self._connector_events = meter.create_counter(
            name="forge_connector_events_total",
            unit="1",
            description="Connector executions grouped by connector and status.",
        )
        self._connector_recommendations = meter.create_counter(
            name="forge_connector_recommendations_total",
            unit="1",
            description="Connector recommendation events emitted by the orchestrator.",
        )
        self._instrumentation_overhead = meter.create_histogram(
            name="forge_instrumentation_overhead_ratio",
            unit="ratio",
            description="Estimated tracing overhead ratio compared to baseline instrumentation.",
        )

    def record_event(self, event: str, payload: Mapping[str, Any]) -> None:
        """Record structured events emitted by the orchestrator."""

        attrs = dict(self._attributes)

        if event in {"task.created", "task.updated"}:
            attrs.update(
                {
                    "event.type": event,
                    "task.status": str(payload.get("status", "unknown")),
                }
            )
            self._task_events.add(1, attrs)
            return

        if event == "run.completed":
            attrs.update(
                {
                    "run.status": str(payload.get("status", "unknown")),
                }
            )
            self._run_events.add(1, attrs)
            return

        if event == "connector.completed":
            attrs.update(
                {
                    "connector.name": str(payload.get("connector", "unknown")),
                    "connector.stage": str(payload.get("stage", "unknown")),
                    "connector.status": str(payload.get("status", "unknown")),
                }
            )
            self._connector_events.add(1, attrs)
            return

        if event == "connector.recommended":
            attrs.update(
                {
                    "connector.recommendations": str(payload.get("connectors", "")),
                }
            )
            self._connector_recommendations.add(1, attrs)
            return

        logger.debug("Unhandled telemetry event for metrics: %s", event)

    def record_instrumentation_overhead(self, ratio: float) -> None:
        """Record instrumentation overhead ratio in the metrics pipeline."""

        if ratio < 0:
            ratio = 0.0
        self._instrumentation_overhead.record(ratio, self._attributes)

