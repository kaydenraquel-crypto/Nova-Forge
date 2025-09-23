"""
Latency Metrics Collection for Nova Forge

Tracks response time and latency metrics for agent connectors with
detailed percentile analysis and performance trend tracking.
"""

import asyncio
import logging
import time
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from collections import defaultdict, deque
import threading
import bisect

logger = logging.getLogger(__name__)


@dataclass
class LatencyData:
    """Latency metrics data for a connector."""
    connector_id: str

    # Basic latency metrics
    average_latency: float = 0.0
    median_latency: float = 0.0
    min_latency: float = float('inf')
    max_latency: float = 0.0

    # Percentile metrics
    p50_latency: float = 0.0  # 50th percentile (median)
    p90_latency: float = 0.0  # 90th percentile
    p95_latency: float = 0.0  # 95th percentile
    p99_latency: float = 0.0  # 99th percentile

    # Request tracking
    total_requests: int = 0
    recent_requests: int = 0  # Requests in current window

    # Time window metrics
    window_start: Optional[datetime] = None
    window_duration_minutes: int = 5

    # Quality metrics
    slow_requests: int = 0  # Requests above threshold
    timeout_requests: int = 0

    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert latency data to dictionary."""
        return {
            "connector_id": self.connector_id,
            "average_latency": self.average_latency,
            "median_latency": self.median_latency,
            "min_latency": self.min_latency if self.min_latency != float('inf') else 0.0,
            "max_latency": self.max_latency,
            "p50_latency": self.p50_latency,
            "p90_latency": self.p90_latency,
            "p95_latency": self.p95_latency,
            "p99_latency": self.p99_latency,
            "total_requests": self.total_requests,
            "recent_requests": self.recent_requests,
            "window_start": self.window_start.isoformat() if self.window_start else None,
            "window_duration_minutes": self.window_duration_minutes,
            "slow_requests": self.slow_requests,
            "timeout_requests": self.timeout_requests,
            "slow_request_rate": self.slow_requests / max(self.total_requests, 1),
            "timeout_rate": self.timeout_requests / max(self.total_requests, 1),
            "metadata": self.metadata
        }


@dataclass
class LatencyMeasurement:
    """Individual latency measurement."""
    connector_id: str
    latency_ms: float
    timestamp: datetime
    request_type: Optional[str] = None
    success: bool = True
    timeout: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


class LatencyMetrics:
    """
    Collects and analyzes latency metrics for agent connectors.

    Features:
    - Real-time latency tracking
    - Percentile analysis (50th, 90th, 95th, 99th)
    - Sliding window calculations
    - Performance trend analysis
    - Outlier detection
    """

    def __init__(
        self,
        window_size: int = 1000,
        retention_period: timedelta = timedelta(hours=24),
        slow_threshold_ms: float = 5000.0
    ):
        self.window_size = window_size
        self.retention_period = retention_period
        self.slow_threshold_ms = slow_threshold_ms

        self._metrics: Dict[str, LatencyData] = {}
        self._measurements: Dict[str, deque] = defaultdict(lambda: deque(maxlen=window_size))
        self._all_measurements: deque = deque(maxlen=window_size * 10)  # Global measurements
        self._hourly_aggregates: Dict[str, Dict[str, Dict[str, float]]] = defaultdict(lambda: defaultdict(dict))

        # Active request tracking
        self._active_requests: Dict[str, Dict[str, datetime]] = defaultdict(dict)

        self._lock = threading.RLock()

        logger.info("Latency metrics collector initialized")

    def register_connector(self, connector_id: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        """Register a connector for latency tracking."""
        with self._lock:
            if connector_id not in self._metrics:
                self._metrics[connector_id] = LatencyData(
                    connector_id=connector_id,
                    window_start=datetime.now(),
                    metadata=metadata or {}
                )

                logger.info(f"Registered connector for latency metrics: {connector_id}")

    def unregister_connector(self, connector_id: str) -> None:
        """Unregister a connector from latency tracking."""
        with self._lock:
            self._metrics.pop(connector_id, None)
            self._measurements.pop(connector_id, None)
            self._active_requests.pop(connector_id, None)

            # Clean up hourly aggregates
            self._hourly_aggregates.pop(connector_id, None)

            logger.info(f"Unregistered connector from latency metrics: {connector_id}")

    def start_request(
        self,
        connector_id: str,
        request_id: str,
        request_type: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Start tracking latency for a request."""
        with self._lock:
            if connector_id not in self._metrics:
                self.register_connector(connector_id)

            self._active_requests[connector_id][request_id] = datetime.now()

    def end_request(
        self,
        connector_id: str,
        request_id: str,
        success: bool = True,
        timeout: bool = False,
        request_type: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[float]:
        """End tracking for a request and record latency."""
        with self._lock:
            start_time = self._active_requests[connector_id].pop(request_id, None)
            if not start_time:
                # Request wasn't tracked or already ended
                return None

            end_time = datetime.now()
            latency_ms = (end_time - start_time).total_seconds() * 1000

            # Record the measurement
            self.record_latency(
                connector_id=connector_id,
                latency_ms=latency_ms,
                request_type=request_type,
                success=success,
                timeout=timeout,
                metadata=metadata
            )

            return latency_ms

    def record_latency(
        self,
        connector_id: str,
        latency_ms: float,
        request_type: Optional[str] = None,
        success: bool = True,
        timeout: bool = False,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Record a latency measurement."""
        with self._lock:
            if connector_id not in self._metrics:
                self.register_connector(connector_id)

            timestamp = datetime.now()
            measurement = LatencyMeasurement(
                connector_id=connector_id,
                latency_ms=latency_ms,
                timestamp=timestamp,
                request_type=request_type,
                success=success,
                timeout=timeout,
                metadata=metadata or {}
            )

            # Store measurement
            self._measurements[connector_id].append(measurement)
            self._all_measurements.append(measurement)

            # Update metrics
            self._update_connector_metrics(connector_id)

            # Update hourly aggregates
            self._update_hourly_aggregates(measurement)

    def _update_connector_metrics(self, connector_id: str) -> None:
        """Update calculated metrics for a connector."""
        measurements = list(self._measurements[connector_id])
        if not measurements:
            return

        metrics = self._metrics[connector_id]

        # Extract latency values
        latencies = [m.latency_ms for m in measurements]
        recent_latencies = [
            m.latency_ms for m in measurements
            if m.timestamp >= datetime.now() - timedelta(minutes=metrics.window_duration_minutes)
        ]

        # Basic statistics
        if latencies:
            metrics.average_latency = statistics.mean(latencies)
            metrics.median_latency = statistics.median(latencies)
            metrics.min_latency = min(latencies)
            metrics.max_latency = max(latencies)
            metrics.total_requests = len(latencies)

            # Calculate percentiles
            sorted_latencies = sorted(latencies)
            metrics.p50_latency = self._calculate_percentile(sorted_latencies, 50)
            metrics.p90_latency = self._calculate_percentile(sorted_latencies, 90)
            metrics.p95_latency = self._calculate_percentile(sorted_latencies, 95)
            metrics.p99_latency = self._calculate_percentile(sorted_latencies, 99)

        # Recent window metrics
        metrics.recent_requests = len(recent_latencies)

        # Quality metrics
        metrics.slow_requests = sum(1 for l in latencies if l > self.slow_threshold_ms)
        metrics.timeout_requests = sum(1 for m in measurements if m.timeout)

    def _calculate_percentile(self, sorted_values: List[float], percentile: float) -> float:
        """Calculate percentile from sorted values."""
        if not sorted_values:
            return 0.0

        k = (len(sorted_values) - 1) * (percentile / 100.0)
        f = int(k)
        c = k - f

        if f == len(sorted_values) - 1:
            return sorted_values[f]
        else:
            return sorted_values[f] * (1 - c) + sorted_values[f + 1] * c

    def _update_hourly_aggregates(self, measurement: LatencyMeasurement) -> None:
        """Update hourly aggregate statistics."""
        hour_key = measurement.timestamp.strftime("%Y-%m-%d-%H")

        if hour_key not in self._hourly_aggregates[measurement.connector_id]:
            self._hourly_aggregates[measurement.connector_id][hour_key] = {
                "count": 0,
                "sum": 0.0,
                "min": float('inf'),
                "max": 0.0,
                "latencies": []
            }

        hour_data = self._hourly_aggregates[measurement.connector_id][hour_key]
        hour_data["count"] += 1
        hour_data["sum"] += measurement.latency_ms
        hour_data["min"] = min(hour_data["min"], measurement.latency_ms)
        hour_data["max"] = max(hour_data["max"], measurement.latency_ms)
        hour_data["latencies"].append(measurement.latency_ms)

        # Keep only recent latencies to manage memory
        if len(hour_data["latencies"]) > 1000:
            hour_data["latencies"] = hour_data["latencies"][-1000:]

    def get_connector_latency(self, connector_id: str) -> Optional[LatencyData]:
        """Get current latency metrics for a connector."""
        with self._lock:
            return self._metrics.get(connector_id)

    def get_all_latency_metrics(self) -> Dict[str, LatencyData]:
        """Get latency metrics for all connectors."""
        with self._lock:
            return dict(self._metrics)

    def get_latency_distribution(
        self,
        connector_id: str,
        buckets: Optional[List[float]] = None
    ) -> Dict[str, int]:
        """Get latency distribution histogram."""
        with self._lock:
            if connector_id not in self._measurements:
                return {}

            if buckets is None:
                buckets = [100, 500, 1000, 2000, 5000, 10000]  # Default buckets in ms

            measurements = list(self._measurements[connector_id])
            latencies = [m.latency_ms for m in measurements]

            distribution = {}
            for i, bucket in enumerate(buckets):
                if i == 0:
                    bucket_key = f"<{bucket}ms"
                    count = sum(1 for l in latencies if l < bucket)
                else:
                    prev_bucket = buckets[i-1]
                    bucket_key = f"{prev_bucket}-{bucket}ms"
                    count = sum(1 for l in latencies if prev_bucket <= l < bucket)

                distribution[bucket_key] = count

            # Add bucket for values above highest bucket
            if buckets:
                highest_bucket = buckets[-1]
                over_count = sum(1 for l in latencies if l >= highest_bucket)
                distribution[f">={highest_bucket}ms"] = over_count

            return distribution

    def get_latency_trends(
        self,
        connector_id: str,
        hours: int = 24
    ) -> List[Dict[str, Any]]:
        """Get latency trends over time."""
        with self._lock:
            trends = []
            now = datetime.now()

            for i in range(hours):
                hour_start = now - timedelta(hours=i)
                hour_key = hour_start.strftime("%Y-%m-%d-%H")

                if connector_id in self._hourly_aggregates and hour_key in self._hourly_aggregates[connector_id]:
                    hour_data = self._hourly_aggregates[connector_id][hour_key]
                    latencies = hour_data["latencies"]

                    if latencies:
                        sorted_latencies = sorted(latencies)
                        trends.append({
                            "hour": hour_start.isoformat(),
                            "count": hour_data["count"],
                            "average": hour_data["sum"] / hour_data["count"],
                            "min": hour_data["min"],
                            "max": hour_data["max"],
                            "p50": self._calculate_percentile(sorted_latencies, 50),
                            "p90": self._calculate_percentile(sorted_latencies, 90),
                            "p95": self._calculate_percentile(sorted_latencies, 95),
                            "p99": self._calculate_percentile(sorted_latencies, 99)
                        })
                else:
                    trends.append({
                        "hour": hour_start.isoformat(),
                        "count": 0,
                        "average": 0.0,
                        "min": 0.0,
                        "max": 0.0,
                        "p50": 0.0,
                        "p90": 0.0,
                        "p95": 0.0,
                        "p99": 0.0
                    })

            return list(reversed(trends))  # Return oldest to newest

    def get_performance_summary(self, connector_id: str) -> Dict[str, Any]:
        """Get comprehensive performance summary for a connector."""
        with self._lock:
            metrics = self.get_connector_latency(connector_id)
            if not metrics:
                return {}

            measurements = list(self._measurements[connector_id])
            recent_measurements = [
                m for m in measurements
                if m.timestamp >= datetime.now() - timedelta(minutes=5)
            ]

            # Performance classification
            avg_latency = metrics.average_latency
            if avg_latency < 500:
                performance_grade = "excellent"
            elif avg_latency < 1000:
                performance_grade = "good"
            elif avg_latency < 2000:
                performance_grade = "fair"
            else:
                performance_grade = "poor"

            # Stability metrics
            recent_latencies = [m.latency_ms for m in recent_measurements]
            stability_score = 1.0
            if recent_latencies and len(recent_latencies) > 1:
                # Calculate coefficient of variation (lower is more stable)
                mean_latency = statistics.mean(recent_latencies)
                if mean_latency > 0:
                    std_dev = statistics.stdev(recent_latencies)
                    cv = std_dev / mean_latency
                    stability_score = max(0.0, 1.0 - cv)  # Convert to 0-1 score

            return {
                "connector_id": connector_id,
                "performance_grade": performance_grade,
                "stability_score": stability_score,
                "current_metrics": metrics.to_dict(),
                "recent_measurements_count": len(recent_measurements),
                "distribution": self.get_latency_distribution(connector_id),
                "trends_summary": {
                    "improving": self._is_performance_improving(connector_id),
                    "degrading": self._is_performance_degrading(connector_id),
                    "stable": stability_score > 0.8
                }
            }

    def _is_performance_improving(self, connector_id: str, hours: int = 6) -> bool:
        """Check if performance is improving over time."""
        trends = self.get_latency_trends(connector_id, hours)
        if len(trends) < 3:
            return False

        # Compare recent vs older averages
        recent_avg = statistics.mean([t["average"] for t in trends[-3:] if t["count"] > 0])
        older_avg = statistics.mean([t["average"] for t in trends[:3] if t["count"] > 0])

        return recent_avg < older_avg * 0.9  # 10% improvement threshold

    def _is_performance_degrading(self, connector_id: str, hours: int = 6) -> bool:
        """Check if performance is degrading over time."""
        trends = self.get_latency_trends(connector_id, hours)
        if len(trends) < 3:
            return False

        # Compare recent vs older averages
        recent_avg = statistics.mean([t["average"] for t in trends[-3:] if t["count"] > 0])
        older_avg = statistics.mean([t["average"] for t in trends[:3] if t["count"] > 0])

        return recent_avg > older_avg * 1.1  # 10% degradation threshold

    def get_outliers(
        self,
        connector_id: str,
        threshold_factor: float = 3.0
    ) -> List[Dict[str, Any]]:
        """Get latency outliers (measurements significantly above average)."""
        with self._lock:
            if connector_id not in self._measurements:
                return []

            measurements = list(self._measurements[connector_id])
            if len(measurements) < 10:  # Need enough data
                return []

            latencies = [m.latency_ms for m in measurements]
            mean_latency = statistics.mean(latencies)
            std_dev = statistics.stdev(latencies) if len(latencies) > 1 else 0

            threshold = mean_latency + (threshold_factor * std_dev)

            outliers = []
            for measurement in measurements:
                if measurement.latency_ms > threshold:
                    outliers.append({
                        "timestamp": measurement.timestamp.isoformat(),
                        "latency_ms": measurement.latency_ms,
                        "request_type": measurement.request_type,
                        "success": measurement.success,
                        "timeout": measurement.timeout,
                        "deviation_factor": (measurement.latency_ms - mean_latency) / max(std_dev, 1),
                        "metadata": measurement.metadata
                    })

            # Sort by latency (highest first)
            outliers.sort(key=lambda x: x["latency_ms"], reverse=True)
            return outliers

    def cleanup_old_data(self) -> None:
        """Clean up old latency data beyond retention period."""
        with self._lock:
            cutoff_time = datetime.now() - self.retention_period

            # Clean up measurements
            for connector_id in list(self._measurements.keys()):
                measurements = self._measurements[connector_id]
                while measurements and measurements[0].timestamp < cutoff_time:
                    measurements.popleft()

            # Clean up global measurements
            while self._all_measurements and self._all_measurements[0].timestamp < cutoff_time:
                self._all_measurements.popleft()

            # Clean up hourly aggregates
            cutoff_hour = cutoff_time.strftime("%Y-%m-%d-%H")
            for connector_id in list(self._hourly_aggregates.keys()):
                hours_to_remove = []
                for hour_key in self._hourly_aggregates[connector_id]:
                    if hour_key < cutoff_hour:
                        hours_to_remove.append(hour_key)

                for hour_key in hours_to_remove:
                    del self._hourly_aggregates[connector_id][hour_key]

                # Remove connector if no hours remain
                if not self._hourly_aggregates[connector_id]:
                    del self._hourly_aggregates[connector_id]

    def reset_connector_metrics(self, connector_id: str) -> None:
        """Reset metrics for a specific connector."""
        with self._lock:
            if connector_id in self._metrics:
                metadata = self._metrics[connector_id].metadata
                self._metrics[connector_id] = LatencyData(
                    connector_id=connector_id,
                    window_start=datetime.now(),
                    metadata=metadata
                )

            self._measurements[connector_id].clear()
            self._active_requests[connector_id].clear()
            self._hourly_aggregates[connector_id].clear()

            logger.info(f"Reset latency metrics for connector: {connector_id}")

    def export_metrics(self, connector_id: Optional[str] = None) -> Dict[str, Any]:
        """Export latency metrics for analysis or storage."""
        with self._lock:
            if connector_id:
                if connector_id not in self._metrics:
                    return {}

                return {
                    "latency_metrics": self._metrics[connector_id].to_dict(),
                    "distribution": self.get_latency_distribution(connector_id),
                    "trends": self.get_latency_trends(connector_id),
                    "performance_summary": self.get_performance_summary(connector_id),
                    "outliers": self.get_outliers(connector_id),
                    "export_timestamp": datetime.now().isoformat()
                }
            else:
                return {
                    "all_latency_metrics": {
                        conn_id: metrics.to_dict()
                        for conn_id, metrics in self._metrics.items()
                    },
                    "global_summary": {
                        "total_connectors": len(self._metrics),
                        "total_measurements": len(self._all_measurements),
                        "avg_latency_all": statistics.mean([m.latency_ms for m in self._all_measurements]) if self._all_measurements else 0.0
                    },
                    "export_timestamp": datetime.now().isoformat()
                }