"""Throughput Benchmarking Suite for Nova Forge.

This module provides comprehensive throughput benchmarking to measure
the system's capacity to handle requests per second under various conditions.
"""

from __future__ import annotations

import asyncio
import json
import logging
import statistics
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Callable
from uuid import uuid4

import httpx
import pytest
from faker import Faker

from backend.forge_orchestrator.profiling import ProfilerSuite


@dataclass
class ThroughputBaseline:
    """Baseline throughput measurements for comparison."""

    operation: str
    timestamp: datetime
    requests_per_second: float
    max_concurrent_requests: int
    success_rate: float
    average_response_time_ms: float
    p95_response_time_ms: float
    total_requests: int
    test_duration_seconds: float
    environment: str = "test"
    version: str = "unknown"


@dataclass
class ThroughputMeasurement:
    """Single throughput measurement during testing."""

    timestamp: datetime
    requests_sent: int
    requests_completed: int
    requests_failed: int
    current_rps: float
    active_connections: int
    cpu_usage_percent: float = 0.0
    memory_usage_percent: float = 0.0


@dataclass
class ThroughputResult:
    """Results of a throughput benchmark."""

    benchmark_id: str
    operation: str
    start_time: datetime
    end_time: datetime
    test_duration_seconds: float

    # Throughput metrics
    total_requests_sent: int = 0
    total_requests_completed: int = 0
    total_requests_failed: int = 0
    average_rps: float = 0.0
    peak_rps: float = 0.0
    sustained_rps: float = 0.0

    # Response time metrics
    average_response_time_ms: float = 0.0
    p50_response_time_ms: float = 0.0
    p95_response_time_ms: float = 0.0
    p99_response_time_ms: float = 0.0

    # Quality metrics
    success_rate: float = 0.0
    error_rate: float = 0.0
    timeout_rate: float = 0.0

    # Resource metrics
    peak_cpu_usage: float = 0.0
    peak_memory_usage: float = 0.0
    peak_concurrent_connections: int = 0

    # Detailed measurements
    measurements: List[ThroughputMeasurement] = field(default_factory=list)
    response_times: List[float] = field(default_factory=list)
    errors: Dict[str, int] = field(default_factory=dict)

    # Comparison with baseline
    baseline: Optional[ThroughputBaseline] = None
    performance_degradation: float = 0.0
    capacity_regression: bool = False


class ThroughputBenchmarker:
    """Comprehensive throughput benchmarking framework."""

    def __init__(
        self,
        base_url: str = "http://localhost:8100",
        baseline_file: Optional[Path] = None,
        logger: Optional[logging.Logger] = None
    ):
        """Initialize throughput benchmarker."""
        self.base_url = base_url.rstrip("/")
        self.baseline_file = baseline_file or Path("throughput_baselines.json")
        self.logger = logger or logging.getLogger("nova_forge.throughput_benchmark")
        self.profiler = ProfilerSuite()
        self.fake = Faker()

        # Load existing baselines
        self.baselines: Dict[str, ThroughputBaseline] = self._load_baselines()

    def _load_baselines(self) -> Dict[str, ThroughputBaseline]:
        """Load baseline throughput measurements."""
        baselines = {}

        if self.baseline_file.exists():
            try:
                with open(self.baseline_file, 'r') as f:
                    data = json.load(f)

                for operation, baseline_data in data.items():
                    baselines[operation] = ThroughputBaseline(
                        operation=baseline_data["operation"],
                        timestamp=datetime.fromisoformat(baseline_data["timestamp"]),
                        requests_per_second=baseline_data["requests_per_second"],
                        max_concurrent_requests=baseline_data["max_concurrent_requests"],
                        success_rate=baseline_data["success_rate"],
                        average_response_time_ms=baseline_data["average_response_time_ms"],
                        p95_response_time_ms=baseline_data["p95_response_time_ms"],
                        total_requests=baseline_data["total_requests"],
                        test_duration_seconds=baseline_data["test_duration_seconds"],
                        environment=baseline_data.get("environment", "test"),
                        version=baseline_data.get("version", "unknown")
                    )

                self.logger.info("Loaded %d throughput baselines", len(baselines))

            except Exception as e:
                self.logger.warning("Failed to load throughput baselines: %s", e)

        return baselines

    def _save_baselines(self) -> None:
        """Save throughput baselines to file."""
        try:
            data = {}
            for operation, baseline in self.baselines.items():
                data[operation] = {
                    "operation": baseline.operation,
                    "timestamp": baseline.timestamp.isoformat(),
                    "requests_per_second": baseline.requests_per_second,
                    "max_concurrent_requests": baseline.max_concurrent_requests,
                    "success_rate": baseline.success_rate,
                    "average_response_time_ms": baseline.average_response_time_ms,
                    "p95_response_time_ms": baseline.p95_response_time_ms,
                    "total_requests": baseline.total_requests,
                    "test_duration_seconds": baseline.test_duration_seconds,
                    "environment": baseline.environment,
                    "version": baseline.version
                }

            with open(self.baseline_file, 'w') as f:
                json.dump(data, f, indent=2)

            self.logger.info("Saved %d throughput baselines", len(data))

        except Exception as e:
            self.logger.error("Failed to save throughput baselines: %s", e)

    async def benchmark_throughput(
        self,
        operation_name: str,
        request_func: Callable,
        duration_seconds: int = 60,
        max_concurrent: int = 50,
        ramp_up_seconds: int = 10,
        target_rps: Optional[float] = None,
        update_baseline: bool = False
    ) -> ThroughputResult:
        """Benchmark throughput for a specific operation."""

        benchmark_id = str(uuid4())
        start_time = datetime.now(timezone.utc)

        self.logger.info(
            "Starting throughput benchmark: %s (duration: %ds, max_concurrent: %d)",
            operation_name, duration_seconds, max_concurrent
        )

        result = ThroughputResult(
            benchmark_id=benchmark_id,
            operation=operation_name,
            start_time=start_time,
            end_time=start_time,  # Will be updated
            test_duration_seconds=duration_seconds
        )

        # Create HTTP client with appropriate limits
        async with httpx.AsyncClient(
            limits=httpx.Limits(
                max_connections=max_concurrent * 2,
                max_keepalive_connections=max_concurrent
            ),
            timeout=httpx.Timeout(30.0)
        ) as client:

            # Start monitoring task
            monitor_task = asyncio.create_task(
                self._monitor_throughput(result)
            )

            try:
                # Execute throughput test
                await self._execute_throughput_test(
                    client, request_func, result, duration_seconds,
                    max_concurrent, ramp_up_seconds, target_rps
                )

            finally:
                # Stop monitoring
                monitor_task.cancel()
                try:
                    await monitor_task
                except asyncio.CancelledError:
                    pass

        result.end_time = datetime.now(timezone.utc)
        result.test_duration_seconds = (result.end_time - result.start_time).total_seconds()

        # Analyze results
        self._analyze_throughput_results(result)

        # Compare with baseline
        if operation_name in self.baselines:
            result.baseline = self.baselines[operation_name]
            self._detect_throughput_regression(result)

        # Update baseline if requested
        if update_baseline and result.success_rate >= 0.90:
            self._update_throughput_baseline(result)

        self.logger.info(
            "Throughput benchmark completed: %s - %.1f RPS avg, %.1f RPS peak, %.1f%% success",
            operation_name, result.average_rps, result.peak_rps, result.success_rate * 100
        )

        return result

    async def _execute_throughput_test(
        self,
        client: httpx.AsyncClient,
        request_func: Callable,
        result: ThroughputResult,
        duration_seconds: int,
        max_concurrent: int,
        ramp_up_seconds: int,
        target_rps: Optional[float]
    ) -> None:
        """Execute the actual throughput test."""

        test_start = time.time()
        request_tasks = set()
        completed_requests = []
        failed_requests = []

        while time.time() - test_start < duration_seconds:
            current_time = time.time()
            elapsed = current_time - test_start

            # Calculate target concurrent requests based on ramp-up
            if elapsed < ramp_up_seconds:
                ramp_progress = elapsed / ramp_up_seconds
                current_max_concurrent = int(max_concurrent * ramp_progress)
            else:
                current_max_concurrent = max_concurrent

            # Rate limiting if target RPS is specified
            if target_rps:
                expected_requests = target_rps * elapsed
                if result.total_requests_sent >= expected_requests:
                    await asyncio.sleep(0.1)
                    continue

            # Start new requests if under limit
            while len(request_tasks) < current_max_concurrent:
                task = asyncio.create_task(
                    self._execute_request(client, request_func, current_time)
                )
                request_tasks.add(task)
                result.total_requests_sent += 1

            # Collect completed requests
            done_tasks = {task for task in request_tasks if task.done()}
            for task in done_tasks:
                request_tasks.remove(task)
                try:
                    request_result = await task
                    if request_result["success"]:
                        completed_requests.append(request_result)
                        result.total_requests_completed += 1
                    else:
                        failed_requests.append(request_result)
                        result.total_requests_failed += 1

                        error_type = request_result.get("error_type", "unknown")
                        result.errors[error_type] = result.errors.get(error_type, 0) + 1

                except Exception as e:
                    result.total_requests_failed += 1
                    result.errors["task_exception"] = result.errors.get("task_exception", 0) + 1

            await asyncio.sleep(0.01)  # Small delay to prevent tight loop

        # Wait for remaining requests to complete (with timeout)
        if request_tasks:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*request_tasks, return_exceptions=True),
                    timeout=30.0
                )
            except asyncio.TimeoutError:
                # Cancel remaining tasks
                for task in request_tasks:
                    task.cancel()

        # Store response times
        result.response_times = [req["response_time_ms"] for req in completed_requests]

    async def _execute_request(
        self,
        client: httpx.AsyncClient,
        request_func: Callable,
        start_timestamp: float
    ) -> Dict[str, Any]:
        """Execute a single request and measure response time."""

        request_start = time.perf_counter()
        try:
            response = await request_func(client)
            response_time_ms = (time.perf_counter() - request_start) * 1000

            return {
                "success": True,
                "response_time_ms": response_time_ms,
                "timestamp": start_timestamp,
                "status_code": getattr(response, "status_code", 200),
                "response_size": len(getattr(response, "content", b""))
            }

        except asyncio.TimeoutError:
            response_time_ms = (time.perf_counter() - request_start) * 1000
            return {
                "success": False,
                "response_time_ms": response_time_ms,
                "timestamp": start_timestamp,
                "error_type": "timeout"
            }

        except Exception as e:
            response_time_ms = (time.perf_counter() - request_start) * 1000
            return {
                "success": False,
                "response_time_ms": response_time_ms,
                "timestamp": start_timestamp,
                "error_type": type(e).__name__,
                "error_message": str(e)
            }

    async def _monitor_throughput(self, result: ThroughputResult) -> None:
        """Monitor throughput metrics during testing."""
        import psutil

        last_completed = 0
        measurement_interval = 1.0

        while True:
            try:
                timestamp = datetime.now(timezone.utc)

                # Calculate current RPS
                current_completed = result.total_requests_completed
                requests_in_interval = current_completed - last_completed
                current_rps = requests_in_interval / measurement_interval
                last_completed = current_completed

                # Get system metrics
                cpu_percent = psutil.cpu_percent()
                memory_percent = psutil.virtual_memory().percent

                measurement = ThroughputMeasurement(
                    timestamp=timestamp,
                    requests_sent=result.total_requests_sent,
                    requests_completed=result.total_requests_completed,
                    requests_failed=result.total_requests_failed,
                    current_rps=current_rps,
                    active_connections=result.total_requests_sent - result.total_requests_completed - result.total_requests_failed,
                    cpu_usage_percent=cpu_percent,
                    memory_usage_percent=memory_percent
                )

                result.measurements.append(measurement)

                # Update peak metrics
                result.peak_rps = max(result.peak_rps, current_rps)
                result.peak_cpu_usage = max(result.peak_cpu_usage, cpu_percent)
                result.peak_memory_usage = max(result.peak_memory_usage, memory_percent)
                result.peak_concurrent_connections = max(
                    result.peak_concurrent_connections,
                    measurement.active_connections
                )

                await asyncio.sleep(measurement_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Throughput monitoring error: %s", e)
                await asyncio.sleep(measurement_interval)

    def _analyze_throughput_results(self, result: ThroughputResult) -> None:
        """Analyze throughput test results."""

        if result.test_duration_seconds > 0:
            result.average_rps = result.total_requests_completed / result.test_duration_seconds

        total_requests = result.total_requests_sent
        if total_requests > 0:
            result.success_rate = result.total_requests_completed / total_requests
            result.error_rate = result.total_requests_failed / total_requests
            result.timeout_rate = result.errors.get("timeout", 0) / total_requests

        # Calculate sustained RPS (exclude first 25% for ramp-up)
        if len(result.measurements) > 4:
            sustained_measurements = result.measurements[len(result.measurements) // 4:]
            sustained_rps_values = [m.current_rps for m in sustained_measurements if m.current_rps > 0]
            if sustained_rps_values:
                result.sustained_rps = statistics.mean(sustained_rps_values)

        # Calculate response time statistics
        if result.response_times:
            result.average_response_time_ms = statistics.mean(result.response_times)
            sorted_times = sorted(result.response_times)
            result.p50_response_time_ms = sorted_times[len(sorted_times) // 2]
            result.p95_response_time_ms = sorted_times[int(0.95 * len(sorted_times))]
            result.p99_response_time_ms = sorted_times[int(0.99 * len(sorted_times))]

    def _detect_throughput_regression(self, result: ThroughputResult) -> None:
        """Detect throughput regression compared to baseline."""
        if not result.baseline:
            return

        baseline = result.baseline

        # Calculate performance degradation
        rps_delta = ((baseline.requests_per_second - result.average_rps) /
                    baseline.requests_per_second * 100)

        result.performance_degradation = rps_delta

        # Regression thresholds
        capacity_regression_threshold = 20.0  # 20% decrease in RPS

        if rps_delta > capacity_regression_threshold:
            result.capacity_regression = True
            self.logger.warning(
                "Throughput regression detected for %s: %.1f%% decrease in RPS (%.1f -> %.1f)",
                result.operation, rps_delta, baseline.requests_per_second, result.average_rps
            )

    def _update_throughput_baseline(self, result: ThroughputResult) -> None:
        """Update throughput baseline with new measurements."""
        baseline = ThroughputBaseline(
            operation=result.operation,
            timestamp=result.end_time,
            requests_per_second=result.average_rps,
            max_concurrent_requests=result.peak_concurrent_connections,
            success_rate=result.success_rate,
            average_response_time_ms=result.average_response_time_ms,
            p95_response_time_ms=result.p95_response_time_ms,
            total_requests=result.total_requests_completed,
            test_duration_seconds=result.test_duration_seconds
        )

        self.baselines[result.operation] = baseline
        self._save_baselines()

        self.logger.info("Updated throughput baseline for %s", result.operation)

    # Specific throughput benchmarks

    async def benchmark_health_check_throughput(
        self,
        duration: int = 60,
        max_concurrent: int = 50
    ) -> ThroughputResult:
        """Benchmark health check endpoint throughput."""

        async def health_check_request(client: httpx.AsyncClient):
            return await client.get(f"{self.base_url}/health")

        return await self.benchmark_throughput(
            "health_check_throughput",
            health_check_request,
            duration,
            max_concurrent
        )

    async def benchmark_task_listing_throughput(
        self,
        duration: int = 60,
        max_concurrent: int = 30
    ) -> ThroughputResult:
        """Benchmark task listing endpoint throughput."""

        async def task_listing_request(client: httpx.AsyncClient):
            return await client.get(f"{self.base_url}/api/v1/tasks?limit=10")

        return await self.benchmark_throughput(
            "task_listing_throughput",
            task_listing_request,
            duration,
            max_concurrent
        )

    async def benchmark_task_creation_throughput(
        self,
        duration: int = 60,
        max_concurrent: int = 20
    ) -> ThroughputResult:
        """Benchmark task creation throughput."""

        async def task_creation_request(client: httpx.AsyncClient):
            task_data = {
                "name": f"throughput_test_{int(time.time())}_{id(client)}",
                "type": "throughput_test",
                "description": "Throughput benchmark task",
                "priority": "low"
            }
            return await client.post(f"{self.base_url}/api/v1/tasks", json=task_data)

        return await self.benchmark_throughput(
            "task_creation_throughput",
            task_creation_request,
            duration,
            max_concurrent
        )

    async def benchmark_metrics_throughput(
        self,
        duration: int = 60,
        max_concurrent: int = 40
    ) -> ThroughputResult:
        """Benchmark metrics endpoint throughput."""

        async def metrics_request(client: httpx.AsyncClient):
            return await client.get(f"{self.base_url}/api/v1/metrics")

        return await self.benchmark_throughput(
            "metrics_throughput",
            metrics_request,
            duration,
            max_concurrent
        )

    async def benchmark_mixed_workload_throughput(
        self,
        duration: int = 120,
        max_concurrent: int = 50
    ) -> ThroughputResult:
        """Benchmark mixed workload throughput."""

        endpoints = [
            (f"{self.base_url}/health", "GET", None, 0.4),  # 40% health checks
            (f"{self.base_url}/api/v1/tasks?limit=5", "GET", None, 0.3),  # 30% task listing
            (f"{self.base_url}/api/v1/metrics", "GET", None, 0.2),  # 20% metrics
            (f"{self.base_url}/api/v1/tasks", "POST", {"name": "mixed_test", "type": "test"}, 0.1),  # 10% task creation
        ]

        async def mixed_workload_request(client: httpx.AsyncClient):
            # Weighted random selection
            import random
            rand = random.random()
            cumulative = 0

            for url, method, data, weight in endpoints:
                cumulative += weight
                if rand <= cumulative:
                    if method == "GET":
                        return await client.get(url)
                    else:
                        return await client.post(url, json=data)

            # Fallback to health check
            return await client.get(f"{self.base_url}/health")

        return await self.benchmark_throughput(
            "mixed_workload_throughput",
            mixed_workload_request,
            duration,
            max_concurrent
        )

    async def run_comprehensive_throughput_benchmark(
        self,
        update_baselines: bool = False
    ) -> Dict[str, ThroughputResult]:
        """Run comprehensive throughput benchmarks."""

        self.logger.info("Starting comprehensive throughput benchmark suite")
        start_time = time.time()

        results = {}

        # Define throughput benchmarks
        benchmarks = [
            ("health_check", self.benchmark_health_check_throughput, 30, 50),
            ("task_listing", self.benchmark_task_listing_throughput, 30, 30),
            ("metrics", self.benchmark_metrics_throughput, 30, 40),
            ("task_creation", self.benchmark_task_creation_throughput, 30, 20),
            ("mixed_workload", self.benchmark_mixed_workload_throughput, 60, 50),
        ]

        for operation_name, benchmark_func, duration, max_concurrent in benchmarks:
            try:
                self.logger.info("Running throughput benchmark: %s", operation_name)
                result = await benchmark_func(duration, max_concurrent)
                results[operation_name] = result

                # Small delay between benchmarks
                await asyncio.sleep(5.0)

            except Exception as e:
                self.logger.error("Throughput benchmark %s failed: %s", operation_name, e)

        total_time = time.time() - start_time
        self.logger.info(
            "Completed comprehensive throughput benchmark in %.1f seconds",
            total_time
        )

        return results


# Pytest test functions

@pytest.mark.asyncio
async def test_throughput_health_check():
    """Test health check throughput benchmark."""
    benchmarker = ThroughputBenchmarker()
    result = await benchmarker.benchmark_health_check_throughput(duration=10, max_concurrent=10)

    assert result.total_requests_completed > 0, "No requests completed"
    assert result.average_rps > 0, "No throughput measured"
    assert result.success_rate >= 0.9, f"Low success rate: {result.success_rate:.2%}"
    assert not result.capacity_regression, "Throughput regression detected"

@pytest.mark.asyncio
async def test_throughput_task_listing():
    """Test task listing throughput benchmark."""
    benchmarker = ThroughputBenchmarker()
    result = await benchmarker.benchmark_task_listing_throughput(duration=10, max_concurrent=5)

    assert result.total_requests_completed > 0, "No requests completed"
    assert result.average_rps > 0, "No throughput measured"
    assert result.success_rate >= 0.8, f"Low success rate: {result.success_rate:.2%}"

@pytest.mark.asyncio
@pytest.mark.slow
async def test_comprehensive_throughput_benchmark():
    """Test comprehensive throughput benchmark suite."""
    benchmarker = ThroughputBenchmarker()
    results = await benchmarker.run_comprehensive_throughput_benchmark()

    assert len(results) >= 3, "Insufficient benchmarks completed"

    for operation, result in results.items():
        assert result.total_requests_completed > 0, f"No requests completed for {operation}"
        assert result.average_rps > 0, f"No throughput measured for {operation}"


if __name__ == "__main__":
    """Run throughput benchmarks directly."""
    import asyncio

    async def main():
        benchmarker = ThroughputBenchmarker()

        print("Running throughput benchmarks...")

        # Run individual benchmarks
        print("\n=== Health Check Throughput ===")
        result = await benchmarker.benchmark_health_check_throughput(duration=15, max_concurrent=20)
        print(f"Average RPS: {result.average_rps:.1f}")
        print(f"Peak RPS: {result.peak_rps:.1f}")
        print(f"Success Rate: {result.success_rate:.2%}")
        print(f"P95 Response Time: {result.p95_response_time_ms:.1f}ms")

        print("\n=== Task Creation Throughput ===")
        result = await benchmarker.benchmark_task_creation_throughput(duration=15, max_concurrent=10)
        print(f"Average RPS: {result.average_rps:.1f}")
        print(f"Peak RPS: {result.peak_rps:.1f}")
        print(f"Success Rate: {result.success_rate:.2%}")

    asyncio.run(main())