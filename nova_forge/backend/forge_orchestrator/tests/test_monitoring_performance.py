"""Performance validation tests for Nova Forge monitoring components."""

import asyncio
import logging
import pytest
import time
from unittest.mock import AsyncMock, Mock, patch
from typing import Any, Dict, List

from ..telemetry.adaptive_sampling import AdaptiveSampler, PerformanceRegressionDetector
from ..telemetry.enhanced_metrics import EnhancedTelemetryMetrics, MetricLabels
from ..telemetry.performance_testing import PerformanceTestSuite, BenchmarkRunner, LoadGenerator
from ..profiling.enhanced_memory_analyzer import EnhancedMemoryAnalyzer
from ..profiling.enhanced_query_optimizer import EnhancedQueryOptimizer
from ..monitoring.connector_health import ConnectorHealthMonitor, ConnectorType
from ..tools.performance.benchmark_runner import BenchmarkSuite

logger = logging.getLogger(__name__)


class TestTelemetryPerformance:
    """Test telemetry system performance requirements."""

    @pytest.fixture
    def adaptive_sampler(self):
        """Create adaptive sampler for testing."""
        return AdaptiveSampler(base_ratio=0.1, max_ratio=1.0, min_ratio=0.01)

    @pytest.fixture
    def regression_detector(self):
        """Create regression detector for testing."""
        return PerformanceRegressionDetector()

    def test_adaptive_sampling_overhead(self, adaptive_sampler):
        """Test that adaptive sampling overhead is < 5%."""
        # Baseline function
        def baseline_function():
            return sum(range(1000))

        # Function with sampling
        def sampled_function():
            # Simulate sampling decision
            adaptive_sampler.should_sample(
                None, 12345, "test_operation", None,
                {"http.route": "/api/test", "http.status_code": 200}
            )
            return sum(range(1000))

        # Measure baseline performance
        baseline_times = []
        for _ in range(1000):
            start = time.perf_counter()
            baseline_function()
            baseline_times.append(time.perf_counter() - start)

        baseline_avg = sum(baseline_times) / len(baseline_times)

        # Measure sampled performance
        sampled_times = []
        for _ in range(1000):
            start = time.perf_counter()
            sampled_function()
            sampled_times.append(time.perf_counter() - start)

        sampled_avg = sum(sampled_times) / len(sampled_times)

        # Calculate overhead
        overhead_ratio = (sampled_avg - baseline_avg) / baseline_avg
        overhead_percent = overhead_ratio * 100

        logger.info(f"Baseline avg: {baseline_avg:.6f}s")
        logger.info(f"Sampled avg: {sampled_avg:.6f}s")
        logger.info(f"Overhead: {overhead_percent:.2f}%")

        # Assert overhead is less than 5%
        assert overhead_percent < 5.0, f"Sampling overhead {overhead_percent:.2f}% exceeds 5% target"

    def test_regression_detector_performance(self, regression_detector):
        """Test regression detector performance."""
        # Test metric recording performance
        start_time = time.perf_counter()

        for i in range(10000):
            regression_detector.record_metric(
                f"test_metric_{i % 10}",
                float(i),
                {"iteration": i}
            )

        duration = time.perf_counter() - start_time
        operations_per_second = 10000 / duration

        logger.info(f"Regression detector throughput: {operations_per_second:.0f} ops/sec")

        # Should handle at least 1000 operations per second
        assert operations_per_second >= 1000, f"Regression detector too slow: {operations_per_second:.0f} ops/sec"

    def test_adaptive_sampler_statistics(self, adaptive_sampler):
        """Test adaptive sampler statistics collection."""
        # Generate test samples
        for i in range(1000):
            adaptive_sampler.should_sample(
                None, i, f"operation_{i % 100}", None,
                {"http.status_code": 200 if i % 10 != 0 else 500}
            )

        stats = adaptive_sampler.get_statistics()

        # Verify statistics are collected
        assert "current_ratio" in stats
        assert "base_ratio" in stats
        assert "error_window_size" in stats
        assert "recent_error_rate" in stats

        # Verify error rate calculation
        expected_error_rate = 0.1  # 10% errors
        actual_error_rate = stats["recent_error_rate"]
        assert abs(actual_error_rate - expected_error_rate) < 0.05  # Within 5% tolerance


class TestMemoryAnalyzerPerformance:
    """Test memory analyzer performance requirements."""

    @pytest.fixture
    def memory_analyzer(self):
        """Create memory analyzer for testing."""
        return EnhancedMemoryAnalyzer(history_size=100, enable_tracemalloc=True)

    def test_memory_snapshot_performance(self, memory_analyzer):
        """Test memory snapshot capture performance."""
        # Measure snapshot capture time
        times = []
        for _ in range(100):
            start = time.perf_counter()
            snapshot = memory_analyzer.capture_snapshot(include_detailed_analysis=True)
            duration = time.perf_counter() - start
            times.append(duration)

        avg_time = sum(times) / len(times)
        max_time = max(times)

        logger.info(f"Average snapshot time: {avg_time*1000:.2f}ms")
        logger.info(f"Max snapshot time: {max_time*1000:.2f}ms")

        # Snapshots should complete within reasonable time
        assert avg_time < 0.1, f"Memory snapshots too slow: {avg_time*1000:.2f}ms average"
        assert max_time < 0.5, f"Memory snapshot max time too high: {max_time*1000:.2f}ms"

    def test_memory_analysis_throughput(self, memory_analyzer):
        """Test memory analysis throughput."""
        # Capture multiple snapshots rapidly
        start_time = time.perf_counter()

        snapshots = []
        for _ in range(50):
            snapshot = memory_analyzer.capture_snapshot(include_detailed_analysis=False)
            snapshots.append(snapshot)

        duration = time.perf_counter() - start_time
        snapshots_per_second = len(snapshots) / duration

        logger.info(f"Memory analysis throughput: {snapshots_per_second:.1f} snapshots/sec")

        # Should handle at least 10 snapshots per second
        assert snapshots_per_second >= 10, f"Memory analysis too slow: {snapshots_per_second:.1f} snapshots/sec"

    def test_leak_detection_accuracy(self, memory_analyzer):
        """Test memory leak detection accuracy."""
        if not memory_analyzer.leak_detector:
            pytest.skip("Leak detection not enabled")

        # Simulate memory leak pattern
        for i in range(100):
            # Simulate increasing memory usage
            memory_analyzer.leak_detector.analyze_allocation(
                "test_location",
                1024 * (i + 1)  # Increasing allocation size
            )

        leaks = memory_analyzer.leak_detector.get_detected_leaks()

        # Should detect the simulated leak
        assert len(leaks) > 0, "Failed to detect simulated memory leak"

        leak = leaks[0]
        assert leak.growth_rate_mb_per_hour > 0, "Leak growth rate should be positive"
        assert leak.confidence_score > 0.5, "Leak detection confidence too low"


class TestQueryOptimizerPerformance:
    """Test query optimizer performance requirements."""

    @pytest.fixture
    def query_optimizer(self):
        """Create query optimizer for testing."""
        return EnhancedQueryOptimizer()

    def test_query_analysis_performance(self, query_optimizer):
        """Test query analysis performance."""
        # Simulate query executions
        test_queries = [
            "SELECT * FROM users WHERE id = ?",
            "SELECT COUNT(*) FROM orders WHERE created_at > ?",
            "SELECT u.name, o.total FROM users u JOIN orders o ON u.id = o.user_id",
            "UPDATE users SET last_login = ? WHERE id = ?",
            "INSERT INTO logs (message, timestamp) VALUES (?, ?)"
        ]

        start_time = time.perf_counter()

        for i in range(1000):
            query = test_queries[i % len(test_queries)]
            query_optimizer.record_query_execution(
                query=query,
                execution_time_ms=float(i % 100 + 10),  # Simulate varying execution times
                parameters={"param1": f"value_{i}"},
                row_count=i % 1000
            )

        duration = time.perf_counter() - start_time
        queries_per_second = 1000 / duration

        logger.info(f"Query analysis throughput: {queries_per_second:.0f} queries/sec")

        # Should handle at least 500 queries per second
        assert queries_per_second >= 500, f"Query analysis too slow: {queries_per_second:.0f} queries/sec"

    def test_optimization_suggestions_performance(self, query_optimizer):
        """Test optimization suggestion generation performance."""
        # Record some slow queries
        for i in range(100):
            query_optimizer.record_query_execution(
                query=f"SELECT * FROM large_table WHERE column_{i % 10} = ?",
                execution_time_ms=float(1000 + i * 10),  # Slow queries
                parameters={"param": f"value_{i}"}
            )

        # Measure suggestion generation time
        start_time = time.perf_counter()
        insights = query_optimizer.get_performance_insights(limit=20)
        duration = time.perf_counter() - start_time

        logger.info(f"Optimization analysis time: {duration*1000:.2f}ms")

        # Should complete within reasonable time
        assert duration < 1.0, f"Optimization analysis too slow: {duration*1000:.2f}ms"
        assert len(insights) > 0, "Should generate performance insights for slow queries"


class TestConnectorHealthPerformance:
    """Test connector health monitoring performance requirements."""

    @pytest.fixture
    def health_monitor(self):
        """Create health monitor for testing."""
        return ConnectorHealthMonitor()

    @pytest.mark.asyncio
    async def test_health_check_latency(self, health_monitor):
        """Test that health checks complete within 10ms target."""
        # Register a test connector
        health_monitor.register_connector(
            "test_connector",
            ConnectorType.CLAUDE
        )

        # Mock health check to be fast
        async def fast_health_check():
            await asyncio.sleep(0.001)  # 1ms simulated work
            return True

        # Measure health check latency
        times = []
        for _ in range(100):
            start = time.perf_counter()
            await health_monitor.check_connector_health("test_connector")
            duration = time.perf_counter() - start
            times.append(duration * 1000)  # Convert to ms

        avg_latency = sum(times) / len(times)
        p95_latency = sorted(times)[int(len(times) * 0.95)]

        logger.info(f"Average health check latency: {avg_latency:.2f}ms")
        logger.info(f"P95 health check latency: {p95_latency:.2f}ms")

        # Health checks should complete within 10ms target
        assert avg_latency < 10.0, f"Health check latency too high: {avg_latency:.2f}ms"
        assert p95_latency < 20.0, f"P95 health check latency too high: {p95_latency:.2f}ms"

    @pytest.mark.asyncio
    async def test_health_monitoring_throughput(self, health_monitor):
        """Test health monitoring system throughput."""
        # Register multiple connectors
        for i in range(10):
            health_monitor.register_connector(
                f"connector_{i}",
                ConnectorType.CLAUDE
            )

        # Measure concurrent health check performance
        start_time = time.perf_counter()

        # Check all connectors concurrently
        tasks = []
        for i in range(10):
            task = asyncio.create_task(
                health_monitor.check_connector_health(f"connector_{i}")
            )
            tasks.append(task)

        await asyncio.gather(*tasks, return_exceptions=True)

        duration = time.perf_counter() - start_time
        checks_per_second = 10 / duration

        logger.info(f"Health monitoring throughput: {checks_per_second:.1f} checks/sec")

        # Should handle concurrent checks efficiently
        assert checks_per_second >= 50, f"Health monitoring too slow: {checks_per_second:.1f} checks/sec"

    def test_circuit_breaker_performance(self, health_monitor):
        """Test circuit breaker performance."""
        # Register connector
        health_monitor.register_connector("test_connector", ConnectorType.CLAUDE)
        circuit_breaker = health_monitor.circuit_breakers["test_connector"]

        # Measure circuit breaker decision performance
        start_time = time.perf_counter()

        for _ in range(10000):
            # Simulate alternating success/failure
            if _ % 2 == 0:
                circuit_breaker.record_success()
            else:
                circuit_breaker.record_failure()

        duration = time.perf_counter() - start_time
        operations_per_second = 10000 / duration

        logger.info(f"Circuit breaker throughput: {operations_per_second:.0f} ops/sec")

        # Circuit breaker should be very fast
        assert operations_per_second >= 100000, f"Circuit breaker too slow: {operations_per_second:.0f} ops/sec"


class TestPerformanceTestSuite:
    """Test the performance testing framework itself."""

    @pytest.fixture
    def benchmark_suite(self):
        """Create benchmark suite for testing."""
        return BenchmarkSuite()

    @pytest.fixture
    def performance_suite(self):
        """Create performance test suite for testing."""
        return PerformanceTestSuite()

    @pytest.mark.asyncio
    async def test_benchmark_runner_performance(self, performance_suite):
        """Test that benchmark runner meets performance requirements."""
        # Simple test function
        def test_function():
            return sum(range(100))

        # Run benchmark
        result = await performance_suite.benchmark_runner.benchmark_telemetry_overhead(
            test_function, lambda: None, iterations=1000
        )

        # Verify benchmark completed
        assert result.total_operations == 1000
        assert result.operations_per_second > 0
        assert result.duration_seconds > 0

        # Benchmark should complete in reasonable time
        assert result.duration_seconds < 10.0, f"Benchmark took too long: {result.duration_seconds:.2f}s"

        logger.info(f"Benchmark throughput: {result.operations_per_second:.0f} ops/sec")

    @pytest.mark.asyncio
    async def test_load_generator_performance(self, performance_suite):
        """Test load generator performance."""
        # Mock target function
        async def mock_target():
            await asyncio.sleep(0.001)  # 1ms simulated work

        # Run load test
        result = await performance_suite.load_generator.generate_http_load(
            mock_target,
            target_rps=100,
            duration_seconds=5,
            ramp_up_seconds=1
        )

        # Verify load test results
        assert result.total_requests > 0
        assert result.actual_rps > 0
        assert result.error_rate <= 0.1  # Less than 10% errors

        logger.info(f"Load test achieved {result.actual_rps:.1f} RPS (target: 100)")
        logger.info(f"Error rate: {result.error_rate:.2%}")

        # Load generator should achieve reasonable throughput
        rps_deviation = abs(result.actual_rps - 100) / 100
        assert rps_deviation < 0.2, f"Load generator RPS deviation too high: {rps_deviation:.1%}"


@pytest.mark.integration
class TestIntegratedPerformance:
    """Integration tests for overall system performance."""

    @pytest.mark.asyncio
    async def test_monitoring_system_integration(self):
        """Test integrated monitoring system performance."""
        # Create all components
        adaptive_sampler = AdaptiveSampler()
        memory_analyzer = EnhancedMemoryAnalyzer()
        query_optimizer = EnhancedQueryOptimizer()
        health_monitor = ConnectorHealthMonitor()

        # Register test connector
        health_monitor.register_connector("integration_test", ConnectorType.CLAUDE)

        # Simulate integrated workload
        start_time = time.perf_counter()

        tasks = []

        # Simulate sampling decisions
        for i in range(100):
            tasks.append(asyncio.create_task(self._simulate_sampling(adaptive_sampler, i)))

        # Simulate memory snapshots
        for i in range(10):
            tasks.append(asyncio.create_task(self._simulate_memory_snapshot(memory_analyzer)))

        # Simulate query recording
        for i in range(50):
            tasks.append(asyncio.create_task(self._simulate_query_recording(query_optimizer, i)))

        # Simulate health checks
        for i in range(20):
            tasks.append(asyncio.create_task(self._simulate_health_check(health_monitor)))

        # Wait for all tasks
        await asyncio.gather(*tasks, return_exceptions=True)

        duration = time.perf_counter() - start_time
        total_operations = len(tasks)
        operations_per_second = total_operations / duration

        logger.info(f"Integrated system throughput: {operations_per_second:.1f} ops/sec")
        logger.info(f"Total operations: {total_operations}")
        logger.info(f"Duration: {duration:.2f}s")

        # System should handle integrated load efficiently
        assert operations_per_second >= 100, f"Integrated system too slow: {operations_per_second:.1f} ops/sec"
        assert duration < 5.0, f"Integrated test took too long: {duration:.2f}s"

    async def _simulate_sampling(self, sampler, iteration):
        """Simulate sampling operation."""
        sampler.should_sample(
            None, iteration, f"operation_{iteration}", None,
            {"http.route": f"/api/test_{iteration % 10}"}
        )

    async def _simulate_memory_snapshot(self, analyzer):
        """Simulate memory snapshot."""
        analyzer.capture_snapshot(include_detailed_analysis=False)

    async def _simulate_query_recording(self, optimizer, iteration):
        """Simulate query recording."""
        optimizer.record_query_execution(
            query=f"SELECT * FROM table_{iteration % 5} WHERE id = ?",
            execution_time_ms=float(iteration % 100 + 10),
            parameters={"id": iteration}
        )

    async def _simulate_health_check(self, monitor):
        """Simulate health check."""
        await monitor.check_connector_health("integration_test")

    @pytest.mark.asyncio
    async def test_system_under_load(self):
        """Test system performance under high load."""
        # This test simulates high load conditions
        components = {
            "sampler": AdaptiveSampler(),
            "memory": EnhancedMemoryAnalyzer(enable_tracemalloc=False),  # Disable for speed
            "query": EnhancedQueryOptimizer(),
            "health": ConnectorHealthMonitor()
        }

        # Register multiple connectors
        for i in range(5):
            components["health"].register_connector(f"load_test_{i}", ConnectorType.CLAUDE)

        # High load simulation
        start_time = time.perf_counter()

        # Create many concurrent operations
        tasks = []
        for i in range(1000):
            if i % 4 == 0:
                tasks.append(asyncio.create_task(self._high_load_sampling(components["sampler"], i)))
            elif i % 4 == 1:
                tasks.append(asyncio.create_task(self._high_load_memory(components["memory"])))
            elif i % 4 == 2:
                tasks.append(asyncio.create_task(self._high_load_query(components["query"], i)))
            else:
                connector_id = f"load_test_{i % 5}"
                tasks.append(asyncio.create_task(self._high_load_health(components["health"], connector_id)))

        # Execute all tasks
        results = await asyncio.gather(*tasks, return_exceptions=True)

        duration = time.perf_counter() - start_time
        success_count = len([r for r in results if not isinstance(r, Exception)])
        error_count = len(results) - success_count

        throughput = len(tasks) / duration
        error_rate = error_count / len(tasks)

        logger.info(f"High load test results:")
        logger.info(f"  Throughput: {throughput:.1f} ops/sec")
        logger.info(f"  Duration: {duration:.2f}s")
        logger.info(f"  Success rate: {(1-error_rate):.2%}")
        logger.info(f"  Errors: {error_count}/{len(tasks)}")

        # System should maintain performance under load
        assert throughput >= 200, f"System throughput under load too low: {throughput:.1f} ops/sec"
        assert error_rate < 0.05, f"Error rate under load too high: {error_rate:.2%}"
        assert duration < 10.0, f"High load test took too long: {duration:.2f}s"

    async def _high_load_sampling(self, sampler, iteration):
        """High load sampling operation."""
        sampler.should_sample(None, iteration, "high_load_op", None, {"load": "high"})

    async def _high_load_memory(self, analyzer):
        """High load memory operation."""
        analyzer.capture_snapshot(include_detailed_analysis=False)

    async def _high_load_query(self, optimizer, iteration):
        """High load query operation."""
        optimizer.record_query_execution(
            query="SELECT COUNT(*) FROM high_load_table",
            execution_time_ms=float(iteration % 50 + 5)
        )

    async def _high_load_health(self, monitor, connector_id):
        """High load health check operation."""
        await monitor.check_connector_health(connector_id)


if __name__ == "__main__":
    # Run performance validation
    pytest.main([__file__, "-v", "--tb=short"])