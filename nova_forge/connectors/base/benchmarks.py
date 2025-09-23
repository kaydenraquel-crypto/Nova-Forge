"""
Performance Benchmarks for Nova Forge Connectors

Comprehensive benchmarking suite for measuring connector performance,
identifying bottlenecks, and optimizing throughput.
"""

import asyncio
import time
import statistics
import json
from datetime import datetime
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
import logging

from .connector import BaseConnector, ConnectorConfig
from .connection_pool import ConnectionPool, PoolStrategy
from connectors.mcp_core.messages import MCPMessage as Message, MessageType

logger = logging.getLogger(__name__)


@dataclass
class BenchmarkResult:
    """Result of a benchmark test"""
    test_name: str
    duration: float
    requests: int
    successful: int
    failed: int
    throughput: float  # requests per second
    latency_mean: float
    latency_median: float
    latency_p95: float
    latency_p99: float
    latency_min: float
    latency_max: float
    error_rate: float
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "test_name": self.test_name,
            "duration": self.duration,
            "requests": self.requests,
            "successful": self.successful,
            "failed": self.failed,
            "throughput": self.throughput,
            "latency": {
                "mean": self.latency_mean,
                "median": self.latency_median,
                "p95": self.latency_p95,
                "p99": self.latency_p99,
                "min": self.latency_min,
                "max": self.latency_max
            },
            "error_rate": self.error_rate,
            "metadata": self.metadata
        }


class ConnectorBenchmark:
    """
    Benchmark suite for connector performance testing.

    Tests:
    - Connection establishment time
    - Message throughput
    - Latency distribution
    - Concurrent connections
    - Error recovery
    - Memory usage
    - CPU utilization
    """

    def __init__(self, connector: BaseConnector):
        """
        Initialize benchmark suite.

        Args:
            connector: Connector to benchmark
        """
        self.connector = connector
        self.results: List[BenchmarkResult] = []

    async def run_all(self) -> List[BenchmarkResult]:
        """
        Run all benchmark tests.

        Returns:
            List of benchmark results
        """
        logger.info(f"Starting benchmark suite for {self.connector.config.name}")

        # Ensure connector is connected
        if not await self.connector.connect():
            raise ConnectionError("Failed to connect for benchmarking")

        tests = [
            self.benchmark_connection_time,
            self.benchmark_message_throughput,
            self.benchmark_latency,
            self.benchmark_concurrent_messages,
            self.benchmark_large_messages,
            self.benchmark_error_recovery,
            self.benchmark_sustained_load
        ]

        for test in tests:
            try:
                result = await test()
                self.results.append(result)
                logger.info(f"Completed {result.test_name}: {result.throughput:.2f} req/s")
            except Exception as e:
                logger.error(f"Benchmark {test.__name__} failed: {e}")

        return self.results

    async def benchmark_connection_time(
        self,
        iterations: int = 10
    ) -> BenchmarkResult:
        """Benchmark connection establishment time"""
        test_name = "connection_time"
        times: List[float] = []

        for i in range(iterations):
            start = time.time()

            # Disconnect and reconnect
            await self.connector.disconnect()
            connected = await self.connector.connect()

            elapsed = time.time() - start

            if connected:
                times.append(elapsed)

        if not times:
            raise RuntimeError("No successful connections")

        return BenchmarkResult(
            test_name=test_name,
            duration=sum(times),
            requests=iterations,
            successful=len(times),
            failed=iterations - len(times),
            throughput=len(times) / sum(times),
            latency_mean=statistics.mean(times),
            latency_median=statistics.median(times),
            latency_p95=self._percentile(times, 95),
            latency_p99=self._percentile(times, 99),
            latency_min=min(times),
            latency_max=max(times),
            error_rate=(iterations - len(times)) / iterations
        )

    async def benchmark_message_throughput(
        self,
        duration: float = 10.0,
        message_size: int = 100
    ) -> BenchmarkResult:
        """Benchmark message throughput"""
        test_name = "message_throughput"

        start_time = time.time()
        end_time = start_time + duration

        successful = 0
        failed = 0
        latencies: List[float] = []

        message_content = {"data": "x" * message_size}

        while time.time() < end_time:
            message = Message(
                type=MessageType.REQUEST,
                content=message_content
            )

            req_start = time.time()
            try:
                response = await self.connector.send_message(
                    message,
                    timeout=1.0,
                    wait_response=True
                )

                if response:
                    successful += 1
                    latencies.append(time.time() - req_start)
                else:
                    failed += 1
            except Exception:
                failed += 1

        total_requests = successful + failed
        actual_duration = time.time() - start_time

        return BenchmarkResult(
            test_name=test_name,
            duration=actual_duration,
            requests=total_requests,
            successful=successful,
            failed=failed,
            throughput=successful / actual_duration if actual_duration > 0 else 0,
            latency_mean=statistics.mean(latencies) if latencies else 0,
            latency_median=statistics.median(latencies) if latencies else 0,
            latency_p95=self._percentile(latencies, 95) if latencies else 0,
            latency_p99=self._percentile(latencies, 99) if latencies else 0,
            latency_min=min(latencies) if latencies else 0,
            latency_max=max(latencies) if latencies else 0,
            error_rate=failed / total_requests if total_requests > 0 else 0,
            metadata={"message_size": message_size}
        )

    async def benchmark_latency(
        self,
        requests: int = 1000
    ) -> BenchmarkResult:
        """Benchmark message latency distribution"""
        test_name = "latency_distribution"

        successful = 0
        failed = 0
        latencies: List[float] = []

        start_time = time.time()

        for i in range(requests):
            message = Message(
                type=MessageType.REQUEST,
                content={"sequence": i}
            )

            req_start = time.time()
            try:
                response = await self.connector.send_message(
                    message,
                    timeout=5.0,
                    wait_response=True
                )

                if response:
                    successful += 1
                    latencies.append(time.time() - req_start)
                else:
                    failed += 1
            except Exception:
                failed += 1

            # Small delay to avoid overwhelming
            await asyncio.sleep(0.001)

        duration = time.time() - start_time

        return BenchmarkResult(
            test_name=test_name,
            duration=duration,
            requests=requests,
            successful=successful,
            failed=failed,
            throughput=successful / duration if duration > 0 else 0,
            latency_mean=statistics.mean(latencies) if latencies else 0,
            latency_median=statistics.median(latencies) if latencies else 0,
            latency_p95=self._percentile(latencies, 95) if latencies else 0,
            latency_p99=self._percentile(latencies, 99) if latencies else 0,
            latency_min=min(latencies) if latencies else 0,
            latency_max=max(latencies) if latencies else 0,
            error_rate=failed / requests if requests > 0 else 0
        )

    async def benchmark_concurrent_messages(
        self,
        concurrency: int = 10,
        messages_per_task: int = 100
    ) -> BenchmarkResult:
        """Benchmark concurrent message handling"""
        test_name = "concurrent_messages"

        async def send_messages(task_id: int) -> Tuple[int, int, List[float]]:
            """Send messages for a single task"""
            successful = 0
            failed = 0
            latencies = []

            for i in range(messages_per_task):
                message = Message(
                    type=MessageType.REQUEST,
                    content={"task_id": task_id, "message": i}
                )

                req_start = time.time()
                try:
                    response = await self.connector.send_message(
                        message,
                        timeout=5.0,
                        wait_response=True
                    )

                    if response:
                        successful += 1
                        latencies.append(time.time() - req_start)
                    else:
                        failed += 1
                except Exception:
                    failed += 1

            return successful, failed, latencies

        start_time = time.time()

        # Run concurrent tasks
        tasks = [send_messages(i) for i in range(concurrency)]
        results = await asyncio.gather(*tasks)

        duration = time.time() - start_time

        # Aggregate results
        total_successful = sum(r[0] for r in results)
        total_failed = sum(r[1] for r in results)
        all_latencies = []
        for r in results:
            all_latencies.extend(r[2])

        total_requests = total_successful + total_failed

        return BenchmarkResult(
            test_name=test_name,
            duration=duration,
            requests=total_requests,
            successful=total_successful,
            failed=total_failed,
            throughput=total_successful / duration if duration > 0 else 0,
            latency_mean=statistics.mean(all_latencies) if all_latencies else 0,
            latency_median=statistics.median(all_latencies) if all_latencies else 0,
            latency_p95=self._percentile(all_latencies, 95) if all_latencies else 0,
            latency_p99=self._percentile(all_latencies, 99) if all_latencies else 0,
            latency_min=min(all_latencies) if all_latencies else 0,
            latency_max=max(all_latencies) if all_latencies else 0,
            error_rate=total_failed / total_requests if total_requests > 0 else 0,
            metadata={"concurrency": concurrency, "messages_per_task": messages_per_task}
        )

    async def benchmark_large_messages(
        self,
        sizes: List[int] = None
    ) -> BenchmarkResult:
        """Benchmark handling of large messages"""
        test_name = "large_messages"

        if sizes is None:
            sizes = [1024, 10240, 102400, 1048576]  # 1KB, 10KB, 100KB, 1MB

        results_by_size = {}
        all_latencies = []
        total_successful = 0
        total_failed = 0

        start_time = time.time()

        for size in sizes:
            message_content = {"data": "x" * size}
            latencies = []
            successful = 0
            failed = 0

            for i in range(10):  # 10 messages per size
                message = Message(
                    type=MessageType.REQUEST,
                    content=message_content,
                    metadata={"size": size}
                )

                req_start = time.time()
                try:
                    response = await self.connector.send_message(
                        message,
                        timeout=10.0,
                        wait_response=True
                    )

                    if response:
                        successful += 1
                        total_successful += 1
                        latency = time.time() - req_start
                        latencies.append(latency)
                        all_latencies.append(latency)
                    else:
                        failed += 1
                        total_failed += 1
                except Exception as e:
                    logger.error(f"Large message failed (size={size}): {e}")
                    failed += 1
                    total_failed += 1

            results_by_size[size] = {
                "successful": successful,
                "failed": failed,
                "avg_latency": statistics.mean(latencies) if latencies else 0
            }

        duration = time.time() - start_time
        total_requests = total_successful + total_failed

        return BenchmarkResult(
            test_name=test_name,
            duration=duration,
            requests=total_requests,
            successful=total_successful,
            failed=total_failed,
            throughput=total_successful / duration if duration > 0 else 0,
            latency_mean=statistics.mean(all_latencies) if all_latencies else 0,
            latency_median=statistics.median(all_latencies) if all_latencies else 0,
            latency_p95=self._percentile(all_latencies, 95) if all_latencies else 0,
            latency_p99=self._percentile(all_latencies, 99) if all_latencies else 0,
            latency_min=min(all_latencies) if all_latencies else 0,
            latency_max=max(all_latencies) if all_latencies else 0,
            error_rate=total_failed / total_requests if total_requests > 0 else 0,
            metadata={"results_by_size": results_by_size}
        )

    async def benchmark_error_recovery(
        self,
        error_rate: float = 0.1
    ) -> BenchmarkResult:
        """Benchmark error recovery capabilities"""
        test_name = "error_recovery"

        import random

        successful = 0
        failed = 0
        recovery_times = []

        start_time = time.time()

        for i in range(100):
            # Randomly introduce errors
            should_error = random.random() < error_rate

            if should_error:
                # Simulate error by disconnecting
                await self.connector.disconnect()

                recovery_start = time.time()
                reconnected = await self.connector.reconnect()
                recovery_time = time.time() - recovery_start

                if reconnected:
                    recovery_times.append(recovery_time)
                    successful += 1
                else:
                    failed += 1
            else:
                # Normal message
                message = Message(
                    type=MessageType.REQUEST,
                    content={"test": i}
                )

                try:
                    response = await self.connector.send_message(
                        message,
                        timeout=5.0,
                        wait_response=True
                    )
                    if response:
                        successful += 1
                    else:
                        failed += 1
                except Exception:
                    failed += 1

        duration = time.time() - start_time

        return BenchmarkResult(
            test_name=test_name,
            duration=duration,
            requests=100,
            successful=successful,
            failed=failed,
            throughput=successful / duration if duration > 0 else 0,
            latency_mean=statistics.mean(recovery_times) if recovery_times else 0,
            latency_median=statistics.median(recovery_times) if recovery_times else 0,
            latency_p95=self._percentile(recovery_times, 95) if recovery_times else 0,
            latency_p99=self._percentile(recovery_times, 99) if recovery_times else 0,
            latency_min=min(recovery_times) if recovery_times else 0,
            latency_max=max(recovery_times) if recovery_times else 0,
            error_rate=failed / 100,
            metadata={
                "simulated_error_rate": error_rate,
                "recovery_attempts": len(recovery_times)
            }
        )

    async def benchmark_sustained_load(
        self,
        duration: float = 60.0,
        target_rps: float = 100.0
    ) -> BenchmarkResult:
        """Benchmark sustained load handling"""
        test_name = "sustained_load"

        start_time = time.time()
        end_time = start_time + duration

        successful = 0
        failed = 0
        latencies = []

        # Calculate delay between requests
        delay = 1.0 / target_rps if target_rps > 0 else 0

        while time.time() < end_time:
            message = Message(
                type=MessageType.REQUEST,
                content={"timestamp": time.time()}
            )

            req_start = time.time()
            try:
                response = await self.connector.send_message(
                    message,
                    timeout=1.0,
                    wait_response=True
                )

                if response:
                    successful += 1
                    latencies.append(time.time() - req_start)
                else:
                    failed += 1
            except Exception:
                failed += 1

            # Rate limiting
            await asyncio.sleep(delay)

        actual_duration = time.time() - start_time
        total_requests = successful + failed

        return BenchmarkResult(
            test_name=test_name,
            duration=actual_duration,
            requests=total_requests,
            successful=successful,
            failed=failed,
            throughput=successful / actual_duration if actual_duration > 0 else 0,
            latency_mean=statistics.mean(latencies) if latencies else 0,
            latency_median=statistics.median(latencies) if latencies else 0,
            latency_p95=self._percentile(latencies, 95) if latencies else 0,
            latency_p99=self._percentile(latencies, 99) if latencies else 0,
            latency_min=min(latencies) if latencies else 0,
            latency_max=max(latencies) if latencies else 0,
            error_rate=failed / total_requests if total_requests > 0 else 0,
            metadata={
                "target_rps": target_rps,
                "actual_rps": total_requests / actual_duration if actual_duration > 0 else 0
            }
        )

    def _percentile(self, data: List[float], percentile: int) -> float:
        """Calculate percentile"""
        if not data:
            return 0

        sorted_data = sorted(data)
        index = int(len(sorted_data) * percentile / 100)

        if index >= len(sorted_data):
            return sorted_data[-1]

        return sorted_data[index]

    def generate_report(self) -> str:
        """Generate benchmark report"""
        report = []
        report.append(f"=== Connector Benchmark Report ===")
        report.append(f"Connector: {self.connector.config.name}")
        report.append(f"Timestamp: {datetime.now().isoformat()}")
        report.append("")

        for result in self.results:
            report.append(f"Test: {result.test_name}")
            report.append(f"  Duration: {result.duration:.2f}s")
            report.append(f"  Requests: {result.requests} (Success: {result.successful}, Failed: {result.failed})")
            report.append(f"  Throughput: {result.throughput:.2f} req/s")
            report.append(f"  Latency:")
            report.append(f"    Mean: {result.latency_mean*1000:.2f}ms")
            report.append(f"    Median: {result.latency_median*1000:.2f}ms")
            report.append(f"    P95: {result.latency_p95*1000:.2f}ms")
            report.append(f"    P99: {result.latency_p99*1000:.2f}ms")
            report.append(f"    Min: {result.latency_min*1000:.2f}ms")
            report.append(f"    Max: {result.latency_max*1000:.2f}ms")
            report.append(f"  Error Rate: {result.error_rate*100:.2f}%")

            if result.metadata:
                report.append(f"  Metadata: {json.dumps(result.metadata, indent=4)}")

            report.append("")

        return "\n".join(report)

    def export_results(self, filename: str) -> None:
        """Export results to JSON file"""
        data = {
            "connector": self.connector.config.name,
            "timestamp": datetime.now().isoformat(),
            "results": [r.to_dict() for r in self.results]
        }

        with open(filename, "w") as f:
            json.dump(data, f, indent=2)


class PoolBenchmark:
    """Benchmark suite for connection pool performance"""

    def __init__(self, pool: ConnectionPool):
        """
        Initialize pool benchmark.

        Args:
            pool: Connection pool to benchmark
        """
        self.pool = pool
        self.results: List[BenchmarkResult] = []

    async def benchmark_pool_scaling(
        self,
        load_pattern: List[int] = None
    ) -> BenchmarkResult:
        """Benchmark pool scaling behavior"""
        if load_pattern is None:
            load_pattern = [1, 5, 10, 20, 10, 5, 1]  # Ramp up and down

        test_name = "pool_scaling"
        metrics = []

        start_time = time.time()

        for concurrent_requests in load_pattern:
            async def make_request():
                async with self.pool.acquire() as conn:
                    await asyncio.sleep(0.1)  # Simulate work

            tasks = [make_request() for _ in range(concurrent_requests)]

            phase_start = time.time()
            await asyncio.gather(*tasks)
            phase_duration = time.time() - phase_start

            pool_metrics = self.pool.get_metrics()
            metrics.append({
                "concurrent_requests": concurrent_requests,
                "duration": phase_duration,
                "pool_size": pool_metrics["pool_size"],
                "utilization": pool_metrics["utilization"]
            })

            await asyncio.sleep(1)  # Wait between phases

        duration = time.time() - start_time

        return BenchmarkResult(
            test_name=test_name,
            duration=duration,
            requests=sum(load_pattern),
            successful=sum(load_pattern),
            failed=0,
            throughput=sum(load_pattern) / duration,
            latency_mean=0,
            latency_median=0,
            latency_p95=0,
            latency_p99=0,
            latency_min=0,
            latency_max=0,
            error_rate=0,
            metadata={"scaling_metrics": metrics}
        )


# Comparison utilities

async def compare_connectors(
    connectors: List[BaseConnector],
    benchmark_tests: Optional[List[str]] = None
) -> Dict[str, List[BenchmarkResult]]:
    """
    Compare performance of multiple connectors.

    Args:
        connectors: List of connectors to compare
        benchmark_tests: Optional list of tests to run

    Returns:
        Dictionary of connector_name -> results
    """
    results = {}

    for connector in connectors:
        benchmark = ConnectorBenchmark(connector)

        if benchmark_tests:
            # Run specific tests
            test_results = []
            for test_name in benchmark_tests:
                test_method = getattr(benchmark, f"benchmark_{test_name}", None)
                if test_method:
                    result = await test_method()
                    test_results.append(result)
            results[connector.config.name] = test_results
        else:
            # Run all tests
            results[connector.config.name] = await benchmark.run_all()

    return results


def generate_comparison_report(
    results: Dict[str, List[BenchmarkResult]]
) -> str:
    """
    Generate comparison report for multiple connectors.

    Args:
        results: Dictionary of connector results

    Returns:
        Formatted comparison report
    """
    report = []
    report.append("=== Connector Performance Comparison ===")
    report.append("")

    # Group by test name
    tests = {}
    for connector_name, connector_results in results.items():
        for result in connector_results:
            if result.test_name not in tests:
                tests[result.test_name] = {}
            tests[result.test_name][connector_name] = result

    # Generate comparison for each test
    for test_name, test_results in tests.items():
        report.append(f"Test: {test_name}")
        report.append("-" * 50)

        # Create comparison table
        report.append(f"{'Connector':<20} {'Throughput':<15} {'Latency (ms)':<15} {'Error Rate':<10}")

        for connector_name, result in test_results.items():
            throughput = f"{result.throughput:.2f} req/s"
            latency = f"{result.latency_mean*1000:.2f}"
            error_rate = f"{result.error_rate*100:.2f}%"

            report.append(f"{connector_name:<20} {throughput:<15} {latency:<15} {error_rate:<10}")

        report.append("")

    return "\n".join(report)