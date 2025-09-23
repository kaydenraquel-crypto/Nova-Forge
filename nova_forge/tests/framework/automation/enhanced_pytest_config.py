"""
Enhanced pytest configuration with advanced categorization and parallel execution support.

This module provides comprehensive pytest configuration for Nova Forge's
advanced testing capabilities including parallel execution, smart test selection,
and advanced categorization.
"""

import asyncio
import os
import sys
import time
import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Set, Optional, Union
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

import pytest
import pytest_asyncio
import pytest_xdist
from pytest_benchmark import BenchmarkFixture
from pytest_cov.plugin import CovPlugin

from ..core import TestFramework, TestType, TestPriority, TestStatus


@dataclass
class TestConfiguration:
    """Advanced test configuration settings."""
    # Execution settings
    max_workers: int = 4
    timeout_default: int = 300
    timeout_slow: int = 900
    retry_failed_count: int = 2

    # Categorization settings
    auto_categorize: bool = True
    smart_selection: bool = True
    dependency_aware: bool = True

    # Performance settings
    enable_benchmarks: bool = True
    performance_baseline_file: str = "performance_baselines.json"
    regression_threshold: float = 0.15  # 15% performance regression threshold

    # Coverage settings
    coverage_threshold: float = 0.80
    coverage_fail_under: float = 0.75
    coverage_report_formats: List[str] = None

    # Reporting settings
    generate_html_report: bool = True
    generate_json_report: bool = True
    generate_junit_xml: bool = True
    results_directory: str = "test_results"

    # Quality gates
    enable_quality_gates: bool = True
    quality_gates_config: str = "quality_gates.yaml"

    def __post_init__(self):
        if self.coverage_report_formats is None:
            self.coverage_report_formats = ["html", "term-missing", "json"]


class EnhancedPytestPlugin:
    """Enhanced pytest plugin for advanced test categorization and execution."""

    def __init__(self, config: TestConfiguration):
        self.config = config
        self.test_framework = None
        self.execution_stats = {
            'start_time': None,
            'tests_collected': 0,
            'tests_executed': 0,
            'tests_passed': 0,
            'tests_failed': 0,
            'tests_skipped': 0,
            'performance_tests': 0,
            'flaky_tests': [],
            'slow_tests': []
        }

    def pytest_configure(self, config):
        """Configure pytest with enhanced settings."""
        # Initialize test framework
        framework_config = {
            'results_dir': self.config.results_directory,
            'enable_analytics': True,
            'enable_monitoring': True,
            'max_workers': self.config.max_workers
        }
        self.test_framework = TestFramework(framework_config)
        self.test_framework.initialize()

        # Register custom markers
        self._register_markers(config)

        # Configure parallel execution if enabled
        if self.config.max_workers > 1:
            self._configure_parallel_execution(config)

        # Configure coverage if enabled
        self._configure_coverage(config)

        # Configure benchmarking
        if self.config.enable_benchmarks:
            self._configure_benchmarks(config)

    def _register_markers(self, config):
        """Register custom test markers."""
        markers = [
            "critical: marks tests as critical priority",
            "high: marks tests as high priority",
            "medium: marks tests as medium priority",
            "low: marks tests as low priority",
            "flaky: marks tests as potentially flaky",
            "slow: marks tests as slow running (>5s)",
            "fast: marks tests as fast running (<1s)",
            "database: marks tests requiring database",
            "network: marks tests requiring network access",
            "external_service: marks tests requiring external services",
            "parallel_safe: marks tests safe for parallel execution",
            "parallel_unsafe: marks tests unsafe for parallel execution",
            "gpu: marks tests requiring GPU resources",
            "memory_intensive: marks tests with high memory usage",
            "cpu_intensive: marks tests with high CPU usage",
            "regression: marks regression tests",
            "smoke: marks smoke tests",
            "sanity: marks sanity tests",
            "contract: marks contract tests",
            "mutation: marks mutation tests"
        ]

        for marker in markers:
            config.addinivalue_line("markers", marker)

    def _configure_parallel_execution(self, config):
        """Configure parallel test execution."""
        # Set up xdist for parallel execution
        if not hasattr(config.option, 'numprocesses'):
            config.option.numprocesses = self.config.max_workers

        # Configure load balancing strategy
        config.option.dist = "adaptive"  # Adaptive load balancing

        # Set up shared temporary directory
        config.option.basetemp = Path(self.config.results_directory) / "temp"

    def _configure_coverage(self, config):
        """Configure code coverage collection."""
        if not hasattr(config.option, 'cov'):
            config.option.cov = ["forge_orchestrator"]

        config.option.cov_report = self.config.coverage_report_formats
        config.option.cov_fail_under = self.config.coverage_fail_under

        # Set coverage directory
        coverage_dir = Path(self.config.results_directory) / "coverage"
        config.option.cov_report_dir = str(coverage_dir)

    def _configure_benchmarks(self, config):
        """Configure benchmark testing."""
        # Load performance baselines
        baseline_file = Path(self.config.performance_baseline_file)
        if baseline_file.exists():
            with open(baseline_file, 'r') as f:
                baselines = json.load(f)
            config.benchmark_baselines = baselines
        else:
            config.benchmark_baselines = {}

    def pytest_collection_modifyitems(self, config, items):
        """Modify collected test items with enhanced categorization."""
        self.execution_stats['tests_collected'] = len(items)

        for item in items:
            self._categorize_test(item)
            self._apply_timeouts(item)
            self._check_dependencies(item)

        # Apply smart test selection
        if self.config.smart_selection:
            items[:] = self._smart_test_selection(items)

    def _categorize_test(self, item):
        """Automatically categorize test based on various criteria."""
        if not self.config.auto_categorize:
            return

        # Auto-categorize by file path
        test_path = str(item.fspath)

        if "/unit/" in test_path or "test_unit_" in item.name:
            item.add_marker(pytest.mark.unit)
        elif "/integration/" in test_path or "test_integration_" in item.name:
            item.add_marker(pytest.mark.integration)
        elif "/e2e/" in test_path or "test_e2e_" in item.name:
            item.add_marker(pytest.mark.e2e)
        elif "/performance/" in test_path or "test_performance_" in item.name:
            item.add_marker(pytest.mark.performance)
            self.execution_stats['performance_tests'] += 1

        # Auto-categorize by test patterns
        if "slow" in item.name or "large" in item.name:
            item.add_marker(pytest.mark.slow)
        elif "fast" in item.name or "quick" in item.name:
            item.add_marker(pytest.mark.fast)

        if "database" in item.name or "db" in item.name:
            item.add_marker(pytest.mark.database)

        if "network" in item.name or "api" in item.name:
            item.add_marker(pytest.mark.network)

    def _apply_timeouts(self, item):
        """Apply appropriate timeouts based on test markers."""
        if item.get_closest_marker("slow"):
            item.timeout = self.config.timeout_slow
        elif item.get_closest_marker("performance"):
            item.timeout = self.config.timeout_slow
        else:
            item.timeout = self.config.timeout_default

    def _check_dependencies(self, item):
        """Check and validate test dependencies."""
        if not self.config.dependency_aware:
            return

        # Check for required markers/resources
        if item.get_closest_marker("database"):
            # Verify database connection is available
            pass

        if item.get_closest_marker("network"):
            # Verify network access is available
            pass

        if item.get_closest_marker("gpu"):
            # Verify GPU resources are available
            pass

    def _smart_test_selection(self, items):
        """Implement smart test selection based on various criteria."""
        # Priority-based selection
        priority_order = {
            'critical': 1,
            'high': 2,
            'medium': 3,
            'low': 4
        }

        def get_priority(item):
            for priority in priority_order:
                if item.get_closest_marker(priority):
                    return priority_order[priority]
            return priority_order['medium']  # Default priority

        # Sort by priority, then by estimated execution time
        items.sort(key=lambda item: (get_priority(item), item.timeout))

        return items

    def pytest_runtest_setup(self, item):
        """Setup for each test run with enhanced monitoring."""
        self.execution_stats['tests_executed'] += 1

        # Set up performance monitoring if it's a performance test
        if item.get_closest_marker("performance"):
            item.performance_start = time.perf_counter()

        # Set up memory monitoring for memory-intensive tests
        if item.get_closest_marker("memory_intensive"):
            import psutil
            item.memory_start = psutil.Process().memory_info().rss

    def pytest_runtest_teardown(self, item, nextitem):
        """Teardown after each test run with metric collection."""
        # Collect performance metrics
        if hasattr(item, 'performance_start'):
            duration = time.perf_counter() - item.performance_start
            if duration > 5.0:  # Consider tests >5s as slow
                self.execution_stats['slow_tests'].append({
                    'test_id': item.nodeid,
                    'duration': duration
                })

        # Collect memory metrics
        if hasattr(item, 'memory_start'):
            import psutil
            memory_delta = psutil.Process().memory_info().rss - item.memory_start
            if memory_delta > 100 * 1024 * 1024:  # >100MB memory increase
                logging.warning(f"High memory usage in test {item.nodeid}: {memory_delta / 1024 / 1024:.2f}MB")

    @pytest.hookimpl(tryfirst=True, hookwrapper=True)
    def pytest_runtest_makereport(self, item, call):
        """Create enhanced test reports."""
        outcome = yield
        report = outcome.get_result()

        # Update execution statistics
        if call.when == "call":
            if report.passed:
                self.execution_stats['tests_passed'] += 1
            elif report.failed:
                self.execution_stats['tests_failed'] += 1

                # Check for flaky test patterns
                if self._is_potentially_flaky(report):
                    self.execution_stats['flaky_tests'].append({
                        'test_id': item.nodeid,
                        'error': str(report.longrepr)
                    })
            elif report.skipped:
                self.execution_stats['tests_skipped'] += 1

        # Add enhanced metadata to report
        if hasattr(item, 'timeout'):
            report.test_timeout = item.timeout

        # Add performance data
        if hasattr(item, 'performance_start') and call.when == "call":
            report.test_duration = time.perf_counter() - item.performance_start

    def _is_potentially_flaky(self, report):
        """Detect potentially flaky tests based on error patterns."""
        if not report.longrepr:
            return False

        error_text = str(report.longrepr).lower()
        flaky_patterns = [
            "timeout", "connection", "network", "race condition",
            "timing", "async", "concurrent", "random"
        ]

        return any(pattern in error_text for pattern in flaky_patterns)

    def pytest_sessionfinish(self, session, exitstatus):
        """Generate comprehensive test session report."""
        self.execution_stats['end_time'] = time.time()

        # Generate detailed report
        report_data = {
            'session_info': {
                'start_time': self.execution_stats.get('start_time'),
                'end_time': self.execution_stats.get('end_time'),
                'total_duration': self.execution_stats.get('end_time', 0) - self.execution_stats.get('start_time', 0),
                'exit_status': exitstatus
            },
            'test_stats': self.execution_stats,
            'configuration': asdict(self.config),
            'environment': {
                'python_version': sys.version,
                'platform': sys.platform,
                'pytest_version': pytest.__version__
            }
        }

        # Save report
        results_dir = Path(self.config.results_directory)
        results_dir.mkdir(exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = results_dir / f"test_session_report_{timestamp}.json"

        with open(report_file, 'w') as f:
            json.dump(report_data, f, indent=2, default=str)

        # Print summary
        self._print_session_summary()

    def _print_session_summary(self):
        """Print enhanced session summary."""
        stats = self.execution_stats
        print(f"\n{'='*60}")
        print("ENHANCED TEST SESSION SUMMARY")
        print(f"{'='*60}")
        print(f"Tests collected: {stats['tests_collected']}")
        print(f"Tests executed:  {stats['tests_executed']}")
        print(f"Tests passed:    {stats['tests_passed']}")
        print(f"Tests failed:    {stats['tests_failed']}")
        print(f"Tests skipped:   {stats['tests_skipped']}")
        print(f"Performance tests: {stats['performance_tests']}")

        if stats['slow_tests']:
            print(f"\nSlow tests ({len(stats['slow_tests'])}):")
            for test in stats['slow_tests'][:5]:  # Show top 5
                print(f"  {test['test_id']}: {test['duration']:.2f}s")

        if stats['flaky_tests']:
            print(f"\nPotentially flaky tests ({len(stats['flaky_tests'])}):")
            for test in stats['flaky_tests'][:3]:  # Show top 3
                print(f"  {test['test_id']}")

        print(f"{'='*60}")


# Configuration factory
def create_enhanced_config(**overrides) -> TestConfiguration:
    """Create enhanced test configuration with optional overrides."""
    config = TestConfiguration()

    # Apply overrides
    for key, value in overrides.items():
        if hasattr(config, key):
            setattr(config, key, value)

    return config


# Pytest plugin registration
def pytest_configure(config):
    """Register the enhanced pytest plugin."""
    if not hasattr(config, '_enhanced_plugin'):
        test_config = create_enhanced_config()
        plugin = EnhancedPytestPlugin(test_config)
        config.pluginmanager.register(plugin, name="enhanced_plugin")
        config._enhanced_plugin = plugin


# Convenience fixtures for enhanced testing
@pytest.fixture(scope="session")
def enhanced_config():
    """Provide enhanced test configuration."""
    return create_enhanced_config()


@pytest.fixture
def performance_baseline():
    """Load performance baseline data."""
    baseline_file = Path("performance_baselines.json")
    if baseline_file.exists():
        with open(baseline_file, 'r') as f:
            return json.load(f)
    return {}


@pytest.fixture
def benchmark_runner(benchmark: BenchmarkFixture, performance_baseline):
    """Enhanced benchmark runner with regression detection."""
    def run_benchmark(func, *args, baseline_key=None, **kwargs):
        result = benchmark(func, *args, **kwargs)

        if baseline_key and baseline_key in performance_baseline:
            baseline_time = performance_baseline[baseline_key]['mean']
            current_time = result.stats['mean']
            regression = (current_time - baseline_time) / baseline_time

            if regression > 0.15:  # 15% regression threshold
                pytest.fail(f"Performance regression detected: {regression:.1%} slower than baseline")

        return result

    return run_benchmark


# Test categorization decorators
def critical(func):
    """Mark test as critical priority."""
    return pytest.mark.critical(func)


def high_priority(func):
    """Mark test as high priority."""
    return pytest.mark.high(func)


def slow_test(func):
    """Mark test as slow running."""
    return pytest.mark.slow(func)


def parallel_safe(func):
    """Mark test as safe for parallel execution."""
    return pytest.mark.parallel_safe(func)


def requires_database(func):
    """Mark test as requiring database."""
    return pytest.mark.database(func)


def performance_test(func):
    """Mark test as performance test."""
    return pytest.mark.performance(func)