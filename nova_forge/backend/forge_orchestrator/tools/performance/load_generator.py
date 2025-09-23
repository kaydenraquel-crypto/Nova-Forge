"""Load testing utilities for Nova Forge monitoring systems."""

from __future__ import annotations

import asyncio
import json
import logging
import statistics
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
import argparse
import sys

import httpx
import psutil

logger = logging.getLogger(__name__)

__all__ = ["LoadTestConfig", "LoadTestRunner", "LoadTestReporter"]


@dataclass
class LoadTestConfig:
    """Configuration for load testing."""
    name: str
    target_url: str
    method: str = "GET"
    headers: Dict[str, str] = field(default_factory=dict)
    payload: Optional[Dict[str, Any]] = None
    concurrent_users: int = 10
    requests_per_second: int = 100
    duration_seconds: int = 60
    ramp_up_seconds: int = 10
    ramp_down_seconds: int = 5
    timeout_seconds: float = 30.0
    think_time_seconds: float = 0.0
    failure_threshold_percent: float = 5.0


@dataclass
class RequestResult:
    """Result of a single HTTP request."""
    timestamp: float
    duration_ms: float
    status_code: int
    response_size_bytes: int
    error: Optional[str] = None


@dataclass
class LoadTestResult:
    """Complete result of a load test."""
    config: LoadTestConfig
    start_time: datetime
    end_time: datetime
    total_requests: int
    successful_requests: int
    failed_requests: int
    requests_per_second: float
    average_response_time_ms: float
    median_response_time_ms: float
    p95_response_time_ms: float
    p99_response_time_ms: float
    min_response_time_ms: float
    max_response_time_ms: float
    error_rate: float
    throughput_mb_per_sec: float
    status_code_distribution: Dict[int, int]
    error_distribution: Dict[str, int]
    timeline_data: List[Tuple[float, float, float]]  # (timestamp, rps, avg_latency)
    resource_usage: Dict[str, List[float]]


class LoadTestRunner:
    """Executes load tests against HTTP endpoints."""

    def __init__(self):
        self.client_pool: List[httpx.AsyncClient] = []
        self.active_tests: Dict[str, asyncio.Task] = {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.cleanup()

    async def cleanup(self):
        """Cleanup resources."""
        for client in self.client_pool:
            await client.aclose()
        self.client_pool.clear()

        for task in self.active_tests.values():
            if not task.done():
                task.cancel()

    def create_client(self, timeout: float = 30.0) -> httpx.AsyncClient:
        """Create a configured HTTP client."""
        client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            limits=httpx.Limits(max_keepalive_connections=100, max_connections=200)
        )
        self.client_pool.append(client)
        return client

    async def run_load_test(self, config: LoadTestConfig) -> LoadTestResult:
        """Execute a load test based on the configuration."""
        logger.info(f"Starting load test: {config.name}")
        logger.info(f"Target: {config.target_url}")
        logger.info(f"Users: {config.concurrent_users}, RPS: {config.requests_per_second}, Duration: {config.duration_seconds}s")

        start_time = datetime.now(timezone.utc)

        # Prepare results collection
        request_results: List[RequestResult] = []
        timeline_data: List[Tuple[float, float, float]] = []
        resource_usage: Dict[str, List[float]] = {"cpu": [], "memory": []}

        # Create semaphore for concurrent users
        semaphore = asyncio.Semaphore(config.concurrent_users)

        # Calculate request interval
        base_interval = 1.0 / config.requests_per_second

        # Start resource monitoring
        monitor_task = asyncio.create_task(
            self._monitor_resources(resource_usage, config.duration_seconds + config.ramp_up_seconds + config.ramp_down_seconds)
        )

        # Start timeline monitoring
        timeline_task = asyncio.create_task(
            self._monitor_timeline(timeline_data, request_results, config.duration_seconds + config.ramp_up_seconds + config.ramp_down_seconds)
        )

        try:
            # Execute load test phases
            await self._execute_load_test_phases(config, semaphore, base_interval, request_results)

        except Exception as e:
            logger.error(f"Load test failed: {e}")
            raise
        finally:
            # Stop monitoring
            monitor_task.cancel()
            timeline_task.cancel()

            try:
                await monitor_task
            except asyncio.CancelledError:
                pass

            try:
                await timeline_task
            except asyncio.CancelledError:
                pass

        end_time = datetime.now(timezone.utc)

        # Analyze results
        result = self._analyze_results(config, start_time, end_time, request_results, timeline_data, resource_usage)

        logger.info(f"Load test completed: {result.total_requests} requests, {result.error_rate:.2%} error rate")
        return result

    async def _execute_load_test_phases(
        self,
        config: LoadTestConfig,
        semaphore: asyncio.Semaphore,
        base_interval: float,
        request_results: List[RequestResult]
    ):
        """Execute the three phases of load testing: ramp-up, sustain, ramp-down."""

        test_start = time.perf_counter()
        next_request_time = test_start

        # Phase 1: Ramp-up
        logger.info("Phase 1: Ramping up load")
        ramp_up_end = test_start + config.ramp_up_seconds

        while time.perf_counter() < ramp_up_end:
            current_time = time.perf_counter()
            elapsed = current_time - test_start

            # Calculate ramp factor (0 to 1)
            ramp_factor = elapsed / config.ramp_up_seconds if config.ramp_up_seconds > 0 else 1.0
            current_interval = base_interval / ramp_factor if ramp_factor > 0.1 else base_interval * 10

            if current_time >= next_request_time:
                asyncio.create_task(
                    self._make_request(config, semaphore, request_results)
                )
                next_request_time += current_interval

            await asyncio.sleep(0.001)  # Small delay to prevent tight loop

        # Phase 2: Sustained load
        logger.info("Phase 2: Sustained load")
        sustained_end = ramp_up_end + config.duration_seconds

        while time.perf_counter() < sustained_end:
            current_time = time.perf_counter()

            if current_time >= next_request_time:
                asyncio.create_task(
                    self._make_request(config, semaphore, request_results)
                )
                next_request_time += base_interval

            await asyncio.sleep(0.001)

        # Phase 3: Ramp-down
        logger.info("Phase 3: Ramping down load")
        ramp_down_end = sustained_end + config.ramp_down_seconds

        while time.perf_counter() < ramp_down_end:
            current_time = time.perf_counter()
            elapsed_ramp_down = current_time - sustained_end

            # Calculate ramp down factor (1 to 0)
            ramp_factor = 1.0 - (elapsed_ramp_down / config.ramp_down_seconds) if config.ramp_down_seconds > 0 else 0
            current_interval = base_interval / ramp_factor if ramp_factor > 0.1 else base_interval * 10

            if current_time >= next_request_time and ramp_factor > 0.1:
                asyncio.create_task(
                    self._make_request(config, semaphore, request_results)
                )
                next_request_time += current_interval

            await asyncio.sleep(0.001)

        # Wait for all pending requests to complete
        logger.info("Waiting for pending requests to complete")
        await asyncio.sleep(5)  # Grace period

    async def _make_request(
        self,
        config: LoadTestConfig,
        semaphore: asyncio.Semaphore,
        results: List[RequestResult]
    ):
        """Make a single HTTP request."""
        async with semaphore:
            client = self.create_client(config.timeout_seconds)

            request_start = time.perf_counter()
            timestamp = time.time()
            error = None
            status_code = 0
            response_size = 0

            try:
                if config.method.upper() == "GET":
                    response = await client.get(config.target_url, headers=config.headers)
                elif config.method.upper() == "POST":
                    response = await client.post(config.target_url, headers=config.headers, json=config.payload)
                elif config.method.upper() == "PUT":
                    response = await client.put(config.target_url, headers=config.headers, json=config.payload)
                elif config.method.upper() == "DELETE":
                    response = await client.delete(config.target_url, headers=config.headers)
                else:
                    raise ValueError(f"Unsupported HTTP method: {config.method}")

                status_code = response.status_code
                response_size = len(response.content)

                # Check if response indicates an error
                if status_code >= 400:
                    error = f"HTTP {status_code}"

            except Exception as e:
                error = str(e)
                status_code = 0
                response_size = 0

            duration_ms = (time.perf_counter() - request_start) * 1000

            result = RequestResult(
                timestamp=timestamp,
                duration_ms=duration_ms,
                status_code=status_code,
                response_size_bytes=response_size,
                error=error
            )

            results.append(result)

            # Think time simulation
            if config.think_time_seconds > 0:
                await asyncio.sleep(config.think_time_seconds)

    async def _monitor_resources(self, samples: Dict[str, List[float]], duration_seconds: float):
        """Monitor system resource usage during load test."""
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

    async def _monitor_timeline(
        self,
        timeline_data: List[Tuple[float, float, float]],
        request_results: List[RequestResult],
        duration_seconds: float
    ):
        """Monitor request timeline during load test."""
        start_time = time.perf_counter()

        while time.perf_counter() - start_time < duration_seconds:
            current_time = time.time()

            # Calculate metrics for the last second
            recent_results = [
                r for r in request_results
                if current_time - r.timestamp <= 1.0
            ]

            if recent_results:
                rps = len(recent_results)
                avg_latency = statistics.mean(r.duration_ms for r in recent_results)
                timeline_data.append((current_time, rps, avg_latency))

            await asyncio.sleep(1.0)

    def _analyze_results(
        self,
        config: LoadTestConfig,
        start_time: datetime,
        end_time: datetime,
        request_results: List[RequestResult],
        timeline_data: List[Tuple[float, float, float]],
        resource_usage: Dict[str, List[float]]
    ) -> LoadTestResult:
        """Analyze load test results and generate metrics."""

        if not request_results:
            # Return empty result if no requests were made
            return LoadTestResult(
                config=config,
                start_time=start_time,
                end_time=end_time,
                total_requests=0,
                successful_requests=0,
                failed_requests=0,
                requests_per_second=0.0,
                average_response_time_ms=0.0,
                median_response_time_ms=0.0,
                p95_response_time_ms=0.0,
                p99_response_time_ms=0.0,
                min_response_time_ms=0.0,
                max_response_time_ms=0.0,
                error_rate=0.0,
                throughput_mb_per_sec=0.0,
                status_code_distribution={},
                error_distribution={},
                timeline_data=timeline_data,
                resource_usage=resource_usage
            )

        # Basic counts
        total_requests = len(request_results)
        successful_requests = len([r for r in request_results if r.error is None])
        failed_requests = total_requests - successful_requests

        # Duration and RPS
        duration_seconds = (end_time - start_time).total_seconds()
        requests_per_second = total_requests / duration_seconds if duration_seconds > 0 else 0

        # Response time statistics
        response_times = [r.duration_ms for r in request_results if r.error is None]

        if response_times:
            response_times.sort()
            average_response_time = statistics.mean(response_times)
            median_response_time = response_times[len(response_times) // 2]

            # Percentiles
            p95_index = int(len(response_times) * 0.95)
            p99_index = int(len(response_times) * 0.99)

            p95_response_time = response_times[p95_index] if p95_index < len(response_times) else response_times[-1]
            p99_response_time = response_times[p99_index] if p99_index < len(response_times) else response_times[-1]

            min_response_time = response_times[0]
            max_response_time = response_times[-1]
        else:
            average_response_time = median_response_time = 0.0
            p95_response_time = p99_response_time = 0.0
            min_response_time = max_response_time = 0.0

        # Error rate
        error_rate = failed_requests / total_requests if total_requests > 0 else 0

        # Throughput
        total_bytes = sum(r.response_size_bytes for r in request_results)
        throughput_mb_per_sec = (total_bytes / (1024 * 1024)) / duration_seconds if duration_seconds > 0 else 0

        # Status code distribution
        status_code_distribution = {}
        for result in request_results:
            status_code_distribution[result.status_code] = status_code_distribution.get(result.status_code, 0) + 1

        # Error distribution
        error_distribution = {}
        for result in request_results:
            if result.error:
                error_distribution[result.error] = error_distribution.get(result.error, 0) + 1

        return LoadTestResult(
            config=config,
            start_time=start_time,
            end_time=end_time,
            total_requests=total_requests,
            successful_requests=successful_requests,
            failed_requests=failed_requests,
            requests_per_second=requests_per_second,
            average_response_time_ms=average_response_time,
            median_response_time_ms=median_response_time,
            p95_response_time_ms=p95_response_time,
            p99_response_time_ms=p99_response_time,
            min_response_time_ms=min_response_time,
            max_response_time_ms=max_response_time,
            error_rate=error_rate,
            throughput_mb_per_sec=throughput_mb_per_sec,
            status_code_distribution=status_code_distribution,
            error_distribution=error_distribution,
            timeline_data=timeline_data,
            resource_usage=resource_usage
        )


class LoadTestReporter:
    """Generates reports from load test results."""

    def __init__(self):
        self.results: List[LoadTestResult] = []

    def add_result(self, result: LoadTestResult):
        """Add a load test result."""
        self.results.append(result)

    def generate_summary_report(self) -> Dict[str, Any]:
        """Generate a summary report of all load tests."""
        if not self.results:
            return {"error": "No load test results available"}

        total_requests = sum(r.total_requests for r in self.results)
        total_errors = sum(r.failed_requests for r in self.results)

        return {
            "summary": {
                "total_tests": len(self.results),
                "total_requests": total_requests,
                "total_errors": total_errors,
                "overall_error_rate": total_errors / total_requests if total_requests > 0 else 0,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            },
            "test_results": [
                {
                    "name": result.config.name,
                    "target_url": result.config.target_url,
                    "requests_per_second": result.requests_per_second,
                    "error_rate": result.error_rate,
                    "p95_response_time_ms": result.p95_response_time_ms,
                    "throughput_mb_per_sec": result.throughput_mb_per_sec,
                    "status": "PASS" if result.error_rate <= result.config.failure_threshold_percent / 100 else "FAIL"
                }
                for result in self.results
            ],
            "performance_analysis": self._analyze_performance(),
        }

    def _analyze_performance(self) -> Dict[str, Any]:
        """Analyze performance across all tests."""
        analysis = {
            "recommendations": [],
            "warnings": [],
            "highlights": [],
        }

        for result in self.results:
            # Check for high error rates
            if result.error_rate > 0.05:  # 5%
                analysis["warnings"].append(f"{result.config.name}: High error rate ({result.error_rate:.1%})")

            # Check for high latency
            if result.p95_response_time_ms > 1000:  # 1 second
                analysis["warnings"].append(f"{result.config.name}: High P95 latency ({result.p95_response_time_ms:.0f}ms)")

            # Check for low throughput
            if result.requests_per_second < result.config.requests_per_second * 0.8:  # 20% below target
                analysis["warnings"].append(f"{result.config.name}: Low throughput ({result.requests_per_second:.0f} vs {result.config.requests_per_second} target RPS)")

            # Highlight good performance
            if result.error_rate < 0.01 and result.p95_response_time_ms < 500:
                analysis["highlights"].append(f"{result.config.name}: Excellent performance (<1% errors, <500ms P95)")

        # Generate recommendations
        if len(analysis["warnings"]) > 0:
            analysis["recommendations"].append("Investigate performance issues identified in warnings")

        high_error_tests = [r for r in self.results if r.error_rate > 0.05]
        if high_error_tests:
            analysis["recommendations"].append("Review error handling and system capacity for high-error tests")

        return analysis

    def export_detailed_report(self, output_file: Path):
        """Export detailed report to JSON file."""
        detailed_report = {
            "metadata": {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "total_tests": len(self.results),
            },
            "results": [
                {
                    "config": {
                        "name": result.config.name,
                        "target_url": result.config.target_url,
                        "method": result.config.method,
                        "concurrent_users": result.config.concurrent_users,
                        "requests_per_second": result.config.requests_per_second,
                        "duration_seconds": result.config.duration_seconds,
                    },
                    "metrics": {
                        "total_requests": result.total_requests,
                        "successful_requests": result.successful_requests,
                        "failed_requests": result.failed_requests,
                        "requests_per_second": result.requests_per_second,
                        "average_response_time_ms": result.average_response_time_ms,
                        "median_response_time_ms": result.median_response_time_ms,
                        "p95_response_time_ms": result.p95_response_time_ms,
                        "p99_response_time_ms": result.p99_response_time_ms,
                        "error_rate": result.error_rate,
                        "throughput_mb_per_sec": result.throughput_mb_per_sec,
                    },
                    "distributions": {
                        "status_codes": result.status_code_distribution,
                        "errors": result.error_distribution,
                    },
                    "timeline": result.timeline_data,
                    "resource_usage": result.resource_usage,
                }
                for result in self.results
            ]
        }

        with open(output_file, 'w') as f:
            json.dump(detailed_report, f, indent=2, default=str)


async def main():
    """CLI entry point for load testing."""
    parser = argparse.ArgumentParser(description="Nova Forge Load Test Runner")
    parser.add_argument("url", help="Target URL for load testing")
    parser.add_argument("--method", default="GET", choices=["GET", "POST", "PUT", "DELETE"], help="HTTP method")
    parser.add_argument("--users", type=int, default=10, help="Number of concurrent users")
    parser.add_argument("--rps", type=int, default=100, help="Target requests per second")
    parser.add_argument("--duration", type=int, default=60, help="Test duration in seconds")
    parser.add_argument("--ramp-up", type=int, default=10, help="Ramp-up time in seconds")
    parser.add_argument("--ramp-down", type=int, default=5, help="Ramp-down time in seconds")
    parser.add_argument("--timeout", type=float, default=30.0, help="Request timeout in seconds")
    parser.add_argument("--output", type=Path, help="Output file for detailed results")
    parser.add_argument("--headers", help="JSON string of HTTP headers")
    parser.add_argument("--payload", help="JSON string of request payload")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")

    args = parser.parse_args()

    # Setup logging
    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(level=level, format="%(asctime)s - %(levelname)s - %(message)s")

    # Parse headers and payload
    headers = {}
    if args.headers:
        try:
            headers = json.loads(args.headers)
        except json.JSONDecodeError:
            logger.error("Invalid JSON in headers")
            sys.exit(1)

    payload = None
    if args.payload:
        try:
            payload = json.loads(args.payload)
        except json.JSONDecodeError:
            logger.error("Invalid JSON in payload")
            sys.exit(1)

    # Create load test configuration
    config = LoadTestConfig(
        name=f"load_test_{int(time.time())}",
        target_url=args.url,
        method=args.method,
        headers=headers,
        payload=payload,
        concurrent_users=args.users,
        requests_per_second=args.rps,
        duration_seconds=args.duration,
        ramp_up_seconds=args.ramp_up,
        ramp_down_seconds=args.ramp_down,
        timeout_seconds=args.timeout,
    )

    # Run load test
    async with LoadTestRunner() as runner:
        try:
            result = await runner.run_load_test(config)

            # Print summary
            print(f"\nLoad Test Results for {config.target_url}")
            print(f"Duration: {(result.end_time - result.start_time).total_seconds():.1f}s")
            print(f"Total Requests: {result.total_requests}")
            print(f"Successful: {result.successful_requests}")
            print(f"Failed: {result.failed_requests}")
            print(f"Error Rate: {result.error_rate:.2%}")
            print(f"Requests/sec: {result.requests_per_second:.1f}")
            print(f"Avg Response Time: {result.average_response_time_ms:.1f}ms")
            print(f"P95 Response Time: {result.p95_response_time_ms:.1f}ms")
            print(f"Throughput: {result.throughput_mb_per_sec:.2f} MB/s")

            # Save detailed results if output file specified
            if args.output:
                reporter = LoadTestReporter()
                reporter.add_result(result)
                reporter.export_detailed_report(args.output)
                logger.info(f"Detailed results saved to {args.output}")

            # Exit with appropriate code
            sys.exit(0 if result.error_rate <= 0.05 else 1)  # Fail if >5% error rate

        except Exception as e:
            logger.error(f"Load test failed: {e}")
            sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())