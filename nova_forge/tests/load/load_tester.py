"""Comprehensive load testing framework for Nova Forge.

This module provides high-performance load testing capabilities with
realistic scenarios, detailed metrics, and comprehensive reporting.
"""

from __future__ import annotations

import asyncio
import logging
import statistics
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Union, Awaitable
from uuid import uuid4
import concurrent.futures
import threading

import httpx
import psutil


class LoadTestPhase(str, Enum):
    """Phases of load testing execution."""

    RAMP_UP = "ramp_up"
    SUSTAIN = "sustain"
    RAMP_DOWN = "ramp_down"
    SPIKE = "spike"


class LoadTestStatus(str, Enum):
    """Status of load test execution."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class LoadTestConfig:
    """Configuration for load testing scenarios."""

    # Test identification
    test_name: str
    description: str = ""

    # Load profile
    max_users: int = 100
    duration_seconds: int = 300
    ramp_up_seconds: int = 60
    ramp_down_seconds: int = 60

    # Request patterns
    requests_per_user: int = 10
    think_time_seconds: float = 1.0
    request_timeout_seconds: float = 30.0

    # Target configuration
    base_url: str = "http://localhost:8100"
    endpoints: List[str] = field(default_factory=lambda: ["/health", "/tasks", "/connectors"])

    # Advanced settings
    enable_keep_alive: bool = True
    max_connections: int = 200
    connection_pool_size: int = 50
    retry_attempts: int = 3

    # Thresholds for pass/fail
    max_error_rate: float = 0.05  # 5%
    max_response_time_p95: float = 5.0  # 5 seconds
    min_throughput: float = 10.0  # requests per second

    # Data collection
    collect_system_metrics: bool = True
    sample_interval_seconds: float = 1.0


@dataclass
class RequestResult:
    """Result of an individual request."""

    timestamp: datetime
    endpoint: str
    method: str
    status_code: int
    response_time_ms: float
    error: Optional[str] = None
    user_id: str = ""
    request_size: int = 0
    response_size: int = 0


@dataclass
class SystemMetrics:
    """System resource metrics during load test."""

    timestamp: datetime
    cpu_percent: float
    memory_percent: float
    memory_mb: float
    disk_io_read_mb: float
    disk_io_write_mb: float
    network_sent_mb: float
    network_recv_mb: float
    active_connections: int


@dataclass
class LoadTestResult:
    """Comprehensive results of a load test."""

    # Test metadata
    test_id: str
    config: LoadTestConfig
    start_time: datetime
    end_time: datetime
    status: LoadTestStatus
    duration_seconds: float

    # Request statistics
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    error_rate: float = 0.0

    # Response time statistics
    response_times: List[float] = field(default_factory=list)
    mean_response_time: float = 0.0
    median_response_time: float = 0.0
    p95_response_time: float = 0.0
    p99_response_time: float = 0.0
    min_response_time: float = 0.0
    max_response_time: float = 0.0

    # Throughput statistics
    throughput_rps: float = 0.0
    peak_throughput_rps: float = 0.0

    # System metrics
    system_metrics: List[SystemMetrics] = field(default_factory=list)
    peak_cpu_percent: float = 0.0
    peak_memory_percent: float = 0.0

    # Detailed results
    request_results: List[RequestResult] = field(default_factory=list)
    errors: Dict[str, int] = field(default_factory=dict)

    # Test verdict
    passed: bool = False
    failure_reasons: List[str] = field(default_factory=list)


class LoadTestUser:
    """Simulates a single user's load testing behavior."""

    def __init__(
        self,
        user_id: str,
        config: LoadTestConfig,
        client: httpx.AsyncClient,
        logger: Optional[logging.Logger] = None
    ):
        """Initialize load test user."""
        self.user_id = user_id
        self.config = config
        self.client = client
        self.logger = logger or logging.getLogger(f"nova_forge.load_test.user.{user_id}")
        self.results: List[RequestResult] = []

    async def run_scenario(self) -> List[RequestResult]:
        """Execute the user's load testing scenario."""
        for request_num in range(self.config.requests_per_user):
            try:
                # Select endpoint (round-robin or random)
                endpoint = self.config.endpoints[request_num % len(self.config.endpoints)]

                # Make request
                result = await self._make_request(endpoint)
                self.results.append(result)

                # Think time between requests
                if request_num < self.config.requests_per_user - 1:
                    await asyncio.sleep(self.config.think_time_seconds)

            except Exception as e:
                self.logger.error("User %s request %d failed: %s", self.user_id, request_num, e)
                self.results.append(RequestResult(
                    timestamp=datetime.now(timezone.utc),
                    endpoint=endpoint,
                    method="GET",
                    status_code=0,
                    response_time_ms=0,
                    error=str(e),
                    user_id=self.user_id
                ))

        return self.results

    async def _make_request(self, endpoint: str) -> RequestResult:
        """Make a single HTTP request and record metrics."""
        url = f"{self.config.base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        start_time = time.perf_counter()
        timestamp = datetime.now(timezone.utc)

        try:
            response = await self.client.get(
                url,
                timeout=self.config.request_timeout_seconds
            )

            response_time_ms = (time.perf_counter() - start_time) * 1000

            return RequestResult(
                timestamp=timestamp,
                endpoint=endpoint,
                method="GET",
                status_code=response.status_code,
                response_time_ms=response_time_ms,
                user_id=self.user_id,
                request_size=len(str(response.request.content) or ""),
                response_size=len(response.content)
            )

        except Exception as e:
            response_time_ms = (time.perf_counter() - start_time) * 1000
            return RequestResult(
                timestamp=timestamp,
                endpoint=endpoint,
                method="GET",
                status_code=0,
                response_time_ms=response_time_ms,
                error=str(e),
                user_id=self.user_id
            )


class SystemMonitor:
    """Monitors system resources during load testing."""

    def __init__(self, sample_interval: float = 1.0):
        """Initialize system monitor."""
        self.sample_interval = sample_interval
        self.metrics: List[SystemMetrics] = []
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start_monitoring(self):
        """Start system resource monitoring."""
        self._running = True
        self._task = asyncio.create_task(self._monitor_loop())

    async def stop_monitoring(self):
        """Stop system resource monitoring."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _monitor_loop(self):
        """Main monitoring loop."""
        while self._running:
            try:
                metrics = self._collect_metrics()
                self.metrics.append(metrics)
                await asyncio.sleep(self.sample_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logging.error("System monitoring error: %s", e)

    def _collect_metrics(self) -> SystemMetrics:
        """Collect current system metrics."""
        return SystemMetrics(
            timestamp=datetime.now(timezone.utc),
            cpu_percent=psutil.cpu_percent(),
            memory_percent=psutil.virtual_memory().percent,
            memory_mb=psutil.virtual_memory().used / 1024 / 1024,
            disk_io_read_mb=psutil.disk_io_counters().read_bytes / 1024 / 1024,
            disk_io_write_mb=psutil.disk_io_counters().write_bytes / 1024 / 1024,
            network_sent_mb=psutil.net_io_counters().bytes_sent / 1024 / 1024,
            network_recv_mb=psutil.net_io_counters().bytes_recv / 1024 / 1024,
            active_connections=len(psutil.net_connections())
        )


class LoadTester:
    """High-performance load testing framework for Nova Forge."""

    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize load tester."""
        self.logger = logger or logging.getLogger("nova_forge.load_test")
        self.current_test: Optional[LoadTestResult] = None

    async def run_load_test(self, config: LoadTestConfig) -> LoadTestResult:
        """Execute a comprehensive load test."""
        test_id = str(uuid4())
        start_time = datetime.now(timezone.utc)

        self.logger.info("Starting load test: %s (ID: %s)", config.test_name, test_id)

        # Initialize result
        result = LoadTestResult(
            test_id=test_id,
            config=config,
            start_time=start_time,
            end_time=start_time,  # Will be updated
            status=LoadTestStatus.RUNNING,
            duration_seconds=0
        )

        self.current_test = result

        try:
            # Start system monitoring if enabled
            monitor = None
            if config.collect_system_metrics:
                monitor = SystemMonitor(config.sample_interval_seconds)
                await monitor.start_monitoring()

            # Create HTTP client
            async with httpx.AsyncClient(
                limits=httpx.Limits(
                    max_connections=config.max_connections,
                    max_keepalive_connections=config.connection_pool_size
                ),
                timeout=httpx.Timeout(config.request_timeout_seconds)
            ) as client:

                # Execute load test phases
                all_results = []

                # Ramp-up phase
                if config.ramp_up_seconds > 0:
                    self.logger.info("Ramp-up phase: %d seconds", config.ramp_up_seconds)
                    ramp_results = await self._run_ramp_phase(
                        config, client, config.ramp_up_seconds, config.max_users
                    )
                    all_results.extend(ramp_results)

                # Sustained load phase
                sustain_time = config.duration_seconds - config.ramp_up_seconds - config.ramp_down_seconds
                if sustain_time > 0:
                    self.logger.info("Sustained load phase: %d seconds", sustain_time)
                    sustain_results = await self._run_sustained_phase(
                        config, client, sustain_time, config.max_users
                    )
                    all_results.extend(sustain_results)

                # Ramp-down phase
                if config.ramp_down_seconds > 0:
                    self.logger.info("Ramp-down phase: %d seconds", config.ramp_down_seconds)
                    ramp_down_results = await self._run_ramp_phase(
                        config, client, config.ramp_down_seconds, 0, config.max_users
                    )
                    all_results.extend(ramp_down_results)

            # Stop monitoring
            if monitor:
                await monitor.stop_monitoring()
                result.system_metrics = monitor.metrics

            # Analyze results
            result = self._analyze_results(result, all_results)
            result.status = LoadTestStatus.COMPLETED

            self.logger.info(
                "Load test completed: %s requests, %.2f%% error rate, %.2f RPS",
                result.total_requests,
                result.error_rate * 100,
                result.throughput_rps
            )

        except Exception as e:
            self.logger.error("Load test failed: %s", e)
            result.status = LoadTestStatus.FAILED
            result.failure_reasons.append(str(e))

        finally:
            result.end_time = datetime.now(timezone.utc)
            result.duration_seconds = (result.end_time - result.start_time).total_seconds()

        return result

    async def _run_ramp_phase(
        self,
        config: LoadTestConfig,
        client: httpx.AsyncClient,
        duration: int,
        target_users: int,
        start_users: int = 0
    ) -> List[RequestResult]:
        """Execute ramp-up or ramp-down phase."""
        results = []
        user_tasks = []

        for second in range(duration):
            # Calculate users for this second (linear ramp)
            progress = second / duration
            current_users = int(start_users + (target_users - start_users) * progress)

            # Start new users if ramping up
            while len(user_tasks) < current_users:
                user_id = f"user_{len(user_tasks) + 1}"
                user = LoadTestUser(user_id, config, client, self.logger)
                task = asyncio.create_task(user.run_scenario())
                user_tasks.append(task)

            # Remove users if ramping down
            while len(user_tasks) > current_users:
                task = user_tasks.pop()
                task.cancel()

            await asyncio.sleep(1)

        # Wait for all remaining users to complete
        if user_tasks:
            completed_results = await asyncio.gather(*user_tasks, return_exceptions=True)
            for user_results in completed_results:
                if isinstance(user_results, list):
                    results.extend(user_results)

        return results

    async def _run_sustained_phase(
        self,
        config: LoadTestConfig,
        client: httpx.AsyncClient,
        duration: int,
        users: int
    ) -> List[RequestResult]:
        """Execute sustained load phase."""
        results = []
        user_tasks = []

        # Start all users
        for i in range(users):
            user_id = f"user_{i + 1}"
            user = LoadTestUser(user_id, config, client, self.logger)
            task = asyncio.create_task(user.run_scenario())
            user_tasks.append(task)

        # Wait for duration or all users to complete
        try:
            completed_results = await asyncio.wait_for(
                asyncio.gather(*user_tasks),
                timeout=duration
            )

            for user_results in completed_results:
                if isinstance(user_results, list):
                    results.extend(user_results)

        except asyncio.TimeoutError:
            # Cancel remaining tasks
            for task in user_tasks:
                if not task.done():
                    task.cancel()

            # Collect completed results
            for task in user_tasks:
                if task.done() and not task.cancelled():
                    try:
                        user_results = await task
                        if isinstance(user_results, list):
                            results.extend(user_results)
                    except:
                        pass

        return results

    def _analyze_results(self, result: LoadTestResult, all_results: List[RequestResult]) -> LoadTestResult:
        """Analyze load test results and calculate statistics."""
        result.request_results = all_results
        result.total_requests = len(all_results)

        if not all_results:
            return result

        # Error analysis
        successful_requests = [r for r in all_results if r.error is None and 200 <= r.status_code < 400]
        failed_requests = [r for r in all_results if r.error is not None or r.status_code >= 400]

        result.successful_requests = len(successful_requests)
        result.failed_requests = len(failed_requests)
        result.error_rate = result.failed_requests / result.total_requests

        # Response time analysis
        if successful_requests:
            response_times = [r.response_time_ms for r in successful_requests]
            result.response_times = response_times
            result.mean_response_time = statistics.mean(response_times)
            result.median_response_time = statistics.median(response_times)
            result.min_response_time = min(response_times)
            result.max_response_time = max(response_times)

            # Percentiles
            sorted_times = sorted(response_times)
            result.p95_response_time = sorted_times[int(0.95 * len(sorted_times))]
            result.p99_response_time = sorted_times[int(0.99 * len(sorted_times))]

        # Throughput analysis
        if result.duration_seconds > 0:
            result.throughput_rps = result.total_requests / result.duration_seconds

        # System metrics analysis
        if result.system_metrics:
            result.peak_cpu_percent = max(m.cpu_percent for m in result.system_metrics)
            result.peak_memory_percent = max(m.memory_percent for m in result.system_metrics)

        # Error categorization
        for req in failed_requests:
            error_key = req.error or f"HTTP_{req.status_code}"
            result.errors[error_key] = result.errors.get(error_key, 0) + 1

        # Pass/fail determination
        result.passed = True
        if result.error_rate > result.config.max_error_rate:
            result.passed = False
            result.failure_reasons.append(f"Error rate {result.error_rate:.2%} exceeds threshold {result.config.max_error_rate:.2%}")

        if result.p95_response_time > result.config.max_response_time_p95 * 1000:  # Convert to ms
            result.passed = False
            result.failure_reasons.append(f"P95 response time {result.p95_response_time:.1f}ms exceeds threshold {result.config.max_response_time_p95 * 1000:.1f}ms")

        if result.throughput_rps < result.config.min_throughput:
            result.passed = False
            result.failure_reasons.append(f"Throughput {result.throughput_rps:.1f} RPS below threshold {result.config.min_throughput} RPS")

        return result


__all__ = [
    "LoadTester",
    "LoadTestConfig",
    "LoadTestResult",
    "LoadTestPhase",
    "LoadTestStatus",
    "RequestResult",
    "SystemMetrics",
    "LoadTestUser",
    "SystemMonitor",
]