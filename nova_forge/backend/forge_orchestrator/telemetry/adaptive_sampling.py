"""Advanced adaptive sampling for Nova Forge telemetry."""

from __future__ import annotations

import time
import threading
import logging
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Dict, Mapping, Optional
import psutil

from opentelemetry.sdk.trace.sampling import (
    Sampler,
    Decision,
    SamplingResult,
    TraceIdRatioBased,
)
from opentelemetry.trace import TraceState

from .sampling import classify_route

logger = logging.getLogger(__name__)

__all__ = ["AdaptiveSampler", "PerformanceRegressionDetector"]


class AdaptiveSampler(Sampler):
    """Adaptive sampler that adjusts sampling rates based on system load and error patterns."""

    def __init__(
        self,
        base_ratio: float = 0.1,
        max_ratio: float = 1.0,
        min_ratio: float = 0.01,
        window_size: int = 100,
        cpu_threshold: float = 80.0,
        memory_threshold: float = 85.0,
        error_threshold: float = 0.05,
    ) -> None:
        self._base_ratio = max(0.0, min(1.0, base_ratio))
        self._max_ratio = max(0.0, min(1.0, max_ratio))
        self._min_ratio = max(0.0, min(1.0, min_ratio))
        self._window_size = max(10, window_size)
        self._cpu_threshold = cpu_threshold
        self._memory_threshold = memory_threshold
        self._error_threshold = error_threshold

        self._current_ratio = self._base_ratio
        self._lock = threading.RLock()
        self._error_window: deque = deque(maxlen=self._window_size)
        self._request_counts: Dict[str, int] = defaultdict(int)
        self._last_adjustment = time.time()
        self._adjustment_interval = 30.0  # seconds

        try:
            self._process = psutil.Process()
        except Exception:
            self._process = None
            logger.warning("Failed to initialize process monitoring for adaptive sampling")

    def should_sample(
        self,
        parent_context,
        trace_id: int,
        name: str,
        kind,
        attributes: Mapping[str, object] | None = None,
        links=None,
    ) -> SamplingResult:
        """Determine if this trace should be sampled based on adaptive criteria."""

        # Update sampling ratio if needed
        self._maybe_adjust_ratio(attributes)

        # Check for high-priority traces that should always be sampled
        route = classify_route(name, attributes)
        if self._is_critical_route(route, attributes):
            return SamplingResult(
                decision=Decision.RECORD_AND_SAMPLE,
                attributes=dict(attributes or {}),
                trace_state=TraceState(),
            )

        # Use current adaptive ratio
        ratio_sampler = TraceIdRatioBased(self._current_ratio)
        result = ratio_sampler.should_sample(
            parent_context, trace_id, name, kind, attributes, links
        )

        # Track sampling decisions for adjustment
        with self._lock:
            self._request_counts[route] += 1

        return result

    def _maybe_adjust_ratio(self, attributes: Mapping[str, object] | None) -> None:
        """Adjust sampling ratio based on current system conditions."""
        current_time = time.time()

        with self._lock:
            if current_time - self._last_adjustment < self._adjustment_interval:
                return

            self._last_adjustment = current_time

        # Calculate new ratio based on system metrics
        new_ratio = self._calculate_adaptive_ratio(attributes)

        with self._lock:
            old_ratio = self._current_ratio
            self._current_ratio = max(self._min_ratio, min(self._max_ratio, new_ratio))

        if abs(old_ratio - self._current_ratio) > 0.01:
            logger.info(
                "Adaptive sampling ratio adjusted from %.3f to %.3f",
                old_ratio,
                self._current_ratio,
            )

    def _calculate_adaptive_ratio(self, attributes: Mapping[str, object] | None) -> float:
        """Calculate new sampling ratio based on system conditions."""
        ratio = self._base_ratio

        # Check system load
        if self._process:
            try:
                cpu_percent = self._process.cpu_percent()
                memory_info = self._process.memory_info()
                memory_percent = (memory_info.rss / psutil.virtual_memory().total) * 100

                # Reduce sampling under high load
                if cpu_percent > self._cpu_threshold:
                    ratio *= 0.5
                    logger.debug("Reducing sampling due to high CPU: %.1f%%", cpu_percent)

                if memory_percent > self._memory_threshold:
                    ratio *= 0.5
                    logger.debug("Reducing sampling due to high memory: %.1f%%", memory_percent)

            except Exception as e:
                logger.debug("Failed to get system metrics: %s", e)

        # Check error rates
        with self._lock:
            if len(self._error_window) > 10:
                error_rate = sum(self._error_window) / len(self._error_window)
                if error_rate > self._error_threshold:
                    # Increase sampling during high error periods
                    ratio = min(self._max_ratio, ratio * 2.0)
                    logger.debug("Increasing sampling due to high error rate: %.3f", error_rate)

        # Check if we have critical business operations
        if attributes and self._has_business_criticality(attributes):
            ratio = min(self._max_ratio, ratio * 1.5)

        return ratio

    def _is_critical_route(self, route: str, attributes: Mapping[str, object] | None) -> bool:
        """Determine if this is a critical route that should always be sampled."""
        critical_routes = {
            "/api/tasks",
            "/api/runs",
            "/api/connectors",
            "/api/auth",
            "/health",
        }

        if route in critical_routes:
            return True

        # Check for error status codes
        if attributes:
            status_code = attributes.get("http.status_code")
            if isinstance(status_code, int) and status_code >= 400:
                # Always sample errors
                with self._lock:
                    self._error_window.append(1)
                return True
            elif isinstance(status_code, int):
                with self._lock:
                    self._error_window.append(0)

        return False

    def _has_business_criticality(self, attributes: Mapping[str, object] | None) -> bool:
        """Check if the trace represents a business-critical operation."""
        if not attributes:
            return False

        # Check for connector operations
        if any(key.startswith("forge.connector") for key in attributes.keys()):
            return True

        # Check for task operations
        if any(key.startswith("forge.task") for key in attributes.keys()):
            return True

        # Check for authentication operations
        if "forge.auth" in attributes:
            return True

        return False

    def get_description(self) -> str:
        with self._lock:
            return (
                f"AdaptiveSampler(current_ratio={self._current_ratio:.3f}, "
                f"base={self._base_ratio}, window_size={self._window_size})"
            )

    def get_current_ratio(self) -> float:
        """Get the current sampling ratio."""
        with self._lock:
            return self._current_ratio

    def get_statistics(self) -> Dict[str, any]:
        """Get sampling statistics for monitoring."""
        with self._lock:
            return {
                "current_ratio": self._current_ratio,
                "base_ratio": self._base_ratio,
                "error_window_size": len(self._error_window),
                "recent_error_rate": sum(self._error_window) / len(self._error_window) if self._error_window else 0,
                "total_routes_tracked": len(self._request_counts),
                "last_adjustment": self._last_adjustment,
            }


@dataclass
class PerformanceMetric:
    """A single performance measurement."""
    timestamp: float
    value: float
    metadata: Dict[str, any]


class PerformanceRegressionDetector:
    """Detects performance regressions using statistical analysis."""

    def __init__(
        self,
        window_size: int = 1000,
        regression_threshold: float = 0.2,  # 20% degradation
        minimum_samples: int = 50,
    ) -> None:
        self._window_size = window_size
        self._regression_threshold = regression_threshold
        self._minimum_samples = minimum_samples

        self._metrics: Dict[str, deque] = defaultdict(lambda: deque(maxlen=window_size))
        self._baselines: Dict[str, float] = {}
        self._lock = threading.RLock()

    def record_metric(self, metric_name: str, value: float, metadata: Optional[Dict[str, any]] = None) -> None:
        """Record a performance metric."""
        metric = PerformanceMetric(
            timestamp=time.time(),
            value=value,
            metadata=metadata or {}
        )

        with self._lock:
            self._metrics[metric_name].append(metric)

            # Update baseline if we have enough samples
            if len(self._metrics[metric_name]) >= self._minimum_samples:
                self._update_baseline(metric_name)

    def _update_baseline(self, metric_name: str) -> None:
        """Update the baseline for a metric using recent stable performance."""
        metrics = self._metrics[metric_name]
        if len(metrics) < self._minimum_samples:
            return

        # Use first 75% of window as baseline (more stable historical data)
        baseline_size = min(len(metrics) // 4 * 3, len(metrics) - 10)
        baseline_values = [m.value for m in list(metrics)[:baseline_size]]

        if baseline_values:
            # Use median as baseline (more robust than mean)
            baseline_values.sort()
            median_idx = len(baseline_values) // 2
            self._baselines[metric_name] = baseline_values[median_idx]

    def check_regression(self, metric_name: str) -> Optional[Dict[str, any]]:
        """Check if there's a performance regression for the given metric."""
        with self._lock:
            if metric_name not in self._baselines:
                return None

            metrics = self._metrics[metric_name]
            if len(metrics) < self._minimum_samples:
                return None

            baseline = self._baselines[metric_name]

            # Check recent performance (last 25% of window)
            recent_size = max(10, len(metrics) // 4)
            recent_metrics = list(metrics)[-recent_size:]
            recent_values = [m.value for m in recent_metrics]

            if not recent_values:
                return None

            # Calculate performance degradation
            recent_median = sorted(recent_values)[len(recent_values) // 2]
            degradation = (recent_median - baseline) / baseline if baseline > 0 else 0

            if degradation > self._regression_threshold:
                return {
                    "metric_name": metric_name,
                    "baseline": baseline,
                    "recent_median": recent_median,
                    "degradation_percent": degradation * 100,
                    "threshold_percent": self._regression_threshold * 100,
                    "sample_count": len(recent_values),
                    "detected_at": time.time(),
                }

        return None

    def get_all_regressions(self) -> Dict[str, Dict[str, any]]:
        """Check all metrics for regressions."""
        regressions = {}

        with self._lock:
            for metric_name in self._metrics.keys():
                regression = self.check_regression(metric_name)
                if regression:
                    regressions[metric_name] = regression

        return regressions

    def get_metric_statistics(self, metric_name: str) -> Optional[Dict[str, any]]:
        """Get statistics for a specific metric."""
        with self._lock:
            if metric_name not in self._metrics:
                return None

            metrics = self._metrics[metric_name]
            if not metrics:
                return None

            values = [m.value for m in metrics]
            values.sort()

            return {
                "metric_name": metric_name,
                "sample_count": len(values),
                "min": values[0],
                "max": values[-1],
                "median": values[len(values) // 2],
                "baseline": self._baselines.get(metric_name),
                "latest": metrics[-1].value,
                "latest_timestamp": metrics[-1].timestamp,
            }

    def reset_baseline(self, metric_name: Optional[str] = None) -> None:
        """Reset baseline for specific metric or all metrics."""
        with self._lock:
            if metric_name:
                self._baselines.pop(metric_name, None)
                self._metrics[metric_name].clear()
            else:
                self._baselines.clear()
                for metric_queue in self._metrics.values():
                    metric_queue.clear()