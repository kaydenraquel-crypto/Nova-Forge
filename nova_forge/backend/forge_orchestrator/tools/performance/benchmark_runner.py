"""Automated benchmarking tools for Nova Forge performance testing."""

from __future__ import annotations

import asyncio
import json
import logging
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
import argparse
import sys

import psutil

logger = logging.getLogger(__name__)

__all__ = ["BenchmarkSuite", "PerformanceBaseline", "AutomatedBenchmarkRunner"]


@dataclass
class BenchmarkConfig:
    """Configuration for benchmark tests."""
    name: str
    description: str
    iterations: int = 1000
    warmup_iterations: int = 100
    timeout_seconds: float = 300.0
    memory_monitoring: bool = True
    cpu_monitoring: bool = True
    concurrent_workers: int = 1
    parameters: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BenchmarkMetrics:
    """Metrics collected during benchmark execution."""
    duration_ms: float
    throughput_ops_per_sec: float
    memory_peak_mb: float
    memory_delta_mb: float
    cpu_peak_percent: float
    cpu_avg_percent: float
    latency_p50_ms: float
    latency_p95_ms: float
    latency_p99_ms: float
    error_count: int
    success_rate: float


@dataclass
class BenchmarkResult:
    """Complete result of a benchmark test."""
    config: BenchmarkConfig
    metrics: BenchmarkMetrics
    start_time: datetime
    end_time: datetime
    environment_info: Dict[str, Any]
    raw_measurements: List[float] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class PerformanceBaseline:
    """Manages performance baselines and regression detection."""

    def __init__(self, baseline_file: Optional[Path] = None):
        self.baseline_file = baseline_file or Path("performance_baseline.json")
        self.baselines: Dict[str, BenchmarkMetrics] = {}
        self.load_baselines()

    def load_baselines(self) -> None:
        """Load existing baselines from file."""
        if self.baseline_file.exists():
            try:
                with open(self.baseline_file, 'r') as f:
                    data = json.load(f)
                    for name, baseline_data in data.items():
                        self.baselines[name] = BenchmarkMetrics(**baseline_data)
                logger.info(f"Loaded {len(self.baselines)} performance baselines")
            except Exception as e:
                logger.error(f"Failed to load baselines: {e}")

    def save_baselines(self) -> None:
        """Save current baselines to file."""
        try:
            data = {
                name: {
                    "duration_ms": metrics.duration_ms,
                    "throughput_ops_per_sec": metrics.throughput_ops_per_sec,
                    "memory_peak_mb": metrics.memory_peak_mb,
                    "memory_delta_mb": metrics.memory_delta_mb,
                    "cpu_peak_percent": metrics.cpu_peak_percent,
                    "cpu_avg_percent": metrics.cpu_avg_percent,
                    "latency_p50_ms": metrics.latency_p50_ms,
                    "latency_p95_ms": metrics.latency_p95_ms,
                    "latency_p99_ms": metrics.latency_p99_ms,
                    "error_count": metrics.error_count,
                    "success_rate": metrics.success_rate,
                }
                for name, metrics in self.baselines.items()
            }

            with open(self.baseline_file, 'w') as f:
                json.dump(data, f, indent=2)

            logger.info(f"Saved {len(self.baselines)} performance baselines")

        except Exception as e:
            logger.error(f"Failed to save baselines: {e}")

    def update_baseline(self, benchmark_name: str, metrics: BenchmarkMetrics) -> None:
        """Update baseline for a benchmark."""
        self.baselines[benchmark_name] = metrics
        self.save_baselines()

    def check_regression(
        self,
        benchmark_name: str,
        current_metrics: BenchmarkMetrics,
        regression_threshold: float = 0.2  # 20% regression threshold
    ) -> Dict[str, Any]:
        """Check for performance regression against baseline."""
        if benchmark_name not in self.baselines:
            return {
                "has_baseline": False,
                "message": "No baseline available for comparison"
            }

        baseline = self.baselines[benchmark_name]
        regressions = []

        # Check throughput regression
        throughput_change = (baseline.throughput_ops_per_sec - current_metrics.throughput_ops_per_sec) / baseline.throughput_ops_per_sec
        if throughput_change > regression_threshold:
            regressions.append({
                "metric": "throughput",
                "baseline": baseline.throughput_ops_per_sec,
                "current": current_metrics.throughput_ops_per_sec,
                "change_percent": throughput_change * 100,
                "severity": "critical" if throughput_change > 0.5 else "warning"
            })

        # Check latency regression
        latency_change = (current_metrics.latency_p95_ms - baseline.latency_p95_ms) / baseline.latency_p95_ms
        if latency_change > regression_threshold:
            regressions.append({
                "metric": "latency_p95",
                "baseline": baseline.latency_p95_ms,
                "current": current_metrics.latency_p95_ms,
                "change_percent": latency_change * 100,
                "severity": "critical" if latency_change > 0.5 else "warning"
            })

        # Check memory regression
        memory_change = (current_metrics.memory_peak_mb - baseline.memory_peak_mb) / baseline.memory_peak_mb
        if memory_change > regression_threshold:
            regressions.append({
                "metric": "memory_peak",
                "baseline": baseline.memory_peak_mb,
                "current": current_metrics.memory_peak_mb,
                "change_percent": memory_change * 100,
                "severity": "warning"
            })

        return {
            "has_baseline": True,
            "has_regression": len(regressions) > 0,
            "regressions": regressions,
            "summary": f"Found {len(regressions)} performance regressions" if regressions else "No regressions detected"
        }


class BenchmarkSuite:
    """Suite of benchmark tests for Nova Forge components."""

    def __init__(self):
        self.benchmarks: Dict[str, Tuple[BenchmarkConfig, Callable]] = {}
        self.baseline_manager = PerformanceBaseline()

    def register_benchmark(
        self,
        config: BenchmarkConfig,
        benchmark_function: Callable
    ) -> None:
        """Register a benchmark test."""
        self.benchmarks[config.name] = (config, benchmark_function)
        logger.info(f"Registered benchmark: {config.name}")

    async def run_benchmark(
        self,
        benchmark_name: str,
        update_baseline: bool = False
    ) -> BenchmarkResult:
        """Run a specific benchmark test."""
        if benchmark_name not in self.benchmarks:
            raise ValueError(f"Unknown benchmark: {benchmark_name}")

        config, benchmark_function = self.benchmarks[benchmark_name]
        logger.info(f"Starting benchmark: {config.name}")

        # Collect environment info
        environment_info = {
            "python_version": sys.version,
            "platform": sys.platform,
            "cpu_count": psutil.cpu_count(),
            "memory_total_mb": psutil.virtual_memory().total / (1024 * 1024),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # Initialize monitoring
        process = psutil.Process()
        measurements = []
        errors = []
        memory_samples = []
        cpu_samples = []

        # Warmup
        logger.info(f"Running {config.warmup_iterations} warmup iterations")
        for _ in range(config.warmup_iterations):
            try:
                if asyncio.iscoroutinefunction(benchmark_function):
                    await benchmark_function(**config.parameters)
                else:
                    benchmark_function(**config.parameters)
            except Exception as e:
                logger.debug(f"Warmup error: {e}")

        # Start monitoring
        start_time = datetime.now(timezone.utc)
        start_memory = process.memory_info().rss / (1024 * 1024)
        process.cpu_percent()  # Initialize CPU monitoring

        # Run benchmark iterations
        logger.info(f"Running {config.iterations} benchmark iterations")

        if config.concurrent_workers > 1:
            measurements, errors = await self._run_concurrent_benchmark(
                benchmark_function, config, memory_samples, cpu_samples, process
            )
        else:
            measurements, errors = await self._run_sequential_benchmark(
                benchmark_function, config, memory_samples, cpu_samples, process
            )

        # Collect final metrics
        end_time = datetime.now(timezone.utc)
        end_memory = process.memory_info().rss / (1024 * 1024)
        final_cpu = process.cpu_percent()

        # Calculate metrics
        total_duration = (end_time - start_time).total_seconds()
        successful_ops = len([m for m in measurements if m > 0])

        # Calculate latency percentiles
        valid_measurements = [m for m in measurements if m > 0]
        if valid_measurements:
            sorted_measurements = sorted(valid_measurements)
            p50_idx = int(len(sorted_measurements) * 0.5)
            p95_idx = int(len(sorted_measurements) * 0.95)
            p99_idx = int(len(sorted_measurements) * 0.99)

            latency_p50 = sorted_measurements[p50_idx] * 1000  # Convert to ms
            latency_p95 = sorted_measurements[p95_idx] * 1000
            latency_p99 = sorted_measurements[p99_idx] * 1000
        else:
            latency_p50 = latency_p95 = latency_p99 = 0

        metrics = BenchmarkMetrics(
            duration_ms=total_duration * 1000,
            throughput_ops_per_sec=successful_ops / total_duration if total_duration > 0 else 0,
            memory_peak_mb=max(memory_samples) if memory_samples else end_memory,
            memory_delta_mb=end_memory - start_memory,
            cpu_peak_percent=max(cpu_samples) if cpu_samples else final_cpu,
            cpu_avg_percent=statistics.mean(cpu_samples) if cpu_samples else final_cpu,
            latency_p50_ms=latency_p50,
            latency_p95_ms=latency_p95,
            latency_p99_ms=latency_p99,
            error_count=len(errors),
            success_rate=successful_ops / config.iterations if config.iterations > 0 else 0,
        )

        result = BenchmarkResult(
            config=config,
            metrics=metrics,
            start_time=start_time,
            end_time=end_time,
            environment_info=environment_info,
            raw_measurements=measurements,
            errors=errors,
        )

        # Update baseline if requested
        if update_baseline:
            self.baseline_manager.update_baseline(config.name, metrics)

        # Check for regressions
        regression_analysis = self.baseline_manager.check_regression(config.name, metrics)

        logger.info(f"Benchmark {config.name} completed:")
        logger.info(f"  Throughput: {metrics.throughput_ops_per_sec:.2f} ops/sec")
        logger.info(f"  P95 Latency: {metrics.latency_p95_ms:.2f} ms")
        logger.info(f"  Memory Peak: {metrics.memory_peak_mb:.2f} MB")
        logger.info(f"  Success Rate: {metrics.success_rate:.2%}")

        if regression_analysis["has_regression"]:
            logger.warning(f"Performance regression detected: {regression_analysis['summary']}")

        return result

    async def _run_sequential_benchmark(
        self,
        benchmark_function: Callable,
        config: BenchmarkConfig,
        memory_samples: List[float],
        cpu_samples: List[float],
        process: psutil.Process,
    ) -> Tuple[List[float], List[str]]:
        """Run benchmark sequentially."""
        measurements = []
        errors = []

        for i in range(config.iterations):
            # Sample system metrics every 100 iterations
            if i % 100 == 0:
                memory_samples.append(process.memory_info().rss / (1024 * 1024))
                cpu_samples.append(process.cpu_percent())

            try:
                start = time.perf_counter()

                if asyncio.iscoroutinefunction(benchmark_function):
                    await benchmark_function(**config.parameters)
                else:
                    benchmark_function(**config.parameters)

                end = time.perf_counter()
                measurements.append(end - start)

            except Exception as e:
                errors.append(str(e))
                measurements.append(-1)  # Mark as error

        return measurements, errors

    async def _run_concurrent_benchmark(
        self,
        benchmark_function: Callable,
        config: BenchmarkConfig,
        memory_samples: List[float],
        cpu_samples: List[float],
        process: psutil.Process,
    ) -> Tuple[List[float], List[str]]:
        """Run benchmark with concurrent workers."""
        measurements = []
        errors = []
        semaphore = asyncio.Semaphore(config.concurrent_workers)

        async def run_single_operation():
            async with semaphore:
                try:
                    start = time.perf_counter()

                    if asyncio.iscoroutinefunction(benchmark_function):
                        await benchmark_function(**config.parameters)
                    else:
                        benchmark_function(**config.parameters)

                    end = time.perf_counter()
                    return end - start

                except Exception as e:
                    errors.append(str(e))
                    return -1

        # Create tasks for all iterations
        tasks = [run_single_operation() for _ in range(config.iterations)]

        # Monitor system metrics while running
        async def monitor_system():
            while not all(task.done() for task in tasks):
                memory_samples.append(process.memory_info().rss / (1024 * 1024))
                cpu_samples.append(process.cpu_percent())
                await asyncio.sleep(0.1)

        monitor_task = asyncio.create_task(monitor_system())

        # Wait for all operations to complete
        measurements = await asyncio.gather(*tasks)
        monitor_task.cancel()

        return measurements, errors

    async def run_all_benchmarks(
        self,
        update_baselines: bool = False
    ) -> Dict[str, BenchmarkResult]:
        """Run all registered benchmarks."""
        results = {}

        for benchmark_name in self.benchmarks.keys():
            try:
                result = await self.run_benchmark(benchmark_name, update_baseline=update_baselines)
                results[benchmark_name] = result
            except Exception as e:
                logger.error(f"Benchmark {benchmark_name} failed: {e}")

        return results

    def generate_report(self, results: Dict[str, BenchmarkResult]) -> Dict[str, Any]:
        """Generate a comprehensive benchmark report."""
        report = {
            "summary": {
                "total_benchmarks": len(results),
                "successful_benchmarks": len([r for r in results.values() if r.metrics.error_count == 0]),
                "total_duration_seconds": sum(r.metrics.duration_ms / 1000 for r in results.values()),
                "generated_at": datetime.now(timezone.utc).isoformat(),
            },
            "results": {},
            "performance_analysis": self._analyze_performance(results),
        }

        for name, result in results.items():
            report["results"][name] = {
                "metrics": {
                    "throughput_ops_per_sec": result.metrics.throughput_ops_per_sec,
                    "latency_p95_ms": result.metrics.latency_p95_ms,
                    "memory_peak_mb": result.metrics.memory_peak_mb,
                    "success_rate": result.metrics.success_rate,
                    "error_count": result.metrics.error_count,
                },
                "regression_analysis": self.baseline_manager.check_regression(name, result.metrics),
                "environment": result.environment_info,
            }

        return report

    def _analyze_performance(self, results: Dict[str, BenchmarkResult]) -> Dict[str, Any]:
        """Analyze performance across all benchmarks."""
        analysis = {
            "recommendations": [],
            "warnings": [],
            "highlights": [],
        }

        for name, result in results.items():
            metrics = result.metrics

            # Check for performance issues
            if metrics.success_rate < 0.95:  # Less than 95% success rate
                analysis["warnings"].append(f"{name}: Low success rate ({metrics.success_rate:.1%})")

            if metrics.latency_p95_ms > 1000:  # P95 latency > 1 second
                analysis["warnings"].append(f"{name}: High P95 latency ({metrics.latency_p95_ms:.0f}ms)")

            if metrics.memory_delta_mb > 100:  # Memory growth > 100MB
                analysis["warnings"].append(f"{name}: Significant memory growth ({metrics.memory_delta_mb:.1f}MB)")

            # Highlight good performance
            if metrics.success_rate >= 0.99 and metrics.latency_p95_ms < 100:
                analysis["highlights"].append(f"{name}: Excellent performance (99%+ success, <100ms P95)")

            # Check regression analysis
            regression = self.baseline_manager.check_regression(name, metrics)
            if regression["has_regression"]:
                critical_regressions = [r for r in regression["regressions"] if r["severity"] == "critical"]
                if critical_regressions:
                    analysis["warnings"].append(f"{name}: Critical performance regression detected")

        # Generate recommendations
        if len(analysis["warnings"]) > len(results) * 0.3:  # More than 30% of tests have warnings
            analysis["recommendations"].append("Consider performance optimization - multiple benchmarks show degradation")

        if any("memory growth" in w for w in analysis["warnings"]):
            analysis["recommendations"].append("Investigate memory leaks - significant memory growth detected")

        if any("latency" in w for w in analysis["warnings"]):
            analysis["recommendations"].append("Optimize query performance - high latency detected")

        return analysis


class AutomatedBenchmarkRunner:
    """Automated benchmark runner for CI/CD integration."""

    def __init__(self, config_file: Optional[Path] = None):
        self.config_file = config_file
        self.suite = BenchmarkSuite()
        self._setup_default_benchmarks()

    def _setup_default_benchmarks(self) -> None:
        """Setup default benchmarks for Nova Forge components."""

        # Telemetry overhead benchmark
        def telemetry_overhead_test():
            """Mock telemetry operation."""
            import json
            data = {"event": "test", "timestamp": time.time(), "data": {"key": "value"}}
            json.dumps(data)

        self.suite.register_benchmark(
            BenchmarkConfig(
                name="telemetry_overhead",
                description="Measure telemetry collection overhead",
                iterations=10000,
                warmup_iterations=1000,
            ),
            telemetry_overhead_test
        )

        # Memory allocation benchmark
        def memory_allocation_test():
            """Mock memory allocation test."""
            data = [i for i in range(1000)]
            return len(data)

        self.suite.register_benchmark(
            BenchmarkConfig(
                name="memory_allocation",
                description="Measure memory allocation performance",
                iterations=5000,
                warmup_iterations=500,
            ),
            memory_allocation_test
        )

        # Concurrent operation benchmark
        async def concurrent_operation_test():
            """Mock concurrent operation."""
            await asyncio.sleep(0.001)  # Simulate async work

        self.suite.register_benchmark(
            BenchmarkConfig(
                name="concurrent_operations",
                description="Measure concurrent operation performance",
                iterations=1000,
                warmup_iterations=100,
                concurrent_workers=10,
            ),
            concurrent_operation_test
        )

    async def run(
        self,
        benchmarks: Optional[List[str]] = None,
        update_baselines: bool = False,
        output_file: Optional[Path] = None,
        fail_on_regression: bool = False,
    ) -> bool:
        """Run benchmarks and generate report."""
        logger.info("Starting automated benchmark run")

        try:
            if benchmarks:
                # Run specific benchmarks
                results = {}
                for benchmark_name in benchmarks:
                    result = await self.suite.run_benchmark(benchmark_name, update_baseline=update_baselines)
                    results[benchmark_name] = result
            else:
                # Run all benchmarks
                results = await self.suite.run_all_benchmarks(update_baselines=update_baselines)

            # Generate report
            report = self.suite.generate_report(results)

            # Save report if output file specified
            if output_file:
                with open(output_file, 'w') as f:
                    json.dump(report, f, indent=2, default=str)
                logger.info(f"Report saved to {output_file}")

            # Print summary
            self._print_summary(report)

            # Check for regressions if required
            if fail_on_regression:
                has_critical_regression = any(
                    any(r["severity"] == "critical" for r in result["regression_analysis"].get("regressions", []))
                    for result in report["results"].values()
                    if result["regression_analysis"]["has_regression"]
                )

                if has_critical_regression:
                    logger.error("Critical performance regression detected - failing build")
                    return False

            logger.info("Benchmark run completed successfully")
            return True

        except Exception as e:
            logger.error(f"Benchmark run failed: {e}")
            return False

    def _print_summary(self, report: Dict[str, Any]) -> None:
        """Print benchmark summary to console."""
        print("\n" + "="*60)
        print("NOVA FORGE PERFORMANCE BENCHMARK REPORT")
        print("="*60)

        summary = report["summary"]
        print(f"Total Benchmarks: {summary['total_benchmarks']}")
        print(f"Successful: {summary['successful_benchmarks']}")
        print(f"Total Duration: {summary['total_duration_seconds']:.2f}s")

        print("\nBENCHMARK RESULTS:")
        print("-" * 60)

        for name, result in report["results"].items():
            metrics = result["metrics"]
            regression = result["regression_analysis"]

            status = "✓" if metrics["error_count"] == 0 else "✗"
            regression_status = "⚠" if regression["has_regression"] else "✓"

            print(f"{status} {name:<30} {metrics['throughput_ops_per_sec']:>8.0f} ops/sec  "
                  f"{metrics['latency_p95_ms']:>6.1f}ms P95  {regression_status}")

        analysis = report["performance_analysis"]
        if analysis["warnings"]:
            print("\nWARNINGS:")
            for warning in analysis["warnings"]:
                print(f"  ⚠ {warning}")

        if analysis["recommendations"]:
            print("\nRECOMMENDATIONS:")
            for rec in analysis["recommendations"]:
                print(f"  💡 {rec}")

        if analysis["highlights"]:
            print("\nHIGHLIGHTS:")
            for highlight in analysis["highlights"]:
                print(f"  ⭐ {highlight}")

        print("="*60)


async def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(description="Nova Forge Performance Benchmark Runner")
    parser.add_argument("--benchmarks", nargs="+", help="Specific benchmarks to run")
    parser.add_argument("--update-baselines", action="store_true", help="Update performance baselines")
    parser.add_argument("--output", type=Path, help="Output file for detailed report")
    parser.add_argument("--fail-on-regression", action="store_true", help="Fail if critical regression detected")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")

    args = parser.parse_args()

    # Setup logging
    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(level=level, format="%(asctime)s - %(levelname)s - %(message)s")

    # Run benchmarks
    runner = AutomatedBenchmarkRunner()
    success = await runner.run(
        benchmarks=args.benchmarks,
        update_baselines=args.update_baselines,
        output_file=args.output,
        fail_on_regression=args.fail_on_regression,
    )

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    asyncio.run(main())