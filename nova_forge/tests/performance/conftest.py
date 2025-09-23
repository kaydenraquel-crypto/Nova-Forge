"""Pytest configuration for Nova Forge performance tests."""

import asyncio
import os
import pytest
import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent.parent.parent / "backend" / "forge_orchestrator"
sys.path.insert(0, str(backend_path))


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def base_url():
    """Base URL for Nova Forge service."""
    return os.environ.get("NOVA_FORGE_URL", "http://localhost:8100")


@pytest.fixture(scope="session")
def test_duration_override():
    """Override test duration from environment."""
    duration_env = os.environ.get("TEST_DURATION_MINUTES")
    if duration_env:
        return int(duration_env) * 60  # Convert to seconds
    return None


@pytest.fixture(scope="session")
def performance_thresholds():
    """Performance thresholds for tests."""
    return {
        "latency_p95_ms": float(os.environ.get("PERFORMANCE_THRESHOLD_P95_MS", "2000")),
        "latency_p99_ms": float(os.environ.get("PERFORMANCE_THRESHOLD_P99_MS", "5000")),
        "throughput_rps": float(os.environ.get("PERFORMANCE_THRESHOLD_RPS", "50")),
        "error_rate": float(os.environ.get("PERFORMANCE_THRESHOLD_ERROR_RATE", "0.05")),
        "cpu_percent": float(os.environ.get("PERFORMANCE_THRESHOLD_CPU", "80")),
        "memory_percent": float(os.environ.get("PERFORMANCE_THRESHOLD_MEMORY", "75")),
    }


@pytest.fixture(scope="function")
def temp_baseline_dir(tmp_path):
    """Temporary directory for baseline files during testing."""
    return tmp_path / "baselines"


@pytest.fixture(scope="function")
def temp_reports_dir(tmp_path):
    """Temporary directory for reports during testing."""
    return tmp_path / "reports"


def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )
    config.addinivalue_line(
        "markers", "benchmark: marks tests as benchmarks"
    )
    config.addinivalue_line(
        "markers", "integration: marks tests as integration tests"
    )
    config.addinivalue_line(
        "markers", "stress: marks tests as stress tests"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers based on test names."""
    for item in items:
        # Add markers based on test file/function names
        if "stress" in item.nodeid:
            item.add_marker(pytest.mark.stress)
        if "benchmark" in item.nodeid:
            item.add_marker(pytest.mark.benchmark)
        if any(slow_indicator in item.nodeid for slow_indicator in ["endurance", "comprehensive", "heavy"]):
            item.add_marker(pytest.mark.slow)


def pytest_runtest_setup(item):
    """Setup function run before each test."""
    # Skip slow tests if running quick suite
    if "quick" in os.environ.get("PYTEST_CURRENT_TEST", "") and item.get_closest_marker("slow"):
        pytest.skip("Skipping slow test in quick mode")


@pytest.fixture(autouse=True)
def setup_test_environment():
    """Setup test environment before each test."""
    # Ensure required environment variables are set
    if not os.environ.get("NOVA_FORGE_URL"):
        os.environ["NOVA_FORGE_URL"] = "http://localhost:8100"

    # Set default test configuration
    if not os.environ.get("TEST_MODE"):
        os.environ["TEST_MODE"] = "performance"

    yield

    # Cleanup after test if needed
    pass


@pytest.fixture(scope="session")
def check_service_health(base_url):
    """Check if Nova Forge service is healthy before running tests."""
    import requests
    import time

    max_retries = 5
    retry_delay = 2

    for attempt in range(max_retries):
        try:
            response = requests.get(f"{base_url}/health", timeout=10)
            if response.status_code == 200:
                return True
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"Service health check failed (attempt {attempt + 1}): {e}")
                time.sleep(retry_delay)
            else:
                pytest.fail(f"Nova Forge service not available at {base_url}")

    return False


# Performance test utilities
@pytest.fixture
def assert_performance_thresholds():
    """Utility function to assert performance thresholds."""
    def _assert_thresholds(result, thresholds):
        """Assert that performance results meet thresholds."""
        if hasattr(result, 'p95_latency_ms') and result.p95_latency_ms:
            assert result.p95_latency_ms <= thresholds["latency_p95_ms"], \
                f"P95 latency {result.p95_latency_ms:.1f}ms exceeds threshold {thresholds['latency_p95_ms']:.1f}ms"

        if hasattr(result, 'p99_latency_ms') and result.p99_latency_ms:
            assert result.p99_latency_ms <= thresholds["latency_p99_ms"], \
                f"P99 latency {result.p99_latency_ms:.1f}ms exceeds threshold {thresholds['latency_p99_ms']:.1f}ms"

        if hasattr(result, 'average_rps') and result.average_rps:
            assert result.average_rps >= thresholds["throughput_rps"], \
                f"Throughput {result.average_rps:.1f} RPS below threshold {thresholds['throughput_rps']:.1f} RPS"

        if hasattr(result, 'error_rate') and result.error_rate is not None:
            assert result.error_rate <= thresholds["error_rate"], \
                f"Error rate {result.error_rate:.2%} exceeds threshold {thresholds['error_rate']:.2%}"

        if hasattr(result, 'peak_cpu_percent') and result.peak_cpu_percent:
            assert result.peak_cpu_percent <= thresholds["cpu_percent"], \
                f"Peak CPU {result.peak_cpu_percent:.1f}% exceeds threshold {thresholds['cpu_percent']:.1f}%"

        if hasattr(result, 'peak_memory_percent') and result.peak_memory_percent:
            assert result.peak_memory_percent <= thresholds["memory_percent"], \
                f"Peak memory {result.peak_memory_percent:.1f}% exceeds threshold {thresholds['memory_percent']:.1f}%"

    return _assert_thresholds


# Skip tests if dependencies are missing
def pytest_runtest_setup(item):
    """Skip tests if required dependencies are not available."""
    try:
        # Check for required packages
        import numpy
        import scipy
        import sklearn
        import matplotlib
        import seaborn
        import pandas
    except ImportError as e:
        if any(marker in item.keywords for marker in ["benchmark", "analysis", "reporting"]):
            pytest.skip(f"Required dependency not available: {e}")


# Custom pytest hooks for performance testing
def pytest_report_header(config):
    """Add custom header to pytest report."""
    import platform
    import psutil

    return [
        f"Nova Forge Performance Tests",
        f"Platform: {platform.system()} {platform.release()}",
        f"Python: {platform.python_version()}",
        f"CPU cores: {psutil.cpu_count()}",
        f"Memory: {psutil.virtual_memory().total / 1024**3:.1f} GB",
        f"Test URL: {os.environ.get('NOVA_FORGE_URL', 'http://localhost:8100')}",
    ]


def pytest_sessionfinish(session, exitstatus):
    """Called after whole test run finished."""
    if hasattr(session, 'performance_results'):
        # Save performance results summary
        summary_file = Path("performance_test_summary.json")
        import json
        with open(summary_file, 'w') as f:
            json.dump(session.performance_results, f, indent=2)
        print(f"\nPerformance test summary saved to {summary_file}")


# Fixtures for test data generation
@pytest.fixture
def fake_data():
    """Faker instance for generating test data."""
    from faker import Faker
    return Faker()


@pytest.fixture
def sample_task_data(fake_data):
    """Generate sample task data for testing."""
    return {
        "name": f"test_task_{fake_data.uuid4()}",
        "type": "performance_test",
        "description": fake_data.sentence(),
        "priority": fake_data.random_element(["low", "medium", "high"]),
        "parameters": {
            "timeout": fake_data.random_int(30, 300),
            "retry_count": fake_data.random_int(1, 3),
        }
    }


@pytest.fixture
def sample_workflow_data(fake_data):
    """Generate sample workflow data for testing."""
    return {
        "name": f"test_workflow_{fake_data.uuid4()}",
        "description": fake_data.sentence(),
        "steps": [
            {
                "name": f"step_{i}",
                "type": fake_data.random_element(["process", "validate", "transform"]),
                "config": {"timeout": fake_data.random_int(10, 60)}
            }
            for i in range(fake_data.random_int(2, 5))
        ]
    }