"""
Performance Testing Framework with Regression Detection for Nova Forge.

This module provides comprehensive performance testing capabilities including
load testing, stress testing, benchmark testing with baseline comparison
and regression detection.
"""

import asyncio
import json
import logging
import time
import statistics
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable, Union
from concurrent.futures import ThreadPoolExecutor, as_completed

import aiohttp
import aiofiles
import psutil
import numpy as np
from pydantic import BaseModel


class TestType(Enum):
    """Performance test types."""
    LOAD = "load"           # Normal expected load
    STRESS = "stress"       # Beyond normal capacity
    SPIKE = "spike"         # Sudden load increases
    VOLUME = "volume"       # Large amounts of data
    ENDURANCE = "endurance" # Extended periods
    BASELINE = "baseline"   # Baseline measurements


class MetricType(Enum):
    """Performance metric types."""
    RESPONSE_TIME = "response_time"
    THROUGHPUT = "throughput"
    ERROR_RATE = "error_rate"
    CPU_USAGE = "cpu_usage"
    MEMORY_USAGE = "memory_usage"
    DISK_IO = "disk_io"
    NETWORK_IO = "network_io"
    CONCURRENT_USERS = "concurrent_users"


@dataclass
class PerformanceMetric:
    """Individual performance metric."""
    name: str
    value: float
    unit: str
    timestamp: datetime
    tags: Dict[str, str] = None

    def __post_init__(self):
        if self.tags is None:
            self.tags = {}


@dataclass
class TestParameters:
    """Performance test parameters."""
    test_name: str
    test_type: TestType
    duration: int  # seconds
    concurrent_users: int
    requests_per_second: int = 0
    ramp_up_time: int = 0  # seconds
    ramp_down_time: int = 0  # seconds
    target_url: str = ""
    payload_data: Dict[str, Any] = None
    headers: Dict[str, str] = None
    timeout: int = 30
    think_time: float = 0.0  # seconds between requests

    def __post_init__(self):
        if self.payload_data is None:
            self.payload_data = {}
        if self.headers is None:
            self.headers = {}


@dataclass
class PerformanceResult:
    """Performance test result."""
    test_name: str
    test_type: TestType
    parameters: TestParameters
    start_time: datetime
    end_time: datetime
    duration: float
    metrics: Dict[str, List[PerformanceMetric]]
    statistics: Dict[str, Any]
    status: str  # "completed", "failed", "timeout"
    error_message: Optional[str] = None
    artifacts: List[str] = None

    def __post_init__(self):
        if self.artifacts is None:
            self.artifacts = []

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'test_name': self.test_name,
            'test_type': self.test_type.value,
            'parameters': asdict(self.parameters),
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat(),
            'duration': self.duration,
            'metrics': {
                metric_type: [
                    {
                        'name': m.name,
                        'value': m.value,
                        'unit': m.unit,
                        'timestamp': m.timestamp.isoformat(),
                        'tags': m.tags
                    }
                    for m in metrics_list
                ]
                for metric_type, metrics_list in self.metrics.items()
            },
            'statistics': self.statistics,
            'status': self.status,
            'error_message': self.error_message,
            'artifacts': self.artifacts
        }


class PerformanceBaseline:
    """Performance baseline for regression detection."""

    def __init__(self, baseline_file: Path):
        self.baseline_file = baseline_file
        self.baselines: Dict[str, Dict[str, float]] = {}
        self.load_baselines()

    def load_baselines(self):
        """Load baseline data from file."""
        if self.baseline_file.exists():
            with open(self.baseline_file, 'r') as f:
                self.baselines = json.load(f)

    def save_baselines(self):
        """Save baseline data to file."""
        self.baseline_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.baseline_file, 'w') as f:
            json.dump(self.baselines, f, indent=2)

    def update_baseline(self, test_name: str, metrics: Dict[str, float]):
        """Update baseline for a test."""
        self.baselines[test_name] = metrics
        self.save_baselines()

    def get_baseline(self, test_name: str) -> Optional[Dict[str, float]]:
        """Get baseline for a test."""
        return self.baselines.get(test_name)

    def compare_to_baseline(self, test_name: str, current_metrics: Dict[str, float]) -> Dict[str, float]:
        """Compare current metrics to baseline and return regression percentages."""
        baseline = self.get_baseline(test_name)
        if not baseline:
            return {}

        regressions = {}
        for metric_name, current_value in current_metrics.items():
            if metric_name in baseline:
                baseline_value = baseline[metric_name]
                if baseline_value > 0:
                    # Calculate percentage change
                    # For metrics where lower is better (response time, error rate)
                    if metric_name in ['response_time', 'error_rate']:
                        regression = (current_value - baseline_value) / baseline_value
                    else:
                        # For metrics where higher is better (throughput)
                        regression = (baseline_value - current_value) / baseline_value

                    regressions[metric_name] = regression * 100  # Convert to percentage

        return regressions


class SystemMonitor:
    """Monitor system resources during performance tests."""

    def __init__(self, interval: float = 1.0):
        self.interval = interval
        self.monitoring = False
        self.metrics: List[PerformanceMetric] = []

    async def start_monitoring(self):
        """Start monitoring system resources."""
        self.monitoring = True
        self.metrics = []

        while self.monitoring:
            timestamp = datetime.now(timezone.utc)

            # CPU metrics
            cpu_percent = psutil.cpu_percent(interval=None)
            self.metrics.append(PerformanceMetric(
                name="cpu_usage",
                value=cpu_percent,
                unit="percent",
                timestamp=timestamp
            ))

            # Memory metrics
            memory = psutil.virtual_memory()
            self.metrics.append(PerformanceMetric(
                name="memory_usage",
                value=memory.percent,
                unit="percent",
                timestamp=timestamp
            ))

            self.metrics.append(PerformanceMetric(
                name="memory_used",
                value=memory.used / (1024 * 1024),  # MB
                unit="MB",
                timestamp=timestamp
            ))

            # Disk I/O metrics
            disk_io = psutil.disk_io_counters()
            if disk_io:
                self.metrics.append(PerformanceMetric(
                    name="disk_read_mb",
                    value=disk_io.read_bytes / (1024 * 1024),
                    unit="MB",
                    timestamp=timestamp
                ))

                self.metrics.append(PerformanceMetric(
                    name="disk_write_mb",
                    value=disk_io.write_bytes / (1024 * 1024),
                    unit="MB",
                    timestamp=timestamp
                ))

            # Network I/O metrics
            network_io = psutil.net_io_counters()
            if network_io:
                self.metrics.append(PerformanceMetric(
                    name="network_sent_mb",
                    value=network_io.bytes_sent / (1024 * 1024),
                    unit="MB",
                    timestamp=timestamp
                ))

                self.metrics.append(PerformanceMetric(
                    name="network_recv_mb",
                    value=network_io.bytes_recv / (1024 * 1024),
                    unit="MB",
                    timestamp=timestamp
                ))

            await asyncio.sleep(self.interval)

    def stop_monitoring(self):
        """Stop monitoring system resources."""
        self.monitoring = False

    def get_metrics(self) -> List[PerformanceMetric]:
        """Get collected metrics."""
        return self.metrics.copy()


class LoadGenerator:
    """Generate load for performance testing."""

    def __init__(self, parameters: TestParameters):
        self.parameters = parameters
        self.session: Optional[aiohttp.ClientSession] = None
        self.request_metrics: List[PerformanceMetric] = []
        self.error_count = 0
        self.success_count = 0

    async def __aenter__(self):
        """Async context manager entry."""
        timeout = aiohttp.ClientTimeout(total=self.parameters.timeout)
        self.session = aiohttp.ClientSession(
            timeout=timeout,
            headers=self.parameters.headers
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.close()

    async def generate_load(self) -> List[PerformanceMetric]:
        """Generate load according to test parameters."""
        self.request_metrics = []
        self.error_count = 0
        self.success_count = 0

        if self.parameters.test_type == TestType.LOAD:
            await self._run_load_test()
        elif self.parameters.test_type == TestType.STRESS:
            await self._run_stress_test()
        elif self.parameters.test_type == TestType.SPIKE:
            await self._run_spike_test()
        elif self.parameters.test_type == TestType.ENDURANCE:
            await self._run_endurance_test()
        else:
            await self._run_load_test()  # Default to load test

        return self.request_metrics

    async def _run_load_test(self):
        """Run a standard load test."""
        concurrent_tasks = []

        # Create concurrent user tasks
        for user_id in range(self.parameters.concurrent_users):
            task = asyncio.create_task(
                self._simulate_user(user_id, self.parameters.duration)
            )
            concurrent_tasks.append(task)

            # Stagger user startup if ramp-up time is specified
            if self.parameters.ramp_up_time > 0:
                delay = self.parameters.ramp_up_time / self.parameters.concurrent_users
                await asyncio.sleep(delay)

        # Wait for all users to complete
        await asyncio.gather(*concurrent_tasks, return_exceptions=True)

    async def _run_stress_test(self):
        """Run a stress test with increasing load."""
        # Start with base load and gradually increase
        base_users = self.parameters.concurrent_users
        max_users = base_users * 3  # 3x normal load

        current_users = base_users
        step_duration = self.parameters.duration // 5  # 5 steps

        for step in range(5):
            logging.info(f"Stress test step {step + 1}: {current_users} users")

            tasks = []
            for user_id in range(current_users):
                task = asyncio.create_task(
                    self._simulate_user(user_id, step_duration)
                )
                tasks.append(task)

            await asyncio.gather(*tasks, return_exceptions=True)
            current_users = min(max_users, int(current_users * 1.3))

    async def _run_spike_test(self):
        """Run a spike test with sudden load increases."""
        # Normal load for 1/3 of duration
        normal_duration = self.parameters.duration // 3
        spike_duration = self.parameters.duration // 3
        recovery_duration = self.parameters.duration - normal_duration - spike_duration

        # Normal load phase
        await self._run_phase("normal", self.parameters.concurrent_users, normal_duration)

        # Spike phase (5x normal load)
        spike_users = self.parameters.concurrent_users * 5
        await self._run_phase("spike", spike_users, spike_duration)

        # Recovery phase
        await self._run_phase("recovery", self.parameters.concurrent_users, recovery_duration)

    async def _run_endurance_test(self):
        """Run an endurance test for extended duration."""
        # Similar to load test but with resource monitoring
        await self._run_load_test()

    async def _run_phase(self, phase_name: str, user_count: int, duration: int):
        """Run a test phase with specified parameters."""
        logging.info(f"Starting {phase_name} phase: {user_count} users for {duration}s")

        tasks = []
        for user_id in range(user_count):
            task = asyncio.create_task(
                self._simulate_user(user_id, duration, phase_name)
            )
            tasks.append(task)

        await asyncio.gather(*tasks, return_exceptions=True)

    async def _simulate_user(self, user_id: int, duration: int, phase: str = "default"):
        """Simulate a single user's behavior."""
        end_time = time.time() + duration

        while time.time() < end_time:
            try:
                await self._make_request(user_id, phase)

                # Think time between requests
                if self.parameters.think_time > 0:
                    await asyncio.sleep(self.parameters.think_time)

            except Exception as e:
                logging.error(f"User {user_id} request error: {str(e)}")
                self.error_count += 1

    async def _make_request(self, user_id: int, phase: str = "default"):
        """Make a single HTTP request and record metrics."""
        start_time = time.perf_counter()
        timestamp = datetime.now(timezone.utc)

        try:
            if self.parameters.payload_data:
                async with self.session.post(
                    self.parameters.target_url,
                    json=self.parameters.payload_data
                ) as response:
                    response_text = await response.text()
                    status_code = response.status
            else:
                async with self.session.get(self.parameters.target_url) as response:
                    response_text = await response.text()
                    status_code = response.status

            response_time = (time.perf_counter() - start_time) * 1000  # ms

            # Record response time metric
            self.request_metrics.append(PerformanceMetric(
                name="response_time",
                value=response_time,
                unit="ms",
                timestamp=timestamp,
                tags={
                    "user_id": str(user_id),
                    "phase": phase,
                    "status_code": str(status_code)
                }
            ))

            if 200 <= status_code < 400:
                self.success_count += 1
            else:
                self.error_count += 1

        except Exception as e:
            response_time = (time.perf_counter() - start_time) * 1000
            self.error_count += 1

            # Record error metric
            self.request_metrics.append(PerformanceMetric(
                name="response_time",
                value=response_time,
                unit="ms",
                timestamp=timestamp,
                tags={
                    "user_id": str(user_id),
                    "phase": phase,
                    "error": str(e)
                }
            ))

            raise


class PerformanceTestFramework:
    """Main performance testing framework."""

    def __init__(self, results_dir: Path = Path("performance_results")):
        self.results_dir = results_dir
        self.results_dir.mkdir(exist_ok=True)

        self.baseline = PerformanceBaseline(results_dir / "baselines.json")
        self.regression_threshold = 0.15  # 15% regression threshold

    async def run_test(self, parameters: TestParameters) -> PerformanceResult:
        """Run a performance test."""
        logging.info(f"Starting performance test: {parameters.test_name}")

        start_time = datetime.now(timezone.utc)
        status = "completed"
        error_message = None
        all_metrics = {}

        try:
            # Start system monitoring
            monitor = SystemMonitor(interval=1.0)
            monitor_task = asyncio.create_task(monitor.start_monitoring())

            # Generate load
            async with LoadGenerator(parameters) as generator:
                request_metrics = await generator.generate_load()

            # Stop monitoring
            monitor.stop_monitoring()
            await asyncio.sleep(0.1)  # Allow monitor to finish current cycle
            try:
                monitor_task.cancel()
                await monitor_task
            except asyncio.CancelledError:
                pass

            system_metrics = monitor.get_metrics()

            # Organize metrics by type
            all_metrics = self._organize_metrics(request_metrics, system_metrics)

            # Calculate statistics
            statistics = self._calculate_statistics(all_metrics, generator)

        except Exception as e:
            status = "failed"
            error_message = str(e)
            statistics = {}
            logging.error(f"Performance test failed: {str(e)}")

        end_time = datetime.now(timezone.utc)
        duration = (end_time - start_time).total_seconds()

        result = PerformanceResult(
            test_name=parameters.test_name,
            test_type=parameters.test_type,
            parameters=parameters,
            start_time=start_time,
            end_time=end_time,
            duration=duration,
            metrics=all_metrics,
            statistics=statistics,
            status=status,
            error_message=error_message
        )

        # Save results
        await self._save_result(result)

        # Check for regressions if this is not a baseline test
        if parameters.test_type != TestType.BASELINE and status == "completed":
            await self._check_regressions(result)

        return result

    def _organize_metrics(self, request_metrics: List[PerformanceMetric],
                         system_metrics: List[PerformanceMetric]) -> Dict[str, List[PerformanceMetric]]:
        """Organize metrics by type."""
        organized = {}

        for metric in request_metrics + system_metrics:
            if metric.name not in organized:
                organized[metric.name] = []
            organized[metric.name].append(metric)

        return organized

    def _calculate_statistics(self, metrics: Dict[str, List[PerformanceMetric]],
                            generator: LoadGenerator) -> Dict[str, Any]:
        """Calculate performance statistics."""
        stats = {}

        # Response time statistics
        if "response_time" in metrics:
            response_times = [m.value for m in metrics["response_time"]]
            if response_times:
                stats["response_time"] = {
                    "count": len(response_times),
                    "mean": statistics.mean(response_times),
                    "median": statistics.median(response_times),
                    "min": min(response_times),
                    "max": max(response_times),
                    "std": statistics.stdev(response_times) if len(response_times) > 1 else 0,
                    "p95": np.percentile(response_times, 95),
                    "p99": np.percentile(response_times, 99)
                }

        # Throughput calculation
        total_requests = generator.success_count + generator.error_count
        if hasattr(generator, 'parameters') and generator.parameters.duration > 0:
            throughput = total_requests / generator.parameters.duration
            stats["throughput"] = {
                "requests_per_second": throughput,
                "total_requests": total_requests,
                "successful_requests": generator.success_count,
                "failed_requests": generator.error_count
            }

        # Error rate
        if total_requests > 0:
            error_rate = generator.error_count / total_requests
            stats["error_rate"] = {
                "rate": error_rate,
                "percentage": error_rate * 100,
                "total_errors": generator.error_count,
                "total_requests": total_requests
            }

        # System resource statistics
        for metric_name in ["cpu_usage", "memory_usage"]:
            if metric_name in metrics:
                values = [m.value for m in metrics[metric_name]]
                if values:
                    stats[metric_name] = {
                        "mean": statistics.mean(values),
                        "max": max(values),
                        "min": min(values)
                    }

        return stats

    async def _save_result(self, result: PerformanceResult):
        """Save performance test result."""
        timestamp = result.start_time.strftime("%Y%m%d_%H%M%S")
        filename = f"{result.test_name}_{timestamp}.json"
        filepath = self.results_dir / filename

        async with aiofiles.open(filepath, 'w') as f:
            await f.write(json.dumps(result.to_dict(), indent=2, default=str))

        result.artifacts.append(str(filepath))

    async def _check_regressions(self, result: PerformanceResult):
        """Check for performance regressions."""
        if result.statistics:
            # Extract key metrics for baseline comparison
            key_metrics = {}

            if "response_time" in result.statistics:
                key_metrics["response_time"] = result.statistics["response_time"]["mean"]

            if "throughput" in result.statistics:
                key_metrics["throughput"] = result.statistics["throughput"]["requests_per_second"]

            if "error_rate" in result.statistics:
                key_metrics["error_rate"] = result.statistics["error_rate"]["rate"]

            # Compare to baseline
            regressions = self.baseline.compare_to_baseline(result.test_name, key_metrics)

            if regressions:
                significant_regressions = {
                    metric: regression for metric, regression in regressions.items()
                    if abs(regression) > self.regression_threshold * 100
                }

                if significant_regressions:
                    logging.warning(f"Performance regressions detected in {result.test_name}: {significant_regressions}")

                # Add regression data to result
                result.statistics["regressions"] = regressions
                result.statistics["significant_regressions"] = significant_regressions

    def update_baseline(self, test_name: str, result: PerformanceResult):
        """Update performance baseline."""
        if result.statistics:
            key_metrics = {}

            if "response_time" in result.statistics:
                key_metrics["response_time"] = result.statistics["response_time"]["mean"]

            if "throughput" in result.statistics:
                key_metrics["throughput"] = result.statistics["throughput"]["requests_per_second"]

            if "error_rate" in result.statistics:
                key_metrics["error_rate"] = result.statistics["error_rate"]["rate"]

            self.baseline.update_baseline(test_name, key_metrics)

    async def run_benchmark_suite(self, test_configs: List[Dict[str, Any]]) -> List[PerformanceResult]:
        """Run a suite of performance tests."""
        results = []

        for config in test_configs:
            parameters = TestParameters(**config)
            result = await self.run_test(parameters)
            results.append(result)

            # Small delay between tests
            await asyncio.sleep(5)

        return results

    def generate_report(self, results: List[PerformanceResult]) -> Dict[str, Any]:
        """Generate comprehensive performance report."""
        report = {
            "summary": {
                "total_tests": len(results),
                "passed_tests": len([r for r in results if r.status == "completed"]),
                "failed_tests": len([r for r in results if r.status == "failed"]),
                "total_duration": sum(r.duration for r in results)
            },
            "test_results": [r.to_dict() for r in results],
            "regressions": [],
            "recommendations": []
        }

        # Collect regressions
        for result in results:
            if result.statistics and "significant_regressions" in result.statistics:
                if result.statistics["significant_regressions"]:
                    report["regressions"].append({
                        "test_name": result.test_name,
                        "regressions": result.statistics["significant_regressions"]
                    })

        # Generate recommendations
        if report["regressions"]:
            report["recommendations"].append(
                "Performance regressions detected. Review recent changes and consider optimization."
            )

        failed_tests = [r for r in results if r.status == "failed"]
        if failed_tests:
            report["recommendations"].append(
                f"{len(failed_tests)} tests failed. Check error messages and system resources."
            )

        return report


# Factory function
def create_performance_framework(results_dir: str = "performance_results") -> PerformanceTestFramework:
    """Create performance testing framework."""
    return PerformanceTestFramework(Path(results_dir))