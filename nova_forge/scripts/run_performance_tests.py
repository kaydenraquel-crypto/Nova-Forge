#!/usr/bin/env python3
"""Performance Test Runner Script for Nova Forge.

This script provides a unified interface for running performance tests
locally or in CI/CD environments with comprehensive reporting.
"""

import argparse
import asyncio
import json
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

# Add the backend path to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend" / "forge_orchestrator"))

from tests.performance.benchmarks.latency_benchmark import LatencyBenchmarker
from tests.performance.benchmarks.throughput_benchmark import ThroughputBenchmarker
from tests.performance.benchmarks.resource_usage_benchmark import ResourceUsageBenchmarker
from tests.performance.load_tests.api_load_test import APILoadTester
from tests.performance.load_tests.agent_concurrency_test import AgentConcurrencyTester
from tests.performance.load_tests.workflow_stress_test import WorkflowStressTester
from tests.performance.reports.performance_report import PerformanceReporter
from tests.performance.reports.trend_analysis import TrendAnalyzer


def setup_logging(log_level: str = "INFO") -> logging.Logger:
    """Setup logging configuration."""
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('performance_tests.log')
        ]
    )
    return logging.getLogger("performance_runner")


class PerformanceTestRunner:
    """Unified performance test runner."""

    def __init__(
        self,
        base_url: str = "http://localhost:8100",
        output_dir: Path = Path("performance_results"),
        logger: Optional[logging.Logger] = None
    ):
        """Initialize performance test runner."""
        self.base_url = base_url
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.logger = logger or logging.getLogger("performance_runner")

        # Initialize test components
        self.latency_benchmarker = LatencyBenchmarker(base_url)
        self.throughput_benchmarker = ThroughputBenchmarker(base_url)
        self.resource_benchmarker = ResourceUsageBenchmarker()
        self.api_load_tester = APILoadTester(base_url)
        self.concurrency_tester = AgentConcurrencyTester(base_url)
        self.stress_tester = WorkflowStressTester(base_url)
        self.reporter = PerformanceReporter(self.output_dir / "reports")
        self.trend_analyzer = TrendAnalyzer(self.output_dir / "data")

        # Test configuration
        self.test_configs = {
            "quick": {
                "latency_iterations": 20,
                "throughput_duration": 30,
                "load_test_duration": 60,
                "stress_test_duration": 60,
                "resource_test_duration": 30,
            },
            "standard": {
                "latency_iterations": 50,
                "throughput_duration": 60,
                "load_test_duration": 300,
                "stress_test_duration": 300,
                "resource_test_duration": 120,
            },
            "comprehensive": {
                "latency_iterations": 100,
                "throughput_duration": 120,
                "load_test_duration": 600,
                "stress_test_duration": 600,
                "resource_test_duration": 300,
            }
        }

    async def run_latency_tests(self, config: Dict) -> Dict:
        """Run latency benchmarks."""
        self.logger.info("Running latency benchmarks...")

        results = {}

        # Run individual benchmarks
        benchmarks = [
            ("health_check", self.latency_benchmarker.benchmark_health_check),
            ("task_creation", self.latency_benchmarker.benchmark_task_creation),
            ("workflow_creation", self.latency_benchmarker.benchmark_workflow_creation),
            ("agent_connection", self.latency_benchmarker.benchmark_agent_connection),
            ("system_metrics", self.latency_benchmarker.benchmark_system_metrics),
            ("database_query", self.latency_benchmarker.benchmark_database_query),
        ]

        for name, benchmark_func in benchmarks:
            try:
                result = await benchmark_func(config["latency_iterations"])
                results[name] = result
                self.logger.info(f"✅ {name}: {result.mean_latency_ms:.1f}ms mean, {result.p95_latency_ms:.1f}ms P95")
            except Exception as e:
                self.logger.error(f"❌ {name} failed: {e}")
                results[name] = None

        return results

    async def run_throughput_tests(self, config: Dict) -> Dict:
        """Run throughput benchmarks."""
        self.logger.info("Running throughput benchmarks...")

        results = {}
        duration = config["throughput_duration"]

        # Run throughput benchmarks
        benchmarks = [
            ("health_check", self.throughput_benchmarker.benchmark_health_check_throughput, 50),
            ("task_listing", self.throughput_benchmarker.benchmark_task_listing_throughput, 30),
            ("task_creation", self.throughput_benchmarker.benchmark_task_creation_throughput, 20),
            ("metrics", self.throughput_benchmarker.benchmark_metrics_throughput, 40),
            ("mixed_workload", self.throughput_benchmarker.benchmark_mixed_workload_throughput, 50),
        ]

        for name, benchmark_func, max_concurrent in benchmarks:
            try:
                result = await benchmark_func(duration, max_concurrent)
                results[name] = result
                self.logger.info(f"✅ {name}: {result.average_rps:.1f} RPS avg, {result.peak_rps:.1f} RPS peak")
            except Exception as e:
                self.logger.error(f"❌ {name} failed: {e}")
                results[name] = None

        return results

    async def run_load_tests(self, config: Dict) -> Dict:
        """Run API load tests."""
        self.logger.info("Running API load tests...")

        results = {}

        # Run load tests with different intensities
        tests = [
            ("light_load", self.api_load_tester.run_light_load_test),
            ("medium_load", self.api_load_tester.run_medium_load_test),
        ]

        # Add heavy load only for comprehensive tests
        if config.get("load_test_duration", 0) >= 300:
            tests.append(("heavy_load", self.api_load_tester.run_heavy_load_test))

        for name, test_func in tests:
            try:
                result = await test_func()
                results[name] = result
                self.logger.info(f"✅ {name}: {result.total_requests} requests, {result.error_rate:.2%} error rate")
            except Exception as e:
                self.logger.error(f"❌ {name} failed: {e}")
                results[name] = None

        return results

    async def run_concurrency_tests(self, config: Dict) -> Dict:
        """Run agent concurrency tests."""
        self.logger.info("Running agent concurrency tests...")

        results = {}

        # Run concurrency scenarios
        scenarios = [
            "independent_processing",
            "collaborative_workflow",
            "parallel_execution",
        ]

        for scenario in scenarios:
            try:
                result = await self.concurrency_tester.run_concurrency_test(scenario)
                results[scenario] = result
                self.logger.info(f"✅ {scenario}: {result.total_tasks_created} tasks, {result.peak_concurrent_agents} peak agents")
            except Exception as e:
                self.logger.error(f"❌ {scenario} failed: {e}")
                results[scenario] = None

        return results

    async def run_stress_tests(self, config: Dict) -> Dict:
        """Run workflow stress tests."""
        self.logger.info("Running workflow stress tests...")

        results = {}

        # Get stress test configurations
        from tests.performance.load_tests.workflow_stress_test import (
            get_gradual_stress_config,
            get_spike_stress_config
        )

        tests = [
            ("gradual_stress", get_gradual_stress_config),
            ("spike_stress", get_spike_stress_config),
        ]

        for name, config_func in tests:
            try:
                stress_config = config_func()
                # Adjust duration for test type
                stress_config.total_duration_seconds = min(
                    stress_config.total_duration_seconds,
                    config["stress_test_duration"]
                )

                result = await self.stress_tester.run_stress_test(stress_config)
                results[name] = result
                self.logger.info(f"✅ {name}: {result.total_workflows_created} workflows, {result.peak_concurrent_workflows} peak")
            except Exception as e:
                self.logger.error(f"❌ {name} failed: {e}")
                results[name] = None

        return results

    async def run_resource_tests(self, config: Dict) -> Dict:
        """Run resource usage benchmarks."""
        self.logger.info("Running resource usage benchmarks...")

        results = {}
        duration = config["resource_test_duration"]

        # Run resource benchmarks
        benchmarks = [
            ("idle", self.resource_benchmarker.benchmark_idle_resources),
            ("cpu_intensive", self.resource_benchmarker.benchmark_cpu_intensive_workload),
        ]

        # Add memory intensive only for longer tests
        if duration >= 120:
            benchmarks.append(("memory_intensive", self.resource_benchmarker.benchmark_memory_intensive_workload))

        for name, benchmark_func in benchmarks:
            try:
                result = await benchmark_func(duration)
                results[name] = result
                self.logger.info(f"✅ {name}: {result.peak_cpu_percent:.1f}% CPU, {result.peak_memory_percent:.1f}% memory")
            except Exception as e:
                self.logger.error(f"❌ {name} failed: {e}")
                results[name] = None

        return results

    async def run_test_suite(self, suite_type: str = "standard", tests: Optional[List[str]] = None) -> Dict:
        """Run a complete test suite."""
        if suite_type not in self.test_configs:
            raise ValueError(f"Unknown test suite: {suite_type}. Available: {list(self.test_configs.keys())}")

        config = self.test_configs[suite_type]
        self.logger.info(f"Running {suite_type} test suite...")

        start_time = time.time()
        all_results = {}

        # Define test runners
        test_runners = {
            "latency": self.run_latency_tests,
            "throughput": self.run_throughput_tests,
            "load": self.run_load_tests,
            "concurrency": self.run_concurrency_tests,
            "stress": self.run_stress_tests,
            "resource": self.run_resource_tests,
        }

        # Run specified tests or all tests
        if tests is None:
            tests = list(test_runners.keys())

        for test_type in tests:
            if test_type in test_runners:
                try:
                    self.logger.info(f"Starting {test_type} tests...")
                    test_start = time.time()

                    results = await test_runners[test_type](config)
                    all_results[test_type] = results

                    test_duration = time.time() - test_start
                    self.logger.info(f"Completed {test_type} tests in {test_duration:.1f}s")

                except Exception as e:
                    self.logger.error(f"Test suite {test_type} failed: {e}")
                    all_results[test_type] = {"error": str(e)}

        total_duration = time.time() - start_time
        self.logger.info(f"Test suite completed in {total_duration:.1f}s")

        # Generate reports
        await self.generate_reports(all_results, suite_type)

        return all_results

    async def generate_reports(self, results: Dict, suite_type: str) -> None:
        """Generate comprehensive performance reports."""
        self.logger.info("Generating performance reports...")

        try:
            # Convert results to report format
            latency_results = []
            throughput_results = []
            resource_results = []
            load_test_results = []

            # Extract results by type
            if "latency" in results:
                for name, result in results["latency"].items():
                    if result:
                        latency_results.append(result)

            if "throughput" in results:
                for name, result in results["throughput"].items():
                    if result:
                        throughput_results.append(result)

            if "resource" in results:
                for name, result in results["resource"].items():
                    if result:
                        resource_results.append(result)

            if "load" in results:
                for name, result in results["load"].items():
                    if result:
                        load_test_results.append(result)

            # Generate comprehensive report
            report = self.reporter.generate_comprehensive_report(
                latency_results=latency_results,
                throughput_results=throughput_results,
                resource_results=resource_results,
                load_test_results=load_test_results,
                report_format="html"
            )

            # Save raw results
            results_file = self.output_dir / f"results_{suite_type}_{int(time.time())}.json"
            with open(results_file, 'w') as f:
                # Convert datetime objects and other non-serializable objects
                serializable_results = self._make_serializable(results)
                json.dump(serializable_results, f, indent=2)

            # Generate trend analysis if enough historical data
            if len(self.trend_analyzer.historical_data) >= 5:
                trend_result = self.trend_analyzer.analyze_trends()
                trend_file = self.output_dir / f"trend_analysis_{int(time.time())}.json"
                self.trend_analyzer.export_analysis_report(trend_result, trend_file)

            self.logger.info("Reports generated successfully")

        except Exception as e:
            self.logger.error(f"Failed to generate reports: {e}")

    def _make_serializable(self, obj):
        """Convert object to JSON-serializable format."""
        if hasattr(obj, '__dict__'):
            return {k: self._make_serializable(v) for k, v in obj.__dict__.items()}
        elif isinstance(obj, dict):
            return {k: self._make_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._make_serializable(v) for v in obj]
        elif isinstance(obj, datetime):
            return obj.isoformat()
        elif hasattr(obj, 'isoformat'):  # Other datetime-like objects
            return obj.isoformat()
        else:
            return obj

    def check_system_health(self) -> bool:
        """Check if the system is ready for performance testing."""
        self.logger.info("Checking system health...")

        try:
            import requests

            # Check Nova Forge service
            response = requests.get(f"{self.base_url}/health", timeout=10)
            if response.status_code != 200:
                self.logger.error(f"Nova Forge service not healthy: {response.status_code}")
                return False

            # Check system resources
            import psutil

            cpu_percent = psutil.cpu_percent(interval=1)
            memory_percent = psutil.virtual_memory().percent
            disk_percent = psutil.disk_usage('/').percent

            self.logger.info(f"System resources: CPU {cpu_percent:.1f}%, Memory {memory_percent:.1f}%, Disk {disk_percent:.1f}%")

            if cpu_percent > 80:
                self.logger.warning("High CPU usage detected - test results may be affected")
            if memory_percent > 80:
                self.logger.warning("High memory usage detected - test results may be affected")
            if disk_percent > 90:
                self.logger.warning("Low disk space - may affect test execution")

            self.logger.info("✅ System health check passed")
            return True

        except Exception as e:
            self.logger.error(f"System health check failed: {e}")
            return False


async def main():
    """Main entry point for performance test runner."""
    parser = argparse.ArgumentParser(description="Nova Forge Performance Test Runner")

    parser.add_argument(
        "--suite",
        choices=["quick", "standard", "comprehensive"],
        default="standard",
        help="Test suite to run"
    )

    parser.add_argument(
        "--tests",
        nargs="+",
        choices=["latency", "throughput", "load", "concurrency", "stress", "resource"],
        help="Specific tests to run (default: all)"
    )

    parser.add_argument(
        "--base-url",
        default="http://localhost:8100",
        help="Base URL for Nova Forge service"
    )

    parser.add_argument(
        "--output-dir",
        default="performance_results",
        help="Output directory for results"
    )

    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Logging level"
    )

    parser.add_argument(
        "--skip-health-check",
        action="store_true",
        help="Skip system health check"
    )

    args = parser.parse_args()

    # Setup logging
    logger = setup_logging(args.log_level)

    # Initialize test runner
    runner = PerformanceTestRunner(
        base_url=args.base_url,
        output_dir=Path(args.output_dir),
        logger=logger
    )

    # Check system health
    if not args.skip_health_check:
        if not runner.check_system_health():
            logger.error("System health check failed. Use --skip-health-check to override.")
            sys.exit(1)

    try:
        # Run test suite
        results = await runner.run_test_suite(
            suite_type=args.suite,
            tests=args.tests
        )

        # Print summary
        print("\n" + "="*50)
        print("PERFORMANCE TEST SUMMARY")
        print("="*50)

        total_tests = 0
        failed_tests = 0

        for test_type, test_results in results.items():
            if isinstance(test_results, dict) and "error" not in test_results:
                type_total = len(test_results)
                type_failed = sum(1 for r in test_results.values() if r is None)
                total_tests += type_total
                failed_tests += type_failed

                status = "✅ PASSED" if type_failed == 0 else f"❌ {type_failed}/{type_total} FAILED"
                print(f"{test_type.upper():<12} {status}")
            else:
                total_tests += 1
                failed_tests += 1
                print(f"{test_type.upper():<12} ❌ FAILED")

        print("-" * 50)
        success_rate = ((total_tests - failed_tests) / total_tests * 100) if total_tests > 0 else 0
        print(f"OVERALL: {success_rate:.1f}% ({total_tests - failed_tests}/{total_tests} passed)")

        if failed_tests > 0:
            print(f"\n⚠️  {failed_tests} test(s) failed. Check logs for details.")
            sys.exit(1)
        else:
            print("\n🎉 All performance tests passed!")

    except KeyboardInterrupt:
        logger.info("Performance tests interrupted by user")
        sys.exit(130)
    except Exception as e:
        logger.error(f"Performance test suite failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())