"""Enhanced business and performance metrics for Nova Forge."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional
from collections import defaultdict, deque
import threading

from opentelemetry.metrics import Meter

logger = logging.getLogger(__name__)

__all__ = ["EnhancedTelemetryMetrics", "PerformanceMetrics", "BusinessMetrics"]


@dataclass(frozen=True)
class MetricLabels:
    """Enhanced metric labels for Nova Forge."""

    service_name: str
    environment: str
    version: str
    instance_id: Optional[str] = None

    def as_dict(self) -> Dict[str, str]:
        labels = {
            "service.name": self.service_name,
            "deployment.environment": self.environment,
            "service.version": self.version,
        }
        if self.instance_id:
            labels["service.instance.id"] = self.instance_id
        return labels


class PerformanceMetrics:
    """Performance-specific metrics collection."""

    def __init__(self, meter: Meter, labels: MetricLabels) -> None:
        self._meter = meter
        self._labels = labels.as_dict()

        # Performance metrics
        self._request_duration = meter.create_histogram(
            name="forge_request_duration_seconds",
            unit="s",
            description="Request duration in seconds",
        )

        self._request_rate = meter.create_counter(
            name="forge_requests_total",
            unit="1",
            description="Total number of requests",
        )

        self._error_rate = meter.create_counter(
            name="forge_errors_total",
            unit="1",
            description="Total number of errors",
        )

        self._concurrent_requests = meter.create_up_down_counter(
            name="forge_concurrent_requests",
            unit="1",
            description="Number of concurrent requests",
        )

        self._database_query_duration = meter.create_histogram(
            name="forge_database_query_duration_seconds",
            unit="s",
            description="Database query duration in seconds",
        )

        self._cache_operations = meter.create_counter(
            name="forge_cache_operations_total",
            unit="1",
            description="Cache operations (hit/miss/eviction)",
        )

        self._memory_usage = meter.create_gauge(
            name="forge_memory_usage_bytes",
            unit="By",
            description="Memory usage in bytes",
        )

        self._cpu_usage = meter.create_gauge(
            name="forge_cpu_usage_percent",
            unit="1",
            description="CPU usage percentage",
        )

        # Threading and queue metrics
        self._active_threads = meter.create_gauge(
            name="forge_active_threads",
            unit="1",
            description="Number of active threads",
        )

        self._queue_size = meter.create_gauge(
            name="forge_queue_size",
            unit="1",
            description="Queue size for various operations",
        )

    def record_request_duration(self, duration: float, endpoint: str, method: str, status_code: int) -> None:
        """Record HTTP request duration."""
        labels = dict(self._labels)
        labels.update({
            "endpoint": endpoint,
            "method": method,
            "status_code": str(status_code),
        })

        self._request_duration.record(duration, labels)
        self._request_rate.add(1, labels)

        if status_code >= 400:
            error_labels = dict(self._labels)
            error_labels.update({
                "endpoint": endpoint,
                "error_type": "http_error",
                "status_code": str(status_code),
            })
            self._error_rate.add(1, error_labels)

    def record_database_query(self, duration: float, query_type: str, table: str, status: str = "success") -> None:
        """Record database query metrics."""
        labels = dict(self._labels)
        labels.update({
            "query_type": query_type,
            "table": table,
            "status": status,
        })

        self._database_query_duration.record(duration, labels)

        if status == "error":
            error_labels = dict(self._labels)
            error_labels.update({
                "error_type": "database_error",
                "query_type": query_type,
                "table": table,
            })
            self._error_rate.add(1, error_labels)

    def record_cache_operation(self, operation: str, cache_type: str, status: str = "success") -> None:
        """Record cache operation metrics."""
        labels = dict(self._labels)
        labels.update({
            "operation": operation,  # hit, miss, eviction, set, delete
            "cache_type": cache_type,
            "status": status,
        })

        self._cache_operations.add(1, labels)

    def update_concurrent_requests(self, delta: int, endpoint: str) -> None:
        """Update concurrent request counter."""
        labels = dict(self._labels)
        labels["endpoint"] = endpoint
        self._concurrent_requests.add(delta, labels)

    def update_system_metrics(self, memory_bytes: float, cpu_percent: float, active_threads: int) -> None:
        """Update system-level metrics."""
        self._memory_usage.set(memory_bytes, self._labels)
        self._cpu_usage.set(cpu_percent, self._labels)
        self._active_threads.set(active_threads, self._labels)

    def update_queue_size(self, queue_name: str, size: int) -> None:
        """Update queue size metrics."""
        labels = dict(self._labels)
        labels["queue_name"] = queue_name
        self._queue_size.set(size, labels)


class BusinessMetrics:
    """Business-specific metrics for Nova Forge operations."""

    def __init__(self, meter: Meter, labels: MetricLabels) -> None:
        self._meter = meter
        self._labels = labels.as_dict()

        # Business metrics
        self._workflow_executions = meter.create_counter(
            name="forge_workflow_executions_total",
            unit="1",
            description="Total workflow executions",
        )

        self._workflow_duration = meter.create_histogram(
            name="forge_workflow_duration_seconds",
            unit="s",
            description="Workflow execution duration",
        )

        self._connector_health = meter.create_gauge(
            name="forge_connector_health_score",
            unit="1",
            description="Connector health score (0-1)",
        )

        self._active_connections = meter.create_gauge(
            name="forge_active_connections",
            unit="1",
            description="Number of active connector connections",
        )

        self._agent_operations = meter.create_counter(
            name="forge_agent_operations_total",
            unit="1",
            description="Total agent operations",
        )

        self._task_completion_rate = meter.create_gauge(
            name="forge_task_completion_rate",
            unit="1",
            description="Task completion rate (0-1)",
        )

        self._sla_violations = meter.create_counter(
            name="forge_sla_violations_total",
            unit="1",
            description="SLA violations",
        )

        self._business_value = meter.create_counter(
            name="forge_business_value_total",
            unit="1",
            description="Business value delivered",
        )

    def record_workflow_execution(self, workflow_id: str, duration: float, status: str, steps: int) -> None:
        """Record workflow execution metrics."""
        labels = dict(self._labels)
        labels.update({
            "workflow_id": workflow_id,
            "status": status,
            "steps": str(steps),
        })

        self._workflow_executions.add(1, labels)
        self._workflow_duration.record(duration, labels)

    def update_connector_health(self, connector_id: str, health_score: float) -> None:
        """Update connector health score."""
        labels = dict(self._labels)
        labels["connector_id"] = connector_id
        self._connector_health.set(health_score, labels)

    def update_active_connections(self, connector_type: str, count: int) -> None:
        """Update active connection count."""
        labels = dict(self._labels)
        labels["connector_type"] = connector_type
        self._active_connections.set(count, labels)

    def record_agent_operation(self, agent_id: str, operation: str, status: str, duration: float) -> None:
        """Record agent operation metrics."""
        labels = dict(self._labels)
        labels.update({
            "agent_id": agent_id,
            "operation": operation,
            "status": status,
        })

        self._agent_operations.add(1, labels)

    def record_sla_violation(self, service: str, violation_type: str, severity: str) -> None:
        """Record SLA violation."""
        labels = dict(self._labels)
        labels.update({
            "service": service,
            "violation_type": violation_type,
            "severity": severity,
        })

        self._sla_violations.add(1, labels)

    def record_business_value(self, value_type: str, amount: float, currency: str = "USD") -> None:
        """Record business value metrics."""
        labels = dict(self._labels)
        labels.update({
            "value_type": value_type,
            "currency": currency,
        })

        self._business_value.add(amount, labels)

    def update_task_completion_rate(self, task_type: str, completion_rate: float) -> None:
        """Update task completion rate."""
        labels = dict(self._labels)
        labels["task_type"] = task_type
        self._task_completion_rate.set(completion_rate, labels)


class EnhancedTelemetryMetrics:
    """Enhanced telemetry metrics that combines performance and business metrics."""

    def __init__(self, meter: Meter, labels: MetricLabels) -> None:
        self._meter = meter
        self._labels = labels

        self.performance = PerformanceMetrics(meter, labels)
        self.business = BusinessMetrics(meter, labels)

        # Metric aggregation for dashboards
        self._metric_buffer = defaultdict(lambda: deque(maxlen=1000))
        self._buffer_lock = threading.RLock()

        # Custom metrics
        self._custom_metrics = {}

    def create_custom_counter(self, name: str, description: str, unit: str = "1") -> Any:
        """Create a custom counter metric."""
        if name not in self._custom_metrics:
            self._custom_metrics[name] = self._meter.create_counter(
                name=f"forge_custom_{name}",
                unit=unit,
                description=description,
            )
        return self._custom_metrics[name]

    def create_custom_histogram(self, name: str, description: str, unit: str = "1") -> Any:
        """Create a custom histogram metric."""
        if name not in self._custom_metrics:
            self._custom_metrics[name] = self._meter.create_histogram(
                name=f"forge_custom_{name}",
                unit=unit,
                description=description,
            )
        return self._custom_metrics[name]

    def create_custom_gauge(self, name: str, description: str, unit: str = "1") -> Any:
        """Create a custom gauge metric."""
        if name not in self._custom_metrics:
            self._custom_metrics[name] = self._meter.create_gauge(
                name=f"forge_custom_{name}",
                unit=unit,
                description=description,
            )
        return self._custom_metrics[name]

    def record_metric_sample(self, metric_name: str, value: float, labels: Optional[Dict[str, str]] = None) -> None:
        """Record a metric sample for aggregation."""
        with self._buffer_lock:
            sample = {
                "timestamp": time.time(),
                "value": value,
                "labels": labels or {},
            }
            self._metric_buffer[metric_name].append(sample)

    def get_metric_statistics(self, metric_name: str, window_seconds: int = 300) -> Optional[Dict[str, Any]]:
        """Get statistics for a metric over the specified time window."""
        with self._buffer_lock:
            samples = self._metric_buffer.get(metric_name, deque())
            if not samples:
                return None

            # Filter by time window
            cutoff_time = time.time() - window_seconds
            recent_samples = [s for s in samples if s["timestamp"] >= cutoff_time]

            if not recent_samples:
                return None

            values = [s["value"] for s in recent_samples]
            values.sort()

            return {
                "metric_name": metric_name,
                "sample_count": len(values),
                "min": values[0],
                "max": values[-1],
                "median": values[len(values) // 2],
                "p95": values[int(len(values) * 0.95)] if len(values) > 20 else values[-1],
                "p99": values[int(len(values) * 0.99)] if len(values) > 100 else values[-1],
                "window_seconds": window_seconds,
                "latest_timestamp": recent_samples[-1]["timestamp"],
            }

    def get_all_metric_names(self) -> list[str]:
        """Get all metric names that have been recorded."""
        with self._buffer_lock:
            return list(self._metric_buffer.keys())

    def export_metrics_snapshot(self) -> Dict[str, Dict[str, Any]]:
        """Export a snapshot of all metrics for external monitoring."""
        snapshot = {}

        with self._buffer_lock:
            for metric_name in self._metric_buffer.keys():
                stats = self.get_metric_statistics(metric_name)
                if stats:
                    snapshot[metric_name] = stats

        return snapshot

    def reset_metrics(self, metric_name: Optional[str] = None) -> None:
        """Reset metric buffers."""
        with self._buffer_lock:
            if metric_name:
                self._metric_buffer[metric_name].clear()
            else:
                self._metric_buffer.clear()