"""Load testing metrics collection and analysis."""

import statistics
from dataclasses import dataclass
from typing import Dict, List, Any
from .load_tester import LoadTestResult, RequestResult, SystemMetrics


@dataclass
class LoadTestMetrics:
    """Aggregated metrics from load testing."""

    # Performance metrics
    avg_response_time: float
    p50_response_time: float
    p95_response_time: float
    p99_response_time: float
    throughput_rps: float

    # Error metrics
    total_errors: int
    error_rate: float
    error_breakdown: Dict[str, int]

    # System metrics
    peak_cpu: float
    peak_memory: float
    avg_cpu: float
    avg_memory: float


class PerformanceAnalyzer:
    """Analyzes load test performance and generates insights."""

    def analyze_results(self, result: LoadTestResult) -> LoadTestMetrics:
        """Generate comprehensive metrics from load test results."""

        successful_requests = [
            r for r in result.request_results
            if r.error is None and 200 <= r.status_code < 400
        ]

        if not successful_requests:
            return LoadTestMetrics(
                avg_response_time=0,
                p50_response_time=0,
                p95_response_time=0,
                p99_response_time=0,
                throughput_rps=0,
                total_errors=result.failed_requests,
                error_rate=1.0,
                error_breakdown=result.errors,
                peak_cpu=0,
                peak_memory=0,
                avg_cpu=0,
                avg_memory=0
            )

        response_times = [r.response_time_ms for r in successful_requests]
        sorted_times = sorted(response_times)

        # System metrics analysis
        peak_cpu = max((m.cpu_percent for m in result.system_metrics), default=0)
        peak_memory = max((m.memory_percent for m in result.system_metrics), default=0)
        avg_cpu = statistics.mean((m.cpu_percent for m in result.system_metrics)) if result.system_metrics else 0
        avg_memory = statistics.mean((m.memory_percent for m in result.system_metrics)) if result.system_metrics else 0

        return LoadTestMetrics(
            avg_response_time=statistics.mean(response_times),
            p50_response_time=sorted_times[int(0.5 * len(sorted_times))],
            p95_response_time=sorted_times[int(0.95 * len(sorted_times))],
            p99_response_time=sorted_times[int(0.99 * len(sorted_times))],
            throughput_rps=result.throughput_rps,
            total_errors=result.failed_requests,
            error_rate=result.error_rate,
            error_breakdown=result.errors,
            peak_cpu=peak_cpu,
            peak_memory=peak_memory,
            avg_cpu=avg_cpu,
            avg_memory=avg_memory
        )


__all__ = ["LoadTestMetrics", "PerformanceAnalyzer"]