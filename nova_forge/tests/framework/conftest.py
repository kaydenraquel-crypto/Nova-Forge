"""
Pytest configuration and fixtures for the Nova Forge test automation framework.

Provides integration between the custom test framework and pytest,
including fixtures, markers, and hooks.
"""

import asyncio
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, Generator, List

import pytest
from faker import Faker

from .core import TestFramework, TestManager, TestMetadata, TestType, TestPriority
from .generators import TestDataFactory
from .orchestration import TestOrchestrator, ExecutionConfig
from .analytics import TestAnalytics


# Configure pytest for async support
pytest_plugins = ["pytest_asyncio"]


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def test_framework() -> TestFramework:
    """Provide test framework instance."""
    config = {
        'results_dir': 'test_results',
        'enable_analytics': True,
        'enable_monitoring': True
    }
    framework = TestFramework(config)
    framework.initialize()
    return framework


@pytest.fixture(scope="session")
def test_orchestrator(tmp_path_factory) -> TestOrchestrator:
    """Provide test orchestrator instance."""
    results_dir = tmp_path_factory.mktemp("orchestrator_results")
    config = ExecutionConfig(
        max_workers=2,  # Limit for testing
        timeout=60.0,   # Shorter timeout for tests
        generate_reports=True
    )
    return TestOrchestrator(config, results_dir)


@pytest.fixture(scope="session")
def test_data_factory() -> TestDataFactory:
    """Provide test data factory instance."""
    return TestDataFactory(seed=42)  # Fixed seed for reproducible tests


@pytest.fixture(scope="session")
def test_analytics(tmp_path_factory) -> TestAnalytics:
    """Provide test analytics instance."""
    analytics_dir = tmp_path_factory.mktemp("analytics")
    return TestAnalytics(analytics_dir)


@pytest.fixture
def sample_test_metadata() -> TestMetadata:
    """Provide sample test metadata."""
    from datetime import datetime, timezone

    return TestMetadata(
        test_id="test.sample.example",
        name="sample_test",
        description="A sample test for framework testing",
        test_type=TestType.UNIT,
        priority=TestPriority.MEDIUM,
        tags={"unit", "sample"},
        requirements=["python>=3.8"],
        capabilities=["basic_testing"],
        dependencies=[],
        estimated_duration=1.0,
        author="framework",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
        version="1.0.0"
    )


@pytest.fixture
def test_execution_context(tmp_path):
    """Provide test execution context."""
    from .orchestration import ExecutionContext, ExecutionConfig
    from datetime import datetime, timezone
    import uuid

    return ExecutionContext(
        execution_id=f"test_{uuid.uuid4().hex[:8]}",
        start_time=datetime.now(timezone.utc),
        config=ExecutionConfig(),
        environment=dict(os.environ),
        metadata={"test_run": True},
        artifacts_dir=tmp_path / "artifacts",
        temp_dir=tmp_path / "temp"
    )


@pytest.fixture
def mock_test_results(test_data_factory):
    """Provide mock test results for testing analytics."""
    from .core import TestResult, TestStatus
    from datetime import datetime, timezone, timedelta

    results = []
    base_time = datetime.now(timezone.utc)

    for i in range(20):
        status = TestStatus.PASSED if i % 4 != 0 else TestStatus.FAILED
        duration = test_data_factory.faker.random.uniform(0.5, 5.0)

        result = TestResult(
            test_id=f"test_case_{i}",
            status=status,
            duration=duration,
            start_time=base_time + timedelta(minutes=i),
            end_time=base_time + timedelta(minutes=i, seconds=duration),
            output="Test completed",
            error="Test failed" if status == TestStatus.FAILED else None
        )
        results.append(result)

    return results


@pytest.fixture
def database_test_data(test_data_factory):
    """Generate database test data."""
    return {
        'tasks': test_data_factory.generate_task_data(5),
        'agents': test_data_factory.generate_agent_data(3),
        'workflows': test_data_factory.generate_workflow_data(2)
    }


@pytest.fixture
def performance_baseline():
    """Provide performance baseline data."""
    return {
        'response_time_p95': 2000,  # ms
        'throughput_rps': 50,
        'error_rate_max': 0.05,
        'cpu_usage_max': 80,
        'memory_usage_max': 75
    }


@pytest.fixture(autouse=True)
def setup_test_environment():
    """Setup test environment before each test."""
    # Set test environment variables
    original_env = os.environ.copy()
    os.environ.update({
        'FORGE_ENV': 'testing',
        'FORGE_LOG_LEVEL': 'DEBUG',
        'FORGE_USE_SIMULATED_CONNECTORS': 'true'
    })

    yield

    # Restore original environment
    os.environ.clear()
    os.environ.update(original_env)


# Pytest hooks for framework integration
def pytest_configure(config):
    """Configure pytest with custom markers and settings."""
    # Register custom markers
    config.addinivalue_line(
        "markers", "framework: marks tests as framework tests"
    )
    config.addinivalue_line(
        "markers", "analytics: marks tests for analytics functionality"
    )
    config.addinivalue_line(
        "markers", "orchestration: marks tests for orchestration functionality"
    )
    config.addinivalue_line(
        "markers", "generators: marks tests for test generation functionality"
    )
    config.addinivalue_line(
        "markers", "selectors: marks tests for test selection functionality"
    )


def pytest_collection_modifyitems(config, items):
    """Modify collected test items."""
    # Add markers based on test location
    for item in items:
        if "framework" in str(item.fspath):
            item.add_marker(pytest.mark.framework)

        if "analytics" in item.name:
            item.add_marker(pytest.mark.analytics)

        if "orchestration" in item.name:
            item.add_marker(pytest.mark.orchestration)


def pytest_runtest_setup(item):
    """Setup for each test run."""
    # Add test metadata if using framework decorators
    if hasattr(item.function, '_test_metadata'):
        metadata = item.function._test_metadata
        item.user_properties.append(('test_metadata', metadata.to_dict()))


def pytest_runtest_teardown(item, nextitem):
    """Teardown after each test run."""
    # Cleanup temporary files if created
    pass


def pytest_sessionstart(session):
    """Called after the Session object has been created."""
    session.test_framework_stats = {
        'start_time': asyncio.get_event_loop().time(),
        'tests_run': 0,
        'tests_passed': 0,
        'tests_failed': 0
    }


def pytest_sessionfinish(session, exitstatus):
    """Called after whole test run finished."""
    stats = getattr(session, 'test_framework_stats', {})
    if stats:
        print(f"\nFramework Test Summary:")
        print(f"Tests run: {stats['tests_run']}")
        print(f"Tests passed: {stats['tests_passed']}")
        print(f"Tests failed: {stats['tests_failed']}")


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Create test report with framework integration."""
    outcome = yield
    report = outcome.get_result()

    # Add framework-specific data to report
    if hasattr(item, 'user_properties'):
        test_metadata = next((prop[1] for prop in item.user_properties
                            if prop[0] == 'test_metadata'), None)
        if test_metadata:
            report.test_metadata = test_metadata

    # Update session stats
    if hasattr(item.session, 'test_framework_stats'):
        stats = item.session.test_framework_stats
        if call.when == "call":
            stats['tests_run'] += 1
            if report.passed:
                stats['tests_passed'] += 1
            elif report.failed:
                stats['tests_failed'] += 1


# Additional utility fixtures
@pytest.fixture
def temp_config_file(tmp_path):
    """Create temporary configuration file."""
    config = {
        'framework': {
            'max_workers': 4,
            'timeout': 300,
            'retry_count': 2,
            'enable_analytics': True
        },
        'execution': {
            'mode': 'adaptive',
            'failure_strategy': 'continue',
            'collect_artifacts': True
        },
        'reporting': {
            'formats': ['json', 'html'],
            'include_metrics': True,
            'generate_charts': True
        }
    }

    config_file = tmp_path / "test_config.json"
    with open(config_file, 'w') as f:
        json.dump(config, f, indent=2)

    return config_file


@pytest.fixture
def mock_external_service():
    """Mock external service for testing."""
    class MockService:
        def __init__(self):
            self.calls = []
            self.responses = {}

        def add_response(self, endpoint, response):
            self.responses[endpoint] = response

        async def call(self, endpoint, data=None):
            self.calls.append({'endpoint': endpoint, 'data': data})
            return self.responses.get(endpoint, {'status': 'ok'})

    return MockService()


@pytest.fixture
def performance_monitor():
    """Performance monitoring fixture."""
    import time
    import psutil

    class PerformanceMonitor:
        def __init__(self):
            self.start_time = None
            self.start_memory = None
            self.metrics = {}

        def start(self):
            self.start_time = time.time()
            self.start_memory = psutil.Process().memory_info().rss

        def stop(self):
            if self.start_time:
                self.metrics['duration'] = time.time() - self.start_time
                self.metrics['memory_delta'] = (
                    psutil.Process().memory_info().rss - self.start_memory
                )

        def get_metrics(self):
            return self.metrics.copy()

    return PerformanceMonitor()


# Framework integration markers
framework_test = pytest.mark.framework
analytics_test = pytest.mark.analytics
orchestration_test = pytest.mark.orchestration
generators_test = pytest.mark.generators
selectors_test = pytest.mark.selectors