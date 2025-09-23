"""Latency Benchmarking Suite for Nova Forge.

This module provides comprehensive latency benchmarking with baseline
comparisons and regression detection for Nova Forge components.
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
import pytest_benchmark
from faker import Faker

from backend.forge_orchestrator.profiling import ProfilerSuite, ProfilingSnapshot


@dataclass
class LatencyBaseline:
    """Baseline latency measurements for comparison."""

    operation: str
    timestamp: datetime
    mean_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    min_latency_ms: float
    max_latency_ms: float
    sample_size: int
    environment: str = "test"
    version: str = "unknown"
    conditions: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LatencyMeasurement:
    """Single latency measurement result."""

    operation: str
    timestamp: datetime
    latency_ms: float
    success: bool
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LatencyBenchmarkResult:
    """Results of a latency benchmark run."""

    benchmark_id: str
    operation: str
    start_time: datetime
    end_time: datetime
    measurements: List[LatencyMeasurement]

    # Statistical metrics
    mean_latency_ms: float = 0.0
    median_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    p99_latency_ms: float = 0.0
    min_latency_ms: float = 0.0
    max_latency_ms: float = 0.0
    std_deviation_ms: float = 0.0

    # Comparison metrics
    baseline: Optional[LatencyBaseline] = None
    regression_detected: bool = False
    improvement_detected: bool = False
    performance_delta_percent: float = 0.0

    # Quality metrics
    success_rate: float = 1.0
    sample_size: int = 0
    confidence_interval_95: Tuple[float, float] = (0.0, 0.0)


class LatencyBenchmarker:
    """Comprehensive latency benchmarking framework."""

    def __init__(
        self,
        base_url: str = "http://localhost:8100",
        baseline_file: Optional[Path] = None,
        logger: Optional[logging.Logger] = None
    ):
        """Initialize latency benchmarker."""
        self.base_url = base_url.rstrip("/")
        self.baseline_file = baseline_file or Path("latency_baselines.json")
        self.logger = logger or logging.getLogger("nova_forge.latency_benchmark")
        self.profiler = ProfilerSuite()
        self.fake = Faker()

        # Load existing baselines
        self.baselines: Dict[str, LatencyBaseline] = self._load_baselines()

    def _load_baselines(self) -> Dict[str, LatencyBaseline]:
        """Load baseline measurements from file."""
        baselines = {}

        if self.baseline_file.exists():
            try:
                with open(self.baseline_file, 'r') as f:
                    data = json.load(f)

                for operation, baseline_data in data.items():
                    baselines[operation] = LatencyBaseline(
                        operation=baseline_data["operation"],
                        timestamp=datetime.fromisoformat(baseline_data["timestamp"]),
                        mean_latency_ms=baseline_data["mean_latency_ms"],
                        p50_latency_ms=baseline_data["p50_latency_ms"],
                        p95_latency_ms=baseline_data["p95_latency_ms"],
                        p99_latency_ms=baseline_data["p99_latency_ms"],
                        min_latency_ms=baseline_data["min_latency_ms"],
                        max_latency_ms=baseline_data["max_latency_ms"],
                        sample_size=baseline_data["sample_size"],
                        environment=baseline_data.get("environment", "test"),
                        version=baseline_data.get("version", "unknown"),
                        conditions=baseline_data.get("conditions", {})
                    )

                self.logger.info("Loaded %d baseline measurements", len(baselines))

            except Exception as e:
                self.logger.warning("Failed to load baselines: %s", e)

        return baselines

    def _save_baselines(self) -> None:
        """Save baseline measurements to file."""
        try:
            data = {}
            for operation, baseline in self.baselines.items():
                data[operation] = {
                    "operation": baseline.operation,
                    "timestamp": baseline.timestamp.isoformat(),
                    "mean_latency_ms": baseline.mean_latency_ms,
                    "p50_latency_ms": baseline.p50_latency_ms,
                    "p95_latency_ms": baseline.p95_latency_ms,
                    "p99_latency_ms": baseline.p99_latency_ms,
                    "min_latency_ms": baseline.min_latency_ms,
                    "max_latency_ms": baseline.max_latency_ms,
                    "sample_size": baseline.sample_size,
                    "environment": baseline.environment,
                    "version": baseline.version,
                    "conditions": baseline.conditions
                }

            with open(self.baseline_file, 'w') as f:
                json.dump(data, f, indent=2)

            self.logger.info("Saved %d baseline measurements", len(data))

        except Exception as e:
            self.logger.error("Failed to save baselines: %s", e)

    async def benchmark_operation(
        self,
        operation_name: str,
        operation_func: Callable,
        iterations: int = 100,
        warmup_iterations: int = 10,
        update_baseline: bool = False
    ) -> LatencyBenchmarkResult:
        """Benchmark a specific operation with multiple iterations."""

        benchmark_id = str(uuid4())
        start_time = datetime.now(timezone.utc)
        measurements = []

        self.logger.info(
            "Starting latency benchmark: %s (%d iterations + %d warmup)",
            operation_name, iterations, warmup_iterations
        )

        # Warmup iterations (not counted in results)
        for i in range(warmup_iterations):
            try:
                await operation_func()
            except Exception as e:
                self.logger.warning("Warmup iteration %d failed: %s", i, e)

        # Actual benchmark iterations
        for i in range(iterations):
            measurement_start = time.perf_counter()
            timestamp = datetime.now(timezone.utc)
            success = True
            error = None

            try:
                result = await operation_func()
                metadata = {"iteration": i}
                if isinstance(result, dict):
                    metadata.update(result)

            except Exception as e:
                success = False
                error = str(e)
                metadata = {"iteration": i, "error_type": type(e).__name__}

            latency_ms = (time.perf_counter() - measurement_start) * 1000

            measurement = LatencyMeasurement(
                operation=operation_name,
                timestamp=timestamp,
                latency_ms=latency_ms,
                success=success,
                error=error,
                metadata=metadata
            )
            measurements.append(measurement)

        end_time = datetime.now(timezone.utc)

        # Analyze results
        result = self._analyze_latency_results(
            benchmark_id, operation_name, start_time, end_time, measurements
        )

        # Compare with baseline
        if operation_name in self.baselines:
            result.baseline = self.baselines[operation_name]
            self._detect_regression(result)

        # Update baseline if requested
        if update_baseline and result.success_rate >= 0.95:
            self._update_baseline(result)

        self.logger.info(
            "Benchmark completed: %s - Mean: %.1fms, P95: %.1fms, Success: %.1f%%",
            operation_name, result.mean_latency_ms, result.p95_latency_ms,
            result.success_rate * 100
        )

        return result

    def _analyze_latency_results(
        self,
        benchmark_id: str,
        operation_name: str,
        start_time: datetime,
        end_time: datetime,
        measurements: List[LatencyMeasurement]
    ) -> LatencyBenchmarkResult:
        """Analyze latency measurement results."""

        result = LatencyBenchmarkResult(
            benchmark_id=benchmark_id,
            operation=operation_name,
            start_time=start_time,
            end_time=end_time,
            measurements=measurements
        )

        # Filter successful measurements for statistics
        successful_measurements = [m for m in measurements if m.success]
        result.success_rate = len(successful_measurements) / len(measurements)
        result.sample_size = len(successful_measurements)

        if successful_measurements:
            latencies = [m.latency_ms for m in successful_measurements]

            result.mean_latency_ms = statistics.mean(latencies)
            result.median_latency_ms = statistics.median(latencies)
            result.min_latency_ms = min(latencies)
            result.max_latency_ms = max(latencies)
            result.std_deviation_ms = statistics.stdev(latencies) if len(latencies) > 1 else 0.0

            # Calculate percentiles
            sorted_latencies = sorted(latencies)
            result.p95_latency_ms = sorted_latencies[int(0.95 * len(sorted_latencies))]
            result.p99_latency_ms = sorted_latencies[int(0.99 * len(sorted_latencies))]

            # Calculate 95% confidence interval for mean
            if len(latencies) > 1:
                se = result.std_deviation_ms / (len(latencies) ** 0.5)
                margin = 1.96 * se  # 95% confidence
                result.confidence_interval_95 = (
                    result.mean_latency_ms - margin,
                    result.mean_latency_ms + margin
                )

        return result

    def _detect_regression(self, result: LatencyBenchmarkResult) -> None:
        """Detect performance regression compared to baseline."""
        if not result.baseline or result.sample_size == 0:
            return

        baseline = result.baseline

        # Calculate performance delta
        mean_delta = ((result.mean_latency_ms - baseline.mean_latency_ms) /
                     baseline.mean_latency_ms * 100)
        p95_delta = ((result.p95_latency_ms - baseline.p95_latency_ms) /
                    baseline.p95_latency_ms * 100)

        result.performance_delta_percent = mean_delta

        # Regression thresholds
        regression_threshold = 15.0  # 15% increase
        improvement_threshold = -10.0  # 10% decrease

        if mean_delta > regression_threshold or p95_delta > regression_threshold:
            result.regression_detected = True
            self.logger.warning(
                "Performance regression detected for %s: Mean +%.1f%%, P95 +%.1f%%",
                result.operation, mean_delta, p95_delta
            )
        elif mean_delta < improvement_threshold:
            result.improvement_detected = True
            self.logger.info(
                "Performance improvement detected for %s: Mean %.1f%%",
                result.operation, mean_delta
            )

    def _update_baseline(self, result: LatencyBenchmarkResult) -> None:
        """Update baseline with new measurements."""
        baseline = LatencyBaseline(
            operation=result.operation,
            timestamp=result.end_time,
            mean_latency_ms=result.mean_latency_ms,
            p50_latency_ms=result.median_latency_ms,
            p95_latency_ms=result.p95_latency_ms,
            p99_latency_ms=result.p99_latency_ms,
            min_latency_ms=result.min_latency_ms,
            max_latency_ms=result.max_latency_ms,
            sample_size=result.sample_size
        )

        self.baselines[result.operation] = baseline
        self._save_baselines()

        self.logger.info("Updated baseline for %s", result.operation)

    # Specific benchmark operations

    async def benchmark_health_check(self, iterations: int = 100) -> LatencyBenchmarkResult:
        """Benchmark health check endpoint latency."""

        async def health_check_operation():
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self.base_url}/health")
                return {"status_code": response.status_code}

        return await self.benchmark_operation(
            "health_check", health_check_operation, iterations
        )

    async def benchmark_task_creation(self, iterations: int = 50) -> LatencyBenchmarkResult:
        """Benchmark task creation latency."""

        async def task_creation_operation():
            task_data = {
                "name": f"benchmark_task_{int(time.time())}",
                "type": "benchmark",
                "description": self.fake.sentence(),
                "priority": "medium"
            }

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/api/v1/tasks",
                    json=task_data
                )
                return {
                    "status_code": response.status_code,
                    "response_size": len(response.content)
                }

        return await self.benchmark_operation(
            "task_creation", task_creation_operation, iterations
        )

    async def benchmark_workflow_creation(self, iterations: int = 30) -> LatencyBenchmarkResult:
        """Benchmark workflow creation latency."""

        async def workflow_creation_operation():
            workflow_data = {
                "name": f"benchmark_workflow_{int(time.time())}",
                "description": self.fake.sentence(),
                "steps": [
                    {"name": "step1", "type": "process"},
                    {"name": "step2", "type": "validate"},
                    {"name": "step3", "type": "store"}
                ]
            }

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/api/v1/workflows",
                    json=workflow_data
                )
                return {
                    "status_code": response.status_code,
                    "response_size": len(response.content)
                }

        return await self.benchmark_operation(
            "workflow_creation", workflow_creation_operation, iterations
        )

    async def benchmark_agent_connection(self, iterations: int = 20) -> LatencyBenchmarkResult:
        """Benchmark agent connection establishment latency."""

        async def agent_connection_operation():
            agent_data = {
                "name": f"benchmark_agent_{int(time.time())}",
                "type": "claude",
                "config": {"timeout": 30}
            }

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/api/v1/agents",
                    json=agent_data
                )
                return {
                    "status_code": response.status_code,
                    "agent_type": agent_data["type"]
                }

        return await self.benchmark_operation(
            "agent_connection", agent_connection_operation, iterations
        )

    async def benchmark_system_metrics(self, iterations: int = 100) -> LatencyBenchmarkResult:
        """Benchmark system metrics retrieval latency."""

        async def metrics_operation():
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self.base_url}/api/v1/metrics")
                return {
                    "status_code": response.status_code,
                    "metrics_count": len(response.json()) if response.status_code == 200 else 0
                }

        return await self.benchmark_operation(
            "system_metrics", metrics_operation, iterations
        )

    async def benchmark_database_query(self, iterations: int = 50) -> LatencyBenchmarkResult:
        """Benchmark database query latency through API."""

        async def database_query_operation():
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self.base_url}/api/v1/tasks?limit=10")
                return {
                    "status_code": response.status_code,
                    "result_count": len(response.json()) if response.status_code == 200 else 0
                }

        return await self.benchmark_operation(
            "database_query", database_query_operation, iterations
        )

    async def run_comprehensive_latency_benchmark(
        self,
        update_baselines: bool = False
    ) -> Dict[str, LatencyBenchmarkResult]:
        """Run comprehensive latency benchmarks for all operations."""

        self.logger.info("Starting comprehensive latency benchmark suite")
        start_time = time.time()

        results = {}

        # Define benchmark operations
        benchmarks = [
            ("health_check", self.benchmark_health_check, 100),
            ("task_creation", self.benchmark_task_creation, 50),
            ("workflow_creation", self.benchmark_workflow_creation, 30),
            ("agent_connection", self.benchmark_agent_connection, 20),
            ("system_metrics", self.benchmark_system_metrics, 100),
            ("database_query", self.benchmark_database_query, 50),
        ]

        for operation_name, benchmark_func, iterations in benchmarks:
            try:
                self.logger.info("Running benchmark: %s", operation_name)
                result = await benchmark_func(iterations)
                results[operation_name] = result

                # Small delay between benchmarks
                await asyncio.sleep(1.0)

            except Exception as e:
                self.logger.error("Benchmark %s failed: %s", operation_name, e)

        total_time = time.time() - start_time
        self.logger.info(
            "Completed comprehensive latency benchmark in %.1f seconds",
            total_time
        )

        return results


# Pytest benchmark integration

@pytest.mark.benchmark
@pytest.mark.asyncio
async def test_benchmark_health_check(benchmark):
    """Pytest benchmark for health check latency."""
    benchmarker = LatencyBenchmarker()

    async def health_check():
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{benchmarker.base_url}/health")
            return response.status_code

    result = benchmark(asyncio.run, health_check())
    assert result == 200

@pytest.mark.benchmark
@pytest.mark.asyncio
async def test_benchmark_task_creation(benchmark):
    """Pytest benchmark for task creation latency."""
    benchmarker = LatencyBenchmarker()

    async def create_task():
        task_data = {
            "name": f"test_task_{int(time.time())}",
            "type": "test",
            "description": "Benchmark test task"
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{benchmarker.base_url}/api/v1/tasks",
                json=task_data
            )
            return response.status_code

    result = benchmark(asyncio.run, create_task())
    assert result < 400

# Standalone test functions

@pytest.mark.asyncio
async def test_latency_benchmark_health_check():
    """Test health check latency benchmark."""
    benchmarker = LatencyBenchmarker()
    result = await benchmarker.benchmark_health_check(iterations=10)

    assert result.sample_size > 0, "No successful measurements"
    assert result.mean_latency_ms > 0, "Invalid latency measurement"
    assert result.success_rate >= 0.8, "Too many failed requests"
    assert not result.regression_detected, "Performance regression detected"

@pytest.mark.asyncio
async def test_latency_benchmark_task_creation():
    """Test task creation latency benchmark."""
    benchmarker = LatencyBenchmarker()
    result = await benchmarker.benchmark_task_creation(iterations=5)

    assert result.sample_size > 0, "No successful measurements"
    assert result.mean_latency_ms > 0, "Invalid latency measurement"
    assert result.p95_latency_ms <= 5000, "P95 latency too high (>5s)"

@pytest.mark.asyncio
@pytest.mark.slow
async def test_comprehensive_latency_benchmark():
    """Test comprehensive latency benchmark suite."""
    benchmarker = LatencyBenchmarker()
    results = await benchmarker.run_comprehensive_latency_benchmark()

    assert len(results) >= 3, "Insufficient benchmark operations completed"

    for operation, result in results.items():
        assert result.sample_size > 0, f"No measurements for {operation}"
        assert result.success_rate >= 0.5, f"Low success rate for {operation}"


if __name__ == "__main__":
    """Run latency benchmarks directly."""
    import asyncio

    async def main():
        benchmarker = LatencyBenchmarker()

        print("Running latency benchmarks...")

        # Run individual benchmarks
        print("\n=== Health Check Latency ===")
        result = await benchmarker.benchmark_health_check(iterations=20)
        print(f"Mean: {result.mean_latency_ms:.1f}ms")
        print(f"P95: {result.p95_latency_ms:.1f}ms")
        print(f"Success Rate: {result.success_rate:.2%}")

        print("\n=== Task Creation Latency ===")
        result = await benchmarker.benchmark_task_creation(iterations=10)
        print(f"Mean: {result.mean_latency_ms:.1f}ms")
        print(f"P95: {result.p95_latency_ms:.1f}ms")
        print(f"Success Rate: {result.success_rate:.2%}")

        # Run comprehensive benchmark
        print("\n=== Comprehensive Benchmark ===")
        all_results = await benchmarker.run_comprehensive_latency_benchmark()

        for operation, result in all_results.items():
            print(f"{operation}: {result.mean_latency_ms:.1f}ms mean, {result.p95_latency_ms:.1f}ms P95")

    asyncio.run(main())