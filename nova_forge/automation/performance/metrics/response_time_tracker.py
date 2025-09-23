"""
Response Time Tracker for Nova Forge Performance Monitoring

This module tracks API response times and provides detailed metrics
for performance regression detection.
"""

import logging
import time
import asyncio
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from contextlib import asynccontextmanager
import statistics

from ..regression_detector import PerformanceMetric, RegressionType


@dataclass
class ResponseTimeMetrics:
    """Response time metrics for an endpoint."""
    endpoint: str
    method: str
    mean_response_time: float
    median_response_time: float
    p95_response_time: float
    p99_response_time: float
    min_response_time: float
    max_response_time: float
    request_count: int
    error_count: int
    error_rate: float
    timestamp: str


class ResponseTimeTracker:
    """
    Tracks API response times and generates performance metrics.

    Provides decorators and context managers for instrumenting
    API endpoints and collecting response time data.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the response time tracker."""
        self.logger = logging.getLogger(__name__)
        self.config = config or self._get_default_config()

        # In-memory storage for response times
        self._response_times: Dict[str, List[float]] = {}
        self._error_counts: Dict[str, int] = {}
        self._request_counts: Dict[str, int] = {}

    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            "max_samples_per_endpoint": 1000,
            "sample_retention_minutes": 60,
            "slow_request_threshold_ms": 1000,
            "track_user_agents": False,
            "track_request_sizes": False
        }

    @asynccontextmanager
    async def track_request(
        self,
        endpoint: str,
        method: str = "GET",
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Context manager for tracking request response time.

        Usage:
            async with tracker.track_request("/api/users", "GET"):
                # Make API call
                response = await api_call()
        """
        start_time = time.perf_counter()
        error_occurred = False

        try:
            yield
        except Exception as e:
            error_occurred = True
            self._record_error(endpoint, method)
            raise
        finally:
            end_time = time.perf_counter()
            response_time_ms = (end_time - start_time) * 1000

            self._record_response_time(
                endpoint,
                method,
                response_time_ms,
                error_occurred,
                metadata
            )

    def track_response_time(
        self,
        endpoint: str,
        method: str,
        response_time_ms: float,
        status_code: int = 200,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Manually record response time."""
        error_occurred = status_code >= 400

        self._record_response_time(
            endpoint,
            method,
            response_time_ms,
            error_occurred,
            metadata
        )

    def _record_response_time(
        self,
        endpoint: str,
        method: str,
        response_time_ms: float,
        error_occurred: bool,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Record response time internally."""
        key = f"{method}:{endpoint}"

        # Initialize if not exists
        if key not in self._response_times:
            self._response_times[key] = []
            self._error_counts[key] = 0
            self._request_counts[key] = 0

        # Record response time
        self._response_times[key].append(response_time_ms)
        self._request_counts[key] += 1

        if error_occurred:
            self._error_counts[key] += 1

        # Trim old samples to maintain memory
        max_samples = self.config["max_samples_per_endpoint"]
        if len(self._response_times[key]) > max_samples:
            self._response_times[key] = self._response_times[key][-max_samples:]

        # Log slow requests
        threshold = self.config["slow_request_threshold_ms"]
        if response_time_ms > threshold:
            self.logger.warning(
                f"Slow request detected: {method} {endpoint} took {response_time_ms:.2f}ms"
            )

    def _record_error(self, endpoint: str, method: str) -> None:
        """Record an error for an endpoint."""
        key = f"{method}:{endpoint}"

        if key not in self._error_counts:
            self._error_counts[key] = 0

        self._error_counts[key] += 1

    def get_endpoint_metrics(self, endpoint: str, method: str = "GET") -> Optional[ResponseTimeMetrics]:
        """Get metrics for a specific endpoint."""
        key = f"{method}:{endpoint}"

        if key not in self._response_times or not self._response_times[key]:
            return None

        response_times = self._response_times[key]
        request_count = self._request_counts.get(key, 0)
        error_count = self._error_counts.get(key, 0)

        # Calculate metrics
        mean_time = statistics.mean(response_times)
        median_time = statistics.median(response_times)
        min_time = min(response_times)
        max_time = max(response_times)

        # Calculate percentiles
        sorted_times = sorted(response_times)
        p95_time = self._percentile(sorted_times, 0.95)
        p99_time = self._percentile(sorted_times, 0.99)

        error_rate = error_count / request_count if request_count > 0 else 0.0

        return ResponseTimeMetrics(
            endpoint=endpoint,
            method=method,
            mean_response_time=mean_time,
            median_response_time=median_time,
            p95_response_time=p95_time,
            p99_response_time=p99_time,
            min_response_time=min_time,
            max_response_time=max_time,
            request_count=request_count,
            error_count=error_count,
            error_rate=error_rate,
            timestamp=datetime.utcnow().isoformat()
        )

    def get_all_metrics(self) -> List[ResponseTimeMetrics]:
        """Get metrics for all tracked endpoints."""
        metrics = []

        for key in self._response_times:
            if ":" in key:
                method, endpoint = key.split(":", 1)
                endpoint_metrics = self.get_endpoint_metrics(endpoint, method)
                if endpoint_metrics:
                    metrics.append(endpoint_metrics)

        return metrics

    def generate_performance_metrics(self) -> List[PerformanceMetric]:
        """Generate PerformanceMetric objects for regression detection."""
        metrics = []

        for endpoint_metrics in self.get_all_metrics():
            # Create metrics for different response time measures
            base_name = f"{endpoint_metrics.method}_{endpoint_metrics.endpoint.replace('/', '_')}"

            # Mean response time
            metrics.append(PerformanceMetric(
                metric_name=f"{base_name}_mean_response_time",
                metric_type=RegressionType.RESPONSE_TIME,
                value=endpoint_metrics.mean_response_time,
                unit="ms",
                timestamp=endpoint_metrics.timestamp,
                context={
                    "endpoint": endpoint_metrics.endpoint,
                    "method": endpoint_metrics.method,
                    "request_count": endpoint_metrics.request_count,
                    "error_rate": endpoint_metrics.error_rate
                }
            ))

            # P95 response time
            metrics.append(PerformanceMetric(
                metric_name=f"{base_name}_p95_response_time",
                metric_type=RegressionType.RESPONSE_TIME,
                value=endpoint_metrics.p95_response_time,
                unit="ms",
                timestamp=endpoint_metrics.timestamp,
                context={
                    "endpoint": endpoint_metrics.endpoint,
                    "method": endpoint_metrics.method,
                    "percentile": 95
                }
            ))

            # Error rate
            if endpoint_metrics.request_count > 0:
                metrics.append(PerformanceMetric(
                    metric_name=f"{base_name}_error_rate",
                    metric_type=RegressionType.THROUGHPUT,  # Using throughput type for rate metrics
                    value=endpoint_metrics.error_rate,
                    unit="percentage",
                    timestamp=endpoint_metrics.timestamp,
                    context={
                        "endpoint": endpoint_metrics.endpoint,
                        "method": endpoint_metrics.method,
                        "error_count": endpoint_metrics.error_count,
                        "request_count": endpoint_metrics.request_count
                    }
                ))

        return metrics

    def _percentile(self, sorted_data: List[float], percentile: float) -> float:
        """Calculate percentile value."""
        if not sorted_data:
            return 0.0

        index = percentile * (len(sorted_data) - 1)

        if index.is_integer():
            return sorted_data[int(index)]
        else:
            lower = sorted_data[int(index)]
            upper = sorted_data[int(index) + 1]
            return lower + (upper - lower) * (index - int(index))

    def reset_metrics(self) -> None:
        """Reset all collected metrics."""
        self._response_times.clear()
        self._error_counts.clear()
        self._request_counts.clear()
        self.logger.info("Response time metrics reset")

    def get_summary_stats(self) -> Dict[str, Any]:
        """Get summary statistics across all endpoints."""
        all_metrics = self.get_all_metrics()

        if not all_metrics:
            return {
                "total_endpoints": 0,
                "total_requests": 0,
                "total_errors": 0,
                "overall_error_rate": 0.0,
                "slowest_endpoint": None,
                "fastest_endpoint": None
            }

        total_requests = sum(m.request_count for m in all_metrics)
        total_errors = sum(m.error_count for m in all_metrics)
        overall_error_rate = total_errors / total_requests if total_requests > 0 else 0.0

        # Find slowest and fastest endpoints
        slowest = max(all_metrics, key=lambda m: m.mean_response_time)
        fastest = min(all_metrics, key=lambda m: m.mean_response_time)

        return {
            "total_endpoints": len(all_metrics),
            "total_requests": total_requests,
            "total_errors": total_errors,
            "overall_error_rate": overall_error_rate,
            "slowest_endpoint": {
                "endpoint": f"{slowest.method} {slowest.endpoint}",
                "mean_response_time": slowest.mean_response_time
            },
            "fastest_endpoint": {
                "endpoint": f"{fastest.method} {fastest.endpoint}",
                "mean_response_time": fastest.mean_response_time
            }
        }


# Decorator for automatic tracking
def track_response_time(
    tracker: ResponseTimeTracker,
    endpoint: Optional[str] = None,
    method: str = "GET"
):
    """
    Decorator for automatically tracking function response times.

    Usage:
        @track_response_time(tracker, "/api/users", "GET")
        async def get_users():
            # API implementation
            pass
    """
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            func_name = endpoint or f"{func.__module__}.{func.__name__}"
            async with tracker.track_request(func_name, method):
                return await func(*args, **kwargs)

        def sync_wrapper(*args, **kwargs):
            func_name = endpoint or f"{func.__module__}.{func.__name__}"
            start_time = time.perf_counter()
            error_occurred = False

            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                error_occurred = True
                tracker._record_error(func_name, method)
                raise
            finally:
                end_time = time.perf_counter()
                response_time_ms = (end_time - start_time) * 1000
                tracker._record_response_time(func_name, method, response_time_ms, error_occurred)

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator