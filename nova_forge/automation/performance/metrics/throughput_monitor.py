"""
Throughput Monitor for Nova Forge Performance Monitoring

This module monitors system throughput metrics including requests per second,
data processing rates, and transaction volumes for performance analysis.
"""

import logging
import time
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from collections import deque, defaultdict
import statistics

from ..regression_detector import PerformanceMetric, RegressionType


@dataclass
class ThroughputMetrics:
    """Throughput metrics for a specific resource or endpoint."""
    resource_name: str
    requests_per_second: float
    transactions_per_minute: float
    data_processed_mb_per_second: float
    concurrent_requests: int
    peak_rps: float
    average_rps: float
    total_requests: int
    measurement_period_seconds: int
    timestamp: str


@dataclass
class ThroughputDataPoint:
    """Single throughput measurement."""
    timestamp: float
    count: int
    data_size_bytes: int = 0


class ThroughputMonitor:
    """
    Monitors system throughput across various metrics.

    Tracks requests per second, data processing rates, transaction volumes,
    and concurrent request levels for performance regression detection.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the throughput monitor."""
        self.logger = logging.getLogger(__name__)
        self.config = config or self._get_default_config()

        # Thread-safe data structures
        self._lock = threading.RLock()

        # Sliding window data storage
        self._request_data: Dict[str, deque] = defaultdict(lambda: deque(maxlen=self.config["max_data_points"]))
        self._data_size_data: Dict[str, deque] = defaultdict(lambda: deque(maxlen=self.config["max_data_points"]))
        self._concurrent_requests: Dict[str, int] = defaultdict(int)

        # Aggregated metrics cache
        self._metrics_cache: Dict[str, ThroughputMetrics] = {}
        self._cache_timestamp: Dict[str, float] = {}

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            "measurement_window_seconds": 300,  # 5 minutes
            "max_data_points": 1000,
            "cache_duration_seconds": 60,
            "rps_calculation_window": 60,  # 1 minute for RPS calculation
            "high_throughput_threshold": 1000,  # requests per second
            "low_throughput_threshold": 10,
            "data_size_tracking": True
        }

    def record_request(
        self,
        resource_name: str,
        count: int = 1,
        data_size_bytes: int = 0,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Record request(s) for throughput calculation.

        Args:
            resource_name: Name of the resource/endpoint
            count: Number of requests
            data_size_bytes: Size of data processed
            metadata: Additional context information
        """
        with self._lock:
            current_time = time.time()

            data_point = ThroughputDataPoint(
                timestamp=current_time,
                count=count,
                data_size_bytes=data_size_bytes
            )

            self._request_data[resource_name].append(data_point)

            if self.config["data_size_tracking"] and data_size_bytes > 0:
                self._data_size_data[resource_name].append(data_point)

            # Invalidate cache for this resource
            if resource_name in self._cache_timestamp:
                del self._cache_timestamp[resource_name]

    def start_request(self, resource_name: str) -> None:
        """Mark the start of a concurrent request."""
        with self._lock:
            self._concurrent_requests[resource_name] += 1

    def end_request(self, resource_name: str) -> None:
        """Mark the end of a concurrent request."""
        with self._lock:
            if self._concurrent_requests[resource_name] > 0:
                self._concurrent_requests[resource_name] -= 1

    def get_throughput_metrics(self, resource_name: str) -> Optional[ThroughputMetrics]:
        """Get current throughput metrics for a resource."""
        with self._lock:
            # Check cache validity
            cache_valid = (
                resource_name in self._cache_timestamp and
                time.time() - self._cache_timestamp[resource_name] < self.config["cache_duration_seconds"]
            )

            if cache_valid and resource_name in self._metrics_cache:
                return self._metrics_cache[resource_name]

            # Calculate fresh metrics
            metrics = self._calculate_throughput_metrics(resource_name)

            if metrics:
                self._metrics_cache[resource_name] = metrics
                self._cache_timestamp[resource_name] = time.time()

            return metrics

    def _calculate_throughput_metrics(self, resource_name: str) -> Optional[ThroughputMetrics]:
        """Calculate throughput metrics for a resource."""
        if resource_name not in self._request_data:
            return None

        request_data = list(self._request_data[resource_name])
        if not request_data:
            return None

        current_time = time.time()
        window_start = current_time - self.config["measurement_window_seconds"]

        # Filter data within measurement window
        recent_data = [dp for dp in request_data if dp.timestamp >= window_start]
        if not recent_data:
            return None

        # Calculate basic metrics
        total_requests = sum(dp.count for dp in recent_data)
        measurement_period = current_time - recent_data[0].timestamp

        if measurement_period <= 0:
            return None

        # Requests per second
        rps = total_requests / measurement_period if measurement_period > 0 else 0

        # Transactions per minute
        tpm = (total_requests / measurement_period) * 60 if measurement_period > 0 else 0

        # Data processing rate (MB/s)
        total_bytes = sum(dp.data_size_bytes for dp in recent_data)
        data_mb_per_second = (total_bytes / (1024 * 1024)) / measurement_period if measurement_period > 0 else 0

        # Peak and average RPS calculation
        peak_rps, average_rps = self._calculate_rps_stats(recent_data)

        # Current concurrent requests
        concurrent_requests = self._concurrent_requests.get(resource_name, 0)

        return ThroughputMetrics(
            resource_name=resource_name,
            requests_per_second=rps,
            transactions_per_minute=tpm,
            data_processed_mb_per_second=data_mb_per_second,
            concurrent_requests=concurrent_requests,
            peak_rps=peak_rps,
            average_rps=average_rps,
            total_requests=total_requests,
            measurement_period_seconds=int(measurement_period),
            timestamp=datetime.utcnow().isoformat()
        )

    def _calculate_rps_stats(self, data_points: List[ThroughputDataPoint]) -> Tuple[float, float]:
        """Calculate peak and average RPS from data points."""
        if not data_points:
            return 0.0, 0.0

        window_size = self.config["rps_calculation_window"]
        rps_values = []

        # Group data into time windows
        start_time = data_points[0].timestamp
        end_time = data_points[-1].timestamp

        current_window_start = start_time
        while current_window_start < end_time:
            window_end = current_window_start + window_size

            # Count requests in this window
            window_requests = sum(
                dp.count for dp in data_points
                if current_window_start <= dp.timestamp < window_end
            )

            if window_requests > 0:
                rps = window_requests / window_size
                rps_values.append(rps)

            current_window_start = window_end

        if not rps_values:
            return 0.0, 0.0

        peak_rps = max(rps_values)
        average_rps = statistics.mean(rps_values)

        return peak_rps, average_rps

    def get_all_metrics(self) -> List[ThroughputMetrics]:
        """Get throughput metrics for all monitored resources."""
        metrics = []

        with self._lock:
            for resource_name in self._request_data.keys():
                resource_metrics = self.get_throughput_metrics(resource_name)
                if resource_metrics:
                    metrics.append(resource_metrics)

        return metrics

    def generate_performance_metrics(self) -> List[PerformanceMetric]:
        """Generate PerformanceMetric objects for regression detection."""
        metrics = []

        for throughput_metrics in self.get_all_metrics():
            resource_name = throughput_metrics.resource_name.replace('/', '_').replace(' ', '_')

            # Requests per second metric
            metrics.append(PerformanceMetric(
                metric_name=f"{resource_name}_requests_per_second",
                metric_type=RegressionType.THROUGHPUT,
                value=throughput_metrics.requests_per_second,
                unit="req/s",
                timestamp=throughput_metrics.timestamp,
                context={
                    "resource": throughput_metrics.resource_name,
                    "measurement_period": throughput_metrics.measurement_period_seconds,
                    "total_requests": throughput_metrics.total_requests
                }
            ))

            # Peak RPS metric
            metrics.append(PerformanceMetric(
                metric_name=f"{resource_name}_peak_rps",
                metric_type=RegressionType.THROUGHPUT,
                value=throughput_metrics.peak_rps,
                unit="req/s",
                timestamp=throughput_metrics.timestamp,
                context={
                    "resource": throughput_metrics.resource_name,
                    "metric_type": "peak"
                }
            ))

            # Transactions per minute
            metrics.append(PerformanceMetric(
                metric_name=f"{resource_name}_transactions_per_minute",
                metric_type=RegressionType.THROUGHPUT,
                value=throughput_metrics.transactions_per_minute,
                unit="txn/min",
                timestamp=throughput_metrics.timestamp,
                context={
                    "resource": throughput_metrics.resource_name,
                    "measurement_period": throughput_metrics.measurement_period_seconds
                }
            ))

            # Data processing rate
            if throughput_metrics.data_processed_mb_per_second > 0:
                metrics.append(PerformanceMetric(
                    metric_name=f"{resource_name}_data_processing_rate",
                    metric_type=RegressionType.THROUGHPUT,
                    value=throughput_metrics.data_processed_mb_per_second,
                    unit="MB/s",
                    timestamp=throughput_metrics.timestamp,
                    context={
                        "resource": throughput_metrics.resource_name,
                        "data_type": "processing_rate"
                    }
                ))

            # Concurrent requests
            if throughput_metrics.concurrent_requests > 0:
                metrics.append(PerformanceMetric(
                    metric_name=f"{resource_name}_concurrent_requests",
                    metric_type=RegressionType.RESOURCE_UTILIZATION,
                    value=throughput_metrics.concurrent_requests,
                    unit="count",
                    timestamp=throughput_metrics.timestamp,
                    context={
                        "resource": throughput_metrics.resource_name,
                        "metric_type": "concurrency"
                    }
                ))

        return metrics

    def detect_throughput_anomalies(self, resource_name: str) -> List[Dict[str, Any]]:
        """Detect throughput anomalies for a resource."""
        anomalies = []

        metrics = self.get_throughput_metrics(resource_name)
        if not metrics:
            return anomalies

        # Check for high throughput
        if metrics.requests_per_second > self.config["high_throughput_threshold"]:
            anomalies.append({
                "type": "high_throughput",
                "severity": "warning",
                "message": f"High throughput detected: {metrics.requests_per_second:.1f} req/s",
                "threshold": self.config["high_throughput_threshold"],
                "actual_value": metrics.requests_per_second
            })

        # Check for low throughput
        if metrics.requests_per_second < self.config["low_throughput_threshold"]:
            anomalies.append({
                "type": "low_throughput",
                "severity": "warning",
                "message": f"Low throughput detected: {metrics.requests_per_second:.1f} req/s",
                "threshold": self.config["low_throughput_threshold"],
                "actual_value": metrics.requests_per_second
            })

        # Check for high variance between peak and average
        rps_variance = abs(metrics.peak_rps - metrics.average_rps) / metrics.average_rps if metrics.average_rps > 0 else 0
        if rps_variance > 2.0:  # Peak is more than 200% of average
            anomalies.append({
                "type": "high_variance",
                "severity": "info",
                "message": f"High throughput variance: peak {metrics.peak_rps:.1f} vs avg {metrics.average_rps:.1f}",
                "variance_ratio": rps_variance
            })

        return anomalies

    def get_resource_summary(self, resource_name: str) -> Dict[str, Any]:
        """Get comprehensive summary for a resource."""
        metrics = self.get_throughput_metrics(resource_name)
        if not metrics:
            return {"error": "No data available for resource"}

        anomalies = self.detect_throughput_anomalies(resource_name)

        return {
            "resource_name": resource_name,
            "current_rps": metrics.requests_per_second,
            "peak_rps": metrics.peak_rps,
            "average_rps": metrics.average_rps,
            "transactions_per_minute": metrics.transactions_per_minute,
            "data_processing_mb_per_second": metrics.data_processed_mb_per_second,
            "concurrent_requests": metrics.concurrent_requests,
            "total_requests": metrics.total_requests,
            "measurement_period_seconds": metrics.measurement_period_seconds,
            "anomalies": anomalies,
            "status": "healthy" if not anomalies else "warning"
        }

    def get_system_summary(self) -> Dict[str, Any]:
        """Get system-wide throughput summary."""
        all_metrics = self.get_all_metrics()

        if not all_metrics:
            return {
                "total_resources": 0,
                "total_rps": 0,
                "total_concurrent_requests": 0,
                "highest_throughput_resource": None,
                "lowest_throughput_resource": None
            }

        total_rps = sum(m.requests_per_second for m in all_metrics)
        total_concurrent = sum(m.concurrent_requests for m in all_metrics)

        highest_throughput = max(all_metrics, key=lambda m: m.requests_per_second)
        lowest_throughput = min(all_metrics, key=lambda m: m.requests_per_second)

        return {
            "total_resources": len(all_metrics),
            "total_rps": total_rps,
            "total_concurrent_requests": total_concurrent,
            "highest_throughput_resource": {
                "name": highest_throughput.resource_name,
                "rps": highest_throughput.requests_per_second
            },
            "lowest_throughput_resource": {
                "name": lowest_throughput.resource_name,
                "rps": lowest_throughput.requests_per_second
            },
            "average_resource_rps": total_rps / len(all_metrics)
        }

    def cleanup_old_data(self) -> None:
        """Remove old data points to manage memory usage."""
        with self._lock:
            current_time = time.time()
            retention_window = self.config["measurement_window_seconds"] * 2  # Keep 2x measurement window

            for resource_name in list(self._request_data.keys()):
                # Clean request data
                old_data = self._request_data[resource_name]
                new_data = deque([
                    dp for dp in old_data
                    if current_time - dp.timestamp <= retention_window
                ], maxlen=self.config["max_data_points"])
                self._request_data[resource_name] = new_data

                # Clean data size data
                if resource_name in self._data_size_data:
                    old_size_data = self._data_size_data[resource_name]
                    new_size_data = deque([
                        dp for dp in old_size_data
                        if current_time - dp.timestamp <= retention_window
                    ], maxlen=self.config["max_data_points"])
                    self._data_size_data[resource_name] = new_size_data

                # Remove empty collections
                if not new_data:
                    del self._request_data[resource_name]
                    self._concurrent_requests.pop(resource_name, None)
                    self._metrics_cache.pop(resource_name, None)
                    self._cache_timestamp.pop(resource_name, None)

        self.logger.debug("Cleaned up old throughput data")

    def reset_metrics(self, resource_name: Optional[str] = None) -> None:
        """Reset metrics for a specific resource or all resources."""
        with self._lock:
            if resource_name:
                # Reset specific resource
                self._request_data.pop(resource_name, None)
                self._data_size_data.pop(resource_name, None)
                self._concurrent_requests.pop(resource_name, None)
                self._metrics_cache.pop(resource_name, None)
                self._cache_timestamp.pop(resource_name, None)
                self.logger.info(f"Reset throughput metrics for {resource_name}")
            else:
                # Reset all
                self._request_data.clear()
                self._data_size_data.clear()
                self._concurrent_requests.clear()
                self._metrics_cache.clear()
                self._cache_timestamp.clear()
                self.logger.info("Reset all throughput metrics")