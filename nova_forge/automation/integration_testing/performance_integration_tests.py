"""
Nova Forge Performance Integration Tests

Comprehensive performance testing for Nova Forge services under various load conditions,
including stress testing, endurance testing, and scalability validation.
"""

import asyncio
import json
import logging
import psutil
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from uuid import uuid4

import aiohttp
import numpy as np
from pydantic import BaseModel, Field


class PerformanceTestType(str, Enum):
    """Types of performance tests."""
    LOAD_TEST = "load_test"
    STRESS_TEST = "stress_test"
    ENDURANCE_TEST = "endurance_test"
    SPIKE_TEST = "spike_test"
    VOLUME_TEST = "volume_test"
    SCALABILITY_TEST = "scalability_test"
    BASELINE_TEST = "baseline_test"


class LoadPattern(str, Enum):
    """Load generation patterns."""
    CONSTANT = "constant"
    RAMP_UP = "ramp_up"
    RAMP_DOWN = "ramp_down"
    SPIKE = "spike"
    STEP = "step"
    RANDOM = "random"


class TestResult(str, Enum):
    """Performance test result status."""
    PASS = "pass"
    FAIL = "fail"
    WARN = "warn"
    ERROR = "error"


@dataclass
class PerformanceMetrics:
    """Performance metrics collection."""
    response_times: List[float] = field(default_factory=list)
    throughput_rps: float = 0.0
    error_rate: float = 0.0
    cpu_usage: List[float] = field(default_factory=list)
    memory_usage: List[float] = field(default_factory=list)
    concurrent_users: int = 0
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration: float = 0.0

    @property
    def avg_response_time(self) -> float:
        return statistics.mean(self.response_times) if self.response_times else 0.0

    @property
    def p95_response_time(self) -> float:
        return np.percentile(self.response_times, 95) if self.response_times else 0.0

    @property
    def p99_response_time(self) -> float:
        return np.percentile(self.response_times, 99) if self.response_times else 0.0

    @property
    def max_response_time(self) -> float:
        return max(self.response_times) if self.response_times else 0.0

    @property
    def min_response_time(self) -> float:
        return min(self.response_times) if self.response_times else 0.0

    @property
    def avg_cpu_usage(self) -> float:
        return statistics.mean(self.cpu_usage) if self.cpu_usage else 0.0

    @property
    def avg_memory_usage(self) -> float:
        return statistics.mean(self.memory_usage) if self.memory_usage else 0.0


@dataclass
class LoadConfiguration:
    """Load test configuration."""
    concurrent_users: int
    duration_seconds: int
    ramp_up_seconds: int = 0
    ramp_down_seconds: int = 0
    pattern: LoadPattern = LoadPattern.CONSTANT
    target_rps: Optional[float] = None
    think_time: float = 0.0  # Delay between requests per user


@dataclass
class PerformanceTestCase:
    """Performance test case definition."""
    test_id: str
    name: str
    description: str
    test_type: PerformanceTestType
    target_service: str
    endpoint: str
    http_method: str = "GET"
    request_data: Optional[Dict[str, Any]] = None
    load_config: LoadConfiguration = field(default_factory=lambda: LoadConfiguration(10, 60))
    performance_thresholds: Dict[str, float] = field(default_factory=dict)
    success_criteria: Dict[str, float] = field(default_factory=dict)
    system_monitoring: bool = True


@dataclass
class PerformanceTestResult:
    """Performance test execution result."""
    test_id: str
    result: TestResult
    start_time: datetime
    end_time: datetime
    duration: float
    message: str
    metrics: PerformanceMetrics
    threshold_violations: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


class SystemMonitor:
    """System resource monitoring during performance tests."""

    def __init__(self):
        self.monitoring = False
        self.cpu_samples = []
        self.memory_samples = []
        self.disk_samples = []
        self.network_samples = []
        self.monitoring_task = None

    async def start_monitoring(self):
        """Start system monitoring."""
        self.monitoring = True
        self.cpu_samples.clear()
        self.memory_samples.clear()
        self.disk_samples.clear()
        self.network_samples.clear()
        self.monitoring_task = asyncio.create_task(self._monitor_loop())

    async def stop_monitoring(self):
        """Stop system monitoring."""
        self.monitoring = False
        if self.monitoring_task:
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass

    async def _monitor_loop(self):
        """Monitoring loop to collect system metrics."""
        try:
            while self.monitoring:
                # CPU usage
                cpu_percent = psutil.cpu_percent(interval=None)
                self.cpu_samples.append(cpu_percent)

                # Memory usage
                memory = psutil.virtual_memory()
                self.memory_samples.append(memory.percent)

                # Disk I/O
                disk_io = psutil.disk_io_counters()
                if disk_io:
                    self.disk_samples.append({
                        'read_bytes': disk_io.read_bytes,
                        'write_bytes': disk_io.write_bytes
                    })

                # Network I/O
                network_io = psutil.net_io_counters()
                if network_io:
                    self.network_samples.append({
                        'bytes_sent': network_io.bytes_sent,
                        'bytes_recv': network_io.bytes_recv
                    })

                await asyncio.sleep(1.0)  # Sample every second

        except asyncio.CancelledError:
            pass

    def get_metrics(self) -> Dict[str, Any]:
        """Get collected system metrics."""
        return {
            'cpu': {
                'avg': statistics.mean(self.cpu_samples) if self.cpu_samples else 0,
                'max': max(self.cpu_samples) if self.cpu_samples else 0,
                'min': min(self.cpu_samples) if self.cpu_samples else 0,
                'samples': len(self.cpu_samples)
            },
            'memory': {
                'avg': statistics.mean(self.memory_samples) if self.memory_samples else 0,
                'max': max(self.memory_samples) if self.memory_samples else 0,
                'min': min(self.memory_samples) if self.memory_samples else 0,
                'samples': len(self.memory_samples)
            },
            'disk_io_samples': len(self.disk_samples),
            'network_io_samples': len(self.network_samples)
        }


class LoadGenerator:
    """Generate load patterns for performance testing."""

    def __init__(self, session: aiohttp.ClientSession):
        self.session = session
        self.active_users = 0
        self.total_requests = 0
        self.successful_requests = 0
        self.failed_requests = 0
        self.response_times = []
        self.error_details = []

    async def execute_user_session(
        self,
        user_id: int,
        test_case: PerformanceTestCase,
        duration: float,
        semaphore: asyncio.Semaphore
    ):
        """Execute a single user session."""
        async with semaphore:
            self.active_users += 1
            start_time = time.time()

            try:
                while time.time() - start_time < duration:
                    request_start = time.time()

                    try:
                        # Make HTTP request
                        url = f"{self._get_service_base_url(test_case.target_service)}{test_case.endpoint}"

                        if test_case.http_method.upper() == "GET":
                            async with self.session.get(url) as response:
                                await response.text()
                                status = response.status
                        elif test_case.http_method.upper() == "POST":
                            async with self.session.post(url, json=test_case.request_data or {}) as response:
                                await response.text()
                                status = response.status
                        else:
                            raise ValueError(f"Unsupported HTTP method: {test_case.http_method}")

                        request_end = time.time()
                        response_time = request_end - request_start

                        self.total_requests += 1
                        self.response_times.append(response_time)

                        if 200 <= status < 400:
                            self.successful_requests += 1
                        else:
                            self.failed_requests += 1
                            self.error_details.append(f"HTTP {status}")

                    except Exception as e:
                        request_end = time.time()
                        response_time = request_end - request_start
                        self.response_times.append(response_time)
                        self.total_requests += 1
                        self.failed_requests += 1
                        self.error_details.append(str(e))

                    # Think time between requests
                    if test_case.load_config.think_time > 0:
                        await asyncio.sleep(test_case.load_config.think_time)

            finally:
                self.active_users -= 1

    def _get_service_base_url(self, service_name: str) -> str:
        """Get base URL for a service."""
        service_urls = {
            "forge_orchestrator": "http://localhost:8000",
            "workflow_engine": "http://localhost:8001",
            "approval_service": "http://localhost:8002",
            "security_scanner": "http://localhost:8003",
            "artifact_manager": "http://localhost:8004",
            "monitoring_service": "http://localhost:8005"
        }
        return service_urls.get(service_name, "http://localhost:8000")

    async def generate_load(self, test_case: PerformanceTestCase) -> PerformanceMetrics:
        """Generate load according to test configuration."""
        load_config = test_case.load_config
        semaphore = asyncio.Semaphore(load_config.concurrent_users)

        start_time = datetime.now()
        test_start = time.time()

        # Reset counters
        self.active_users = 0
        self.total_requests = 0
        self.successful_requests = 0
        self.failed_requests = 0
        self.response_times.clear()
        self.error_details.clear()

        # Create user tasks based on load pattern
        tasks = []

        if load_config.pattern == LoadPattern.CONSTANT:
            # Start all users at once
            for user_id in range(load_config.concurrent_users):
                task = self.execute_user_session(user_id, test_case, load_config.duration_seconds, semaphore)
                tasks.append(task)

        elif load_config.pattern == LoadPattern.RAMP_UP:
            # Gradually increase users
            ramp_up_interval = load_config.ramp_up_seconds / load_config.concurrent_users
            for user_id in range(load_config.concurrent_users):
                await asyncio.sleep(ramp_up_interval)
                remaining_duration = load_config.duration_seconds - (time.time() - test_start)
                if remaining_duration > 0:
                    task = self.execute_user_session(user_id, test_case, remaining_duration, semaphore)
                    tasks.append(task)

        elif load_config.pattern == LoadPattern.SPIKE:
            # Sudden spike in users
            await asyncio.sleep(load_config.duration_seconds * 0.3)  # 30% into test
            for user_id in range(load_config.concurrent_users):
                remaining_duration = load_config.duration_seconds * 0.4  # 40% duration spike
                task = self.execute_user_session(user_id, test_case, remaining_duration, semaphore)
                tasks.append(task)

        # Wait for all tasks to complete
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        end_time = datetime.now()
        total_duration = (end_time - start_time).total_seconds()

        # Calculate metrics
        metrics = PerformanceMetrics(
            response_times=self.response_times.copy(),
            throughput_rps=self.successful_requests / total_duration if total_duration > 0 else 0,
            error_rate=self.failed_requests / self.total_requests if self.total_requests > 0 else 0,
            concurrent_users=load_config.concurrent_users,
            total_requests=self.total_requests,
            successful_requests=self.successful_requests,
            failed_requests=self.failed_requests,
            start_time=start_time,
            end_time=end_time,
            duration=total_duration
        )

        return metrics


class NovaForgePerformanceTester:
    """
    Comprehensive performance testing for Nova Forge services.

    Conducts load testing, stress testing, endurance testing, and scalability validation
    across all Nova Forge services with detailed performance metrics and analysis.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or self._default_config()
        self.logger = logging.getLogger(self.__class__.__name__)
        self.test_cases: List[PerformanceTestCase] = []
        self.test_results: List[PerformanceTestResult] = []
        self.session: Optional[aiohttp.ClientSession] = None
        self.system_monitor = SystemMonitor()
        self.load_generator: Optional[LoadGenerator] = None

        self._initialize_test_cases()

    def _default_config(self) -> Dict[str, Any]:
        """Default configuration for performance testing."""
        return {
            "max_concurrent_users": 100,
            "default_test_duration": 300,  # 5 minutes
            "ramp_up_duration": 60,  # 1 minute
            "system_monitoring_enabled": True,
            "detailed_logging": True,
            "performance_thresholds": {
                "max_avg_response_time": 2.0,  # seconds
                "max_p95_response_time": 5.0,  # seconds
                "min_throughput_rps": 10.0,
                "max_error_rate": 0.05,  # 5%
                "max_cpu_usage": 80.0,  # percentage
                "max_memory_usage": 85.0  # percentage
            }
        }

    def _initialize_test_cases(self):
        """Initialize comprehensive performance test cases."""

        # Baseline performance tests
        self.test_cases.extend([
            PerformanceTestCase(
                test_id="perf-baseline-001",
                name="Orchestrator Baseline Performance",
                description="Baseline performance test for forge orchestrator",
                test_type=PerformanceTestType.BASELINE_TEST,
                target_service="forge_orchestrator",
                endpoint="/health",
                load_config=LoadConfiguration(
                    concurrent_users=1,
                    duration_seconds=60
                ),
                performance_thresholds={
                    "max_avg_response_time": 1.0,
                    "max_p95_response_time": 2.0,
                    "min_throughput_rps": 50.0,
                    "max_error_rate": 0.01
                }
            ),
            PerformanceTestCase(
                test_id="perf-baseline-002",
                name="Workflow Engine Baseline Performance",
                description="Baseline performance test for workflow engine",
                test_type=PerformanceTestType.BASELINE_TEST,
                target_service="workflow_engine",
                endpoint="/health",
                load_config=LoadConfiguration(
                    concurrent_users=1,
                    duration_seconds=60
                )
            )
        ])

        # Load testing
        self.test_cases.extend([
            PerformanceTestCase(
                test_id="perf-load-001",
                name="API Load Test - Normal Load",
                description="Load test with normal expected traffic",
                test_type=PerformanceTestType.LOAD_TEST,
                target_service="forge_orchestrator",
                endpoint="/api/v1/tasks",
                http_method="GET",
                load_config=LoadConfiguration(
                    concurrent_users=50,
                    duration_seconds=300,
                    ramp_up_seconds=60,
                    pattern=LoadPattern.RAMP_UP
                ),
                performance_thresholds={
                    "max_avg_response_time": 2.0,
                    "max_p95_response_time": 5.0,
                    "min_throughput_rps": 25.0,
                    "max_error_rate": 0.02
                }
            ),
            PerformanceTestCase(
                test_id="perf-load-002",
                name="Workflow Execution Load Test",
                description="Load test for workflow execution endpoint",
                test_type=PerformanceTestType.LOAD_TEST,
                target_service="workflow_engine",
                endpoint="/api/v1/workflows/execute",
                http_method="POST",
                request_data={
                    "workflow_id": "test-workflow",
                    "name": "Load Test Workflow",
                    "steps": [{"name": "test_step", "action": "test_action"}]
                },
                load_config=LoadConfiguration(
                    concurrent_users=25,
                    duration_seconds=600,
                    ramp_up_seconds=120,
                    pattern=LoadPattern.RAMP_UP
                ),
                performance_thresholds={
                    "max_avg_response_time": 5.0,
                    "max_p95_response_time": 15.0,
                    "min_throughput_rps": 5.0,
                    "max_error_rate": 0.05
                }
            )
        ])

        # Stress testing
        self.test_cases.extend([
            PerformanceTestCase(
                test_id="perf-stress-001",
                name="High Concurrency Stress Test",
                description="Stress test with high concurrent users",
                test_type=PerformanceTestType.STRESS_TEST,
                target_service="forge_orchestrator",
                endpoint="/health",
                load_config=LoadConfiguration(
                    concurrent_users=200,
                    duration_seconds=300,
                    ramp_up_seconds=30,
                    pattern=LoadPattern.RAMP_UP
                ),
                performance_thresholds={
                    "max_avg_response_time": 10.0,
                    "max_p95_response_time": 30.0,
                    "max_error_rate": 0.10
                }
            ),
            PerformanceTestCase(
                test_id="perf-stress-002",
                name="Resource Exhaustion Stress Test",
                description="Stress test to find breaking point",
                test_type=PerformanceTestType.STRESS_TEST,
                target_service="security_scanner",
                endpoint="/api/v1/scans",
                http_method="POST",
                request_data={
                    "target": "stress_test_target",
                    "scan_type": "comprehensive"
                },
                load_config=LoadConfiguration(
                    concurrent_users=100,
                    duration_seconds=600,
                    pattern=LoadPattern.CONSTANT
                )
            )
        ])

        # Spike testing
        self.test_cases.extend([
            PerformanceTestCase(
                test_id="perf-spike-001",
                name="Traffic Spike Test",
                description="Test response to sudden traffic spikes",
                test_type=PerformanceTestType.SPIKE_TEST,
                target_service="approval_service",
                endpoint="/api/v1/approvals",
                load_config=LoadConfiguration(
                    concurrent_users=150,
                    duration_seconds=180,
                    pattern=LoadPattern.SPIKE
                ),
                performance_thresholds={
                    "max_avg_response_time": 8.0,
                    "max_error_rate": 0.15
                }
            )
        ])

        # Endurance testing
        self.test_cases.extend([
            PerformanceTestCase(
                test_id="perf-endurance-001",
                name="Long Running Endurance Test",
                description="Extended duration test for memory leaks and stability",
                test_type=PerformanceTestType.ENDURANCE_TEST,
                target_service="artifact_manager",
                endpoint="/health",
                load_config=LoadConfiguration(
                    concurrent_users=20,
                    duration_seconds=3600,  # 1 hour
                    pattern=LoadPattern.CONSTANT
                ),
                performance_thresholds={
                    "max_avg_response_time": 3.0,
                    "max_error_rate": 0.02
                }
            )
        ])

        # Volume testing
        self.test_cases.extend([
            PerformanceTestCase(
                test_id="perf-volume-001",
                name="Large Data Volume Test",
                description="Test with large request/response payloads",
                test_type=PerformanceTestType.VOLUME_TEST,
                target_service="artifact_manager",
                endpoint="/api/v1/artifacts",
                http_method="POST",
                request_data={
                    "name": "large_artifact",
                    "content": "x" * 10000,  # Large payload
                    "metadata": {"size": "large", "test": True}
                },
                load_config=LoadConfiguration(
                    concurrent_users=10,
                    duration_seconds=300,
                    think_time=1.0
                )
            )
        ])

    async def setup_session(self):
        """Setup HTTP session for performance testing."""
        timeout = aiohttp.ClientTimeout(total=60)
        connector = aiohttp.TCPConnector(limit=500, limit_per_host=100)
        self.session = aiohttp.ClientSession(timeout=timeout, connector=connector)
        self.load_generator = LoadGenerator(self.session)

    async def cleanup_session(self):
        """Cleanup HTTP session."""
        if self.session:
            await self.session.close()

    def evaluate_performance_thresholds(
        self,
        test_case: PerformanceTestCase,
        metrics: PerformanceMetrics,
        system_metrics: Dict[str, Any]
    ) -> Tuple[TestResult, List[str], List[str]]:
        """Evaluate performance against thresholds."""
        violations = []
        warnings = []
        result = TestResult.PASS

        thresholds = {**self.config["performance_thresholds"], **test_case.performance_thresholds}

        # Response time thresholds
        if "max_avg_response_time" in thresholds:
            if metrics.avg_response_time > thresholds["max_avg_response_time"]:
                violations.append(f"Average response time {metrics.avg_response_time:.3f}s exceeds threshold {thresholds['max_avg_response_time']}s")
                result = TestResult.FAIL

        if "max_p95_response_time" in thresholds:
            if metrics.p95_response_time > thresholds["max_p95_response_time"]:
                violations.append(f"P95 response time {metrics.p95_response_time:.3f}s exceeds threshold {thresholds['max_p95_response_time']}s")
                result = TestResult.FAIL

        # Throughput thresholds
        if "min_throughput_rps" in thresholds:
            if metrics.throughput_rps < thresholds["min_throughput_rps"]:
                violations.append(f"Throughput {metrics.throughput_rps:.2f} RPS below threshold {thresholds['min_throughput_rps']} RPS")
                result = TestResult.FAIL

        # Error rate thresholds
        if "max_error_rate" in thresholds:
            if metrics.error_rate > thresholds["max_error_rate"]:
                violations.append(f"Error rate {metrics.error_rate:.3f} exceeds threshold {thresholds['max_error_rate']}")
                result = TestResult.FAIL

        # System resource thresholds
        if system_metrics:
            if "max_cpu_usage" in thresholds:
                cpu_usage = system_metrics["cpu"]["avg"]
                if cpu_usage > thresholds["max_cpu_usage"]:
                    violations.append(f"Average CPU usage {cpu_usage:.1f}% exceeds threshold {thresholds['max_cpu_usage']}%")
                    result = TestResult.FAIL

            if "max_memory_usage" in thresholds:
                memory_usage = system_metrics["memory"]["avg"]
                if memory_usage > thresholds["max_memory_usage"]:
                    violations.append(f"Average memory usage {memory_usage:.1f}% exceeds threshold {thresholds['max_memory_usage']}%")
                    result = TestResult.FAIL

        # Warning conditions
        if metrics.error_rate > 0.01 and result != TestResult.FAIL:  # 1% error rate warning
            warnings.append(f"Error rate {metrics.error_rate:.3f} is elevated")

        if metrics.p99_response_time > metrics.avg_response_time * 3:
            warnings.append("P99 response time significantly higher than average (possible outliers)")

        return result, violations, warnings

    def generate_recommendations(
        self,
        test_case: PerformanceTestCase,
        metrics: PerformanceMetrics,
        system_metrics: Dict[str, Any],
        violations: List[str]
    ) -> List[str]:
        """Generate performance optimization recommendations."""
        recommendations = []

        # Response time recommendations
        if metrics.avg_response_time > 2.0:
            recommendations.append("Consider implementing response caching for frequently accessed data")
            recommendations.append("Review database query performance and add appropriate indexes")

        if metrics.p95_response_time > metrics.avg_response_time * 2:
            recommendations.append("Investigate performance outliers causing high P95 response times")
            recommendations.append("Consider implementing request timeouts and circuit breakers")

        # Throughput recommendations
        if metrics.throughput_rps < 20:
            recommendations.append("Consider horizontal scaling to increase throughput")
            recommendations.append("Review connection pooling and async processing capabilities")

        # Error rate recommendations
        if metrics.error_rate > 0.05:
            recommendations.append("Investigate and fix error conditions causing failures")
            recommendations.append("Implement better error handling and retry mechanisms")

        # System resource recommendations
        if system_metrics:
            cpu_usage = system_metrics["cpu"]["avg"]
            memory_usage = system_metrics["memory"]["avg"]

            if cpu_usage > 70:
                recommendations.append("CPU usage is high - consider optimizing algorithms or scaling")

            if memory_usage > 80:
                recommendations.append("Memory usage is high - check for memory leaks or increase available memory")

        # Test-specific recommendations
        if test_case.test_type == PerformanceTestType.STRESS_TEST and violations:
            recommendations.append("Stress test violations indicate need for better resource management")

        if test_case.test_type == PerformanceTestType.ENDURANCE_TEST and metrics.error_rate > 0:
            recommendations.append("Endurance test errors may indicate memory leaks or resource cleanup issues")

        return recommendations

    async def run_performance_test(self, test_case: PerformanceTestCase) -> PerformanceTestResult:
        """Run a single performance test case."""
        self.logger.info(f"Running performance test: {test_case.test_id} - {test_case.name}")

        start_time = datetime.now()

        try:
            # Start system monitoring if enabled
            if test_case.system_monitoring and self.config.get("system_monitoring_enabled", True):
                await self.system_monitor.start_monitoring()

            # Generate load and collect metrics
            metrics = await self.load_generator.generate_load(test_case)

            # Stop system monitoring
            system_metrics = {}
            if test_case.system_monitoring and self.config.get("system_monitoring_enabled", True):
                await self.system_monitor.stop_monitoring()
                system_metrics = self.system_monitor.get_metrics()

            # Add system metrics to performance metrics
            if system_metrics:
                metrics.cpu_usage = [system_metrics["cpu"]["avg"]]
                metrics.memory_usage = [system_metrics["memory"]["avg"]]

            # Evaluate performance thresholds
            result, violations, warnings = self.evaluate_performance_thresholds(
                test_case, metrics, system_metrics
            )

            # Generate recommendations
            recommendations = self.generate_recommendations(
                test_case, metrics, system_metrics, violations
            )

            # Determine final result and message
            if result == TestResult.FAIL:
                message = f"Performance test failed: {len(violations)} threshold violations"
            elif warnings:
                result = TestResult.WARN
                message = f"Performance test passed with warnings: {len(warnings)} issues detected"
            else:
                message = "Performance test passed successfully"

            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            return PerformanceTestResult(
                test_id=test_case.test_id,
                result=result,
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                message=message,
                metrics=metrics,
                threshold_violations=violations,
                recommendations=recommendations,
                errors=[],
                warnings=warnings
            )

        except Exception as e:
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            return PerformanceTestResult(
                test_id=test_case.test_id,
                result=TestResult.ERROR,
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                message=f"Performance test execution error: {str(e)}",
                metrics=PerformanceMetrics(),
                errors=[str(e)]
            )

    async def run_all_performance_tests(self) -> List[PerformanceTestResult]:
        """Run all performance test cases."""
        await self.setup_session()

        try:
            results = []

            # Group tests by type for organized execution
            test_groups = {}
            for test_case in self.test_cases:
                if test_case.test_type not in test_groups:
                    test_groups[test_case.test_type] = []
                test_groups[test_case.test_type].append(test_case)

            # Run tests by group (baseline first, then others)
            test_order = [
                PerformanceTestType.BASELINE_TEST,
                PerformanceTestType.LOAD_TEST,
                PerformanceTestType.STRESS_TEST,
                PerformanceTestType.SPIKE_TEST,
                PerformanceTestType.VOLUME_TEST,
                PerformanceTestType.ENDURANCE_TEST,
                PerformanceTestType.SCALABILITY_TEST
            ]

            for test_type in test_order:
                if test_type in test_groups:
                    self.logger.info(f"Running {test_type.value} tests...")

                    for test_case in test_groups[test_type]:
                        result = await self.run_performance_test(test_case)
                        results.append(result)
                        self.test_results.append(result)

                        # Cool-down period between intensive tests
                        if test_type in [PerformanceTestType.STRESS_TEST, PerformanceTestType.ENDURANCE_TEST]:
                            self.logger.info("Cooling down for 30 seconds...")
                            await asyncio.sleep(30)

            return results

        finally:
            await self.cleanup_session()

    def generate_report(self) -> Dict[str, Any]:
        """Generate comprehensive performance testing report."""
        total_tests = len(self.test_results)
        passed_tests = len([r for r in self.test_results if r.result == TestResult.PASS])
        failed_tests = len([r for r in self.test_results if r.result == TestResult.FAIL])
        warning_tests = len([r for r in self.test_results if r.result == TestResult.WARN])
        error_tests = len([r for r in self.test_results if r.result == TestResult.ERROR])

        # Group results by test type
        results_by_type = {}
        for result in self.test_results:
            test_case = next((tc for tc in self.test_cases if tc.test_id == result.test_id), None)
            if test_case:
                test_type = test_case.test_type
                if test_type not in results_by_type:
                    results_by_type[test_type] = []
                results_by_type[test_type].append(result)

        # Calculate overall performance metrics
        overall_metrics = self._calculate_overall_metrics()

        report = {
            "summary": {
                "total_tests": total_tests,
                "passed": passed_tests,
                "failed": failed_tests,
                "warnings": warning_tests,
                "errors": error_tests,
                "success_rate": (passed_tests / total_tests * 100) if total_tests > 0 else 0
            },
            "results_by_type": {
                test_type.value: {
                    "total": len(results),
                    "passed": len([r for r in results if r.result == TestResult.PASS]),
                    "failed": len([r for r in results if r.result == TestResult.FAIL]),
                    "warnings": len([r for r in results if r.result == TestResult.WARN]),
                    "avg_throughput": statistics.mean([r.metrics.throughput_rps for r in results if r.metrics.throughput_rps > 0]),
                    "avg_response_time": statistics.mean([r.metrics.avg_response_time for r in results if r.metrics.response_times])
                }
                for test_type, results in results_by_type.items()
            },
            "overall_metrics": overall_metrics,
            "test_results": [
                {
                    "test_id": result.test_id,
                    "result": result.result,
                    "duration": result.duration,
                    "message": result.message,
                    "performance_metrics": {
                        "avg_response_time": result.metrics.avg_response_time,
                        "p95_response_time": result.metrics.p95_response_time,
                        "p99_response_time": result.metrics.p99_response_time,
                        "throughput_rps": result.metrics.throughput_rps,
                        "error_rate": result.metrics.error_rate,
                        "total_requests": result.metrics.total_requests,
                        "concurrent_users": result.metrics.concurrent_users
                    },
                    "threshold_violations": result.threshold_violations,
                    "recommendations": result.recommendations,
                    "errors": result.errors,
                    "warnings": result.warnings
                }
                for result in self.test_results
            ]
        }

        return report

    def _calculate_overall_metrics(self) -> Dict[str, Any]:
        """Calculate overall performance metrics across all tests."""
        successful_results = [r for r in self.test_results if r.result in [TestResult.PASS, TestResult.WARN]]

        if not successful_results:
            return {}

        response_times = []
        throughputs = []
        error_rates = []

        for result in successful_results:
            if result.metrics.response_times:
                response_times.extend(result.metrics.response_times)
            if result.metrics.throughput_rps > 0:
                throughputs.append(result.metrics.throughput_rps)
            error_rates.append(result.metrics.error_rate)

        metrics = {}

        if response_times:
            metrics.update({
                "overall_avg_response_time": statistics.mean(response_times),
                "overall_p95_response_time": np.percentile(response_times, 95),
                "overall_p99_response_time": np.percentile(response_times, 99),
                "overall_max_response_time": max(response_times),
                "overall_min_response_time": min(response_times)
            })

        if throughputs:
            metrics.update({
                "overall_avg_throughput": statistics.mean(throughputs),
                "overall_max_throughput": max(throughputs),
                "overall_min_throughput": min(throughputs)
            })

        if error_rates:
            metrics.update({
                "overall_avg_error_rate": statistics.mean(error_rates),
                "overall_max_error_rate": max(error_rates)
            })

        return metrics


# CLI interface
async def main():
    """Main entry point for performance integration testing."""
    tester = NovaForgePerformanceTester()

    try:
        print("Starting Nova Forge performance integration testing...")
        results = await tester.run_all_performance_tests()

        # Generate and save report
        report = tester.generate_report()

        with open("performance_integration_test_report.json", "w") as f:
            json.dump(report, f, indent=2, default=str)

        print(f"Performance integration testing completed. Report saved to performance_integration_test_report.json")
        print(f"Success rate: {report['summary']['success_rate']:.1f}%")

        # Print summary
        print(f"\nTest Summary:")
        print(f"  Total tests: {report['summary']['total_tests']}")
        print(f"  Passed: {report['summary']['passed']}")
        print(f"  Failed: {report['summary']['failed']}")
        print(f"  Warnings: {report['summary']['warnings']}")
        print(f"  Errors: {report['summary']['errors']}")

        # Print overall performance metrics
        if report.get('overall_metrics'):
            metrics = report['overall_metrics']
            print(f"\nOverall Performance Metrics:")
            if "overall_avg_response_time" in metrics:
                print(f"  Average response time: {metrics['overall_avg_response_time']:.3f}s")
                print(f"  P95 response time: {metrics['overall_p95_response_time']:.3f}s")
                print(f"  P99 response time: {metrics['overall_p99_response_time']:.3f}s")
            if "overall_avg_throughput" in metrics:
                print(f"  Average throughput: {metrics['overall_avg_throughput']:.2f} RPS")
                print(f"  Maximum throughput: {metrics['overall_max_throughput']:.2f} RPS")
            if "overall_avg_error_rate" in metrics:
                print(f"  Average error rate: {metrics['overall_avg_error_rate']:.3%}")

    except Exception as e:
        print(f"Performance integration testing failed: {e}")
        return 1

    return 0


if __name__ == "__main__":
    import sys
    sys.exit(asyncio.run(main()))