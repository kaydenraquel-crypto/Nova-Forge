"""Performance testing framework for Nova Forge monitoring components."""

from __future__ import annotations

import asyncio
import logging
import statistics
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple
import threading
import psutil

logger = logging.getLogger(__name__)

__all__ = ["PerformanceTestSuite", "BenchmarkRunner", "LoadGenerator", "PerformanceReporter"]


@dataclass
class BenchmarkResult:
    """Result of a single benchmark test."""
    test_name: str
    duration_seconds: float
    operations_per_second: float
    total_operations: int
    error_count: int
    memory_usage_mb: float
    cpu_usage_percent: float
    latency_percentiles: Dict[str, float]
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LoadTestResult:
    """Result of a load test."""
    test_name: str
    target_rps: int
    actual_rps: float
    duration_seconds: float
    total_requests: int
    successful_requests: int
    failed_requests: int
    average_latency_ms: float
    latency_percentiles: Dict[str, float]
    error_rate: float
    throughput_over_time: List[Tuple[float, float]]  # (timestamp, rps)
    resource_usage: Dict[str, List[float]]


class BenchmarkRunner:
    """Runs performance benchmarks for monitoring components."""

    def __init__(self, max_workers: int = 4):
        self._max_workers = max_workers
        self._process = psutil.Process()

    async def benchmark_telemetry_overhead(
        self,
        telemetry_function: Callable,
        baseline_function: Callable,
        iterations: int = 10000,
    ) -> BenchmarkResult:
        """Benchmark telemetry overhead compared to baseline."""

        # Benchmark baseline function
        baseline_times = []
        for _ in range(100):  # Warmup
            start = time.perf_counter()
            baseline_function()
            baseline_times.append(time.perf_counter() - start)

        baseline_avg = statistics.mean(baseline_times)

        # Benchmark telemetry function
        telemetry_times = []
        start_memory = self._process.memory_info().rss / (1024 * 1024)
        start_cpu = self._process.cpu_percent()

        start_time = time.perf_counter()
        for _ in range(iterations):
            start = time.perf_counter()
            telemetry_function()
            telemetry_times.append(time.perf_counter() - start)

        end_time = time.perf_counter()
        end_memory = self._process.memory_info().rss / (1024 * 1024)
        end_cpu = self._process.cpu_percent()

        # Calculate metrics
        telemetry_avg = statistics.mean(telemetry_times)
        overhead_ratio = (telemetry_avg - baseline_avg) / baseline_avg if baseline_avg > 0 else 0

        latency_percentiles = self._calculate_percentiles(telemetry_times)

        return BenchmarkResult(
            test_name="telemetry_overhead",
            duration_seconds=end_time - start_time,
            operations_per_second=iterations / (end_time - start_time),
            total_operations=iterations,
            error_count=0,
            memory_usage_mb=end_memory - start_memory,
            cpu_usage_percent=end_cpu - start_cpu,
            latency_percentiles=latency_percentiles,
            metadata={
                "baseline_avg_ms": baseline_avg * 1000,
                "telemetry_avg_ms": telemetry_avg * 1000,
                "overhead_ratio": overhead_ratio,
                "overhead_percent": overhead_ratio * 100,
            }
        )

    async def benchmark_metric_collection(
        self,
        metric_function: Callable,
        target_rate: int = 1000,  # metrics per second
        duration_seconds: int = 30,
    ) -> BenchmarkResult:
        """Benchmark metric collection performance."""

        interval = 1.0 / target_rate
        errors = 0
        operations = 0

        start_memory = self._process.memory_info().rss / (1024 * 1024)
        start_cpu = self._process.cpu_percent()

        latencies = []
        start_time = time.perf_counter()
        end_time = start_time + duration_seconds

        while time.perf_counter() < end_time:
            try:
                operation_start = time.perf_counter()
                await metric_function() if asyncio.iscoroutinefunction(metric_function) else metric_function()
                operation_end = time.perf_counter()

                latencies.append((operation_end - operation_start) * 1000)  # Convert to ms
                operations += 1

                # Maintain target rate
                sleep_time = interval - (operation_end - operation_start)
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)

            except Exception as e:
                logger.debug(f"Benchmark operation failed: {e}")
                errors += 1

        actual_duration = time.perf_counter() - start_time
        end_memory = self._process.memory_info().rss / (1024 * 1024)
        end_cpu = self._process.cpu_percent()

        latency_percentiles = self._calculate_percentiles(latencies) if latencies else {}

        return BenchmarkResult(
            test_name="metric_collection",
            duration_seconds=actual_duration,
            operations_per_second=operations / actual_duration,
            total_operations=operations,
            error_count=errors,
            memory_usage_mb=end_memory - start_memory,
            cpu_usage_percent=end_cpu - start_cpu,
            latency_percentiles=latency_percentiles,
            metadata={
                "target_rate": target_rate,
                "actual_rate": operations / actual_duration,
                "rate_deviation": abs(target_rate - operations / actual_duration) / target_rate,
            }
        )

    def _calculate_percentiles(self, values: List[float]) -> Dict[str, float]:
        """Calculate percentiles for a list of values."""
        if not values:
            return {}

        sorted_values = sorted(values)
        length = len(sorted_values)

        percentiles = {}
        for p in [50, 90, 95, 99]:
            index = int((p / 100) * length)
            if index >= length:
                index = length - 1
            percentiles[f"p{p}"] = sorted_values[index]

        percentiles["min"] = sorted_values[0]
        percentiles["max"] = sorted_values[-1]
        percentiles["avg"] = statistics.mean(sorted_values)

        return percentiles


class LoadGenerator:
    """Generates load for testing monitoring systems."""

    def __init__(self, max_concurrent: int = 100):
        self._max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)

    async def generate_http_load(
        self,
        target_function: Callable,
        target_rps: int,
        duration_seconds: int,
        ramp_up_seconds: int = 10,
    ) -> LoadTestResult:
        """Generate HTTP load against a target function."""

        results = []
        errors = 0
        throughput_samples = []
        resource_samples = {"cpu": [], "memory": []}

        start_time = time.perf_counter()
        end_time = start_time + duration_seconds

        # Start resource monitoring
        monitor_task = asyncio.create_task(
            self._monitor_resources(resource_samples, duration_seconds)
        )

        # Calculate request intervals
        interval = 1.0 / target_rps
        next_request_time = start_time

        while time.perf_counter() < end_time:
            current_time = time.perf_counter()

            # Ramp up logic
            if current_time - start_time < ramp_up_seconds:
                ramp_factor = (current_time - start_time) / ramp_up_seconds
                actual_interval = interval / ramp_factor if ramp_factor > 0 else interval * 10
            else:
                actual_interval = interval

            # Wait for next request time
            if current_time < next_request_time:
                await asyncio.sleep(next_request_time - current_time)

            # Launch request
            task = asyncio.create_task(self._execute_request(target_function))
            asyncio.create_task(self._collect_request_result(task, results))

            next_request_time += actual_interval

            # Sample throughput every second
            if len(throughput_samples) == 0 or current_time - throughput_samples[-1][0] >= 1.0:
                current_rps = len([r for r in results if current_time - r.get('timestamp', 0) <= 1.0])
                throughput_samples.append((current_time, current_rps))

        # Wait for all requests to complete
        await asyncio.sleep(5)  # Grace period
        await monitor_task

        # Calculate results
        actual_duration = time.perf_counter() - start_time
        total_requests = len(results)
        successful_requests = len([r for r in results if not r.get('error')])
        failed_requests = total_requests - successful_requests

        latencies = [r['latency'] for r in results if 'latency' in r and not r.get('error')]
        average_latency = statistics.mean(latencies) if latencies else 0
        latency_percentiles = self._calculate_percentiles(latencies) if latencies else {}

        return LoadTestResult(
            test_name="http_load",
            target_rps=target_rps,
            actual_rps=total_requests / actual_duration,
            duration_seconds=actual_duration,
            total_requests=total_requests,
            successful_requests=successful_requests,
            failed_requests=failed_requests,
            average_latency_ms=average_latency,
            latency_percentiles=latency_percentiles,
            error_rate=failed_requests / total_requests if total_requests > 0 else 0,
            throughput_over_time=throughput_samples,
            resource_usage=resource_samples,
        )

    async def _execute_request(self, target_function: Callable) -> Dict[str, Any]:
        """Execute a single request."""
        async with self._semaphore:
            start_time = time.perf_counter()
            error = None

            try:
                if asyncio.iscoroutinefunction(target_function):
                    await target_function()
                else:
                    target_function()
            except Exception as e:
                error = str(e)

            end_time = time.perf_counter()

            return {
                'timestamp': end_time,
                'latency': (end_time - start_time) * 1000,  # ms
                'error': error,
            }

    async def _collect_request_result(
        self,
        task: asyncio.Task,
        results: List[Dict[str, Any]]
    ) -> None:
        """Collect result from a request task."""
        try:
            result = await task
            results.append(result)
        except Exception as e:
            results.append({
                'timestamp': time.perf_counter(),
                'latency': 0,
                'error': str(e),
            })

    async def _monitor_resources(
        self,
        samples: Dict[str, List[float]],
        duration_seconds: int,
    ) -> None:
        """Monitor resource usage during load test."""
        process = psutil.Process()
        start_time = time.perf_counter()

        while time.perf_counter() - start_time < duration_seconds:
            try:
                cpu_percent = process.cpu_percent()
                memory_mb = process.memory_info().rss / (1024 * 1024)

                samples["cpu"].append(cpu_percent)
                samples["memory"].append(memory_mb)

            except Exception as e:
                logger.debug(f"Resource monitoring error: {e}")

            await asyncio.sleep(1.0)

    def _calculate_percentiles(self, values: List[float]) -> Dict[str, float]:
        """Calculate percentiles for a list of values."""
        if not values:
            return {}

        sorted_values = sorted(values)
        length = len(sorted_values)

        percentiles = {}
        for p in [50, 90, 95, 99]:
            index = int((p / 100) * length)
            if index >= length:
                index = length - 1
            percentiles[f"p{p}"] = sorted_values[index]

        return percentiles


class PerformanceReporter:
    """Generates performance reports from test results."""

    def __init__(self):
        self._results: List[Any] = []

    def add_result(self, result: Any) -> None:
        """Add a test result."""
        self._results.append(result)

    def generate_summary_report(self) -> Dict[str, Any]:
        """Generate a summary performance report."""
        if not self._results:
            return {"error": "No test results available"}

        benchmark_results = [r for r in self._results if isinstance(r, BenchmarkResult)]
        load_test_results = [r for r in self._results if isinstance(r, LoadTestResult)]

        report = {
            "summary": {
                "total_tests": len(self._results),
                "benchmark_tests": len(benchmark_results),
                "load_tests": len(load_test_results),
                "generated_at": datetime.now(timezone.utc).isoformat(),
            },
            "benchmark_summary": self._summarize_benchmarks(benchmark_results),
            "load_test_summary": self._summarize_load_tests(load_test_results),
            "performance_analysis": self._analyze_performance(self._results),
        }

        return report

    def _summarize_benchmarks(self, results: List[BenchmarkResult]) -> Dict[str, Any]:
        """Summarize benchmark results."""
        if not results:
            return {}

        total_ops = sum(r.total_operations for r in results)
        total_duration = sum(r.duration_seconds for r in results)
        total_errors = sum(r.error_count for r in results)

        return {
            "total_operations": total_ops,
            "total_duration_seconds": total_duration,
            "total_errors": total_errors,
            "average_ops_per_second": total_ops / total_duration if total_duration > 0 else 0,
            "error_rate": total_errors / total_ops if total_ops > 0 else 0,
            "tests": [
                {
                    "name": r.test_name,
                    "ops_per_second": r.operations_per_second,
                    "error_count": r.error_count,
                    "memory_usage_mb": r.memory_usage_mb,
                    "cpu_usage_percent": r.cpu_usage_percent,
                    "p95_latency": r.latency_percentiles.get("p95", 0),
                }
                for r in results
            ]
        }

    def _summarize_load_tests(self, results: List[LoadTestResult]) -> Dict[str, Any]:
        """Summarize load test results."""
        if not results:
            return {}

        total_requests = sum(r.total_requests for r in results)
        total_successful = sum(r.successful_requests for r in results)
        total_failed = sum(r.failed_requests for r in results)

        return {
            "total_requests": total_requests,
            "successful_requests": total_successful,
            "failed_requests": total_failed,
            "overall_error_rate": total_failed / total_requests if total_requests > 0 else 0,
            "tests": [
                {
                    "name": r.test_name,
                    "target_rps": r.target_rps,
                    "actual_rps": r.actual_rps,
                    "error_rate": r.error_rate,
                    "average_latency_ms": r.average_latency_ms,
                    "p95_latency": r.latency_percentiles.get("p95", 0),
                }
                for r in results
            ]
        }

    def _analyze_performance(self, results: List[Any]) -> Dict[str, Any]:
        """Analyze overall performance characteristics."""
        analysis = {
            "recommendations": [],
            "concerns": [],
            "strengths": [],
        }

        # Analyze benchmark results
        benchmark_results = [r for r in results if isinstance(r, BenchmarkResult)]
        for result in benchmark_results:
            if result.test_name == "telemetry_overhead":
                overhead_percent = result.metadata.get("overhead_percent", 0)
                if overhead_percent > 5:
                    analysis["concerns"].append(
                        f"High telemetry overhead: {overhead_percent:.2f}% (target < 5%)"
                    )
                    analysis["recommendations"].append(
                        "Consider optimizing telemetry collection or reducing sampling rate"
                    )
                else:
                    analysis["strengths"].append(
                        f"Low telemetry overhead: {overhead_percent:.2f}%"
                    )

            if result.cpu_usage_percent > 50:
                analysis["concerns"].append(
                    f"High CPU usage in {result.test_name}: {result.cpu_usage_percent:.1f}%"
                )

            if result.memory_usage_mb > 100:
                analysis["concerns"].append(
                    f"High memory usage in {result.test_name}: {result.memory_usage_mb:.1f} MB"
                )

        # Analyze load test results
        load_test_results = [r for r in results if isinstance(r, LoadTestResult)]
        for result in load_test_results:
            if result.error_rate > 0.01:  # 1%
                analysis["concerns"].append(
                    f"High error rate in {result.test_name}: {result.error_rate:.2%}"
                )

            if result.average_latency_ms > 100:
                analysis["concerns"].append(
                    f"High latency in {result.test_name}: {result.average_latency_ms:.1f}ms"
                )

            deviation = abs(result.actual_rps - result.target_rps) / result.target_rps
            if deviation > 0.1:  # 10% deviation
                analysis["concerns"].append(
                    f"RPS target deviation in {result.test_name}: {deviation:.1%}"
                )

        return analysis

    def export_detailed_report(self, filename: str) -> None:
        """Export detailed report to file."""
        import json

        report = {
            "metadata": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "total_results": len(self._results),
            },
            "results": [
                result.__dict__ if hasattr(result, '__dict__') else result
                for result in self._results
            ]
        }

        with open(filename, 'w') as f:
            json.dump(report, f, indent=2, default=str)


class PerformanceTestSuite:
    """Complete performance test suite for Nova Forge monitoring."""

    def __init__(self):
        self.benchmark_runner = BenchmarkRunner()
        self.load_generator = LoadGenerator()
        self.reporter = PerformanceReporter()

    async def run_full_test_suite(
        self,
        telemetry_function: Optional[Callable] = None,
        metric_function: Optional[Callable] = None,
        monitoring_endpoint: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """Run the complete performance test suite."""

        logger.info("Starting Nova Forge performance test suite")

        # Run telemetry overhead benchmark
        if telemetry_function:
            def baseline():
                pass  # Minimal baseline function

            overhead_result = await self.benchmark_runner.benchmark_telemetry_overhead(
                telemetry_function, baseline, iterations=5000
            )
            self.reporter.add_result(overhead_result)
            logger.info(f"Telemetry overhead: {overhead_result.metadata.get('overhead_percent', 0):.2f}%")

        # Run metric collection benchmark
        if metric_function:
            metric_result = await self.benchmark_runner.benchmark_metric_collection(
                metric_function, target_rate=1000, duration_seconds=30
            )
            self.reporter.add_result(metric_result)
            logger.info(f"Metric collection rate: {metric_result.operations_per_second:.0f} ops/sec")

        # Run load test on monitoring endpoint
        if monitoring_endpoint:
            load_result = await self.load_generator.generate_http_load(
                monitoring_endpoint, target_rps=100, duration_seconds=60
            )
            self.reporter.add_result(load_result)
            logger.info(f"Load test error rate: {load_result.error_rate:.2%}")

        # Generate report
        report = self.reporter.generate_summary_report()

        logger.info("Performance test suite completed")
        return report