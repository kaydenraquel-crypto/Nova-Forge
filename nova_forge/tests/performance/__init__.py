"""Nova Forge Performance Testing Suite.

This package provides comprehensive performance testing capabilities for Nova Forge,
including load testing, benchmarking, stress testing, and performance monitoring.

The performance testing suite consists of:

- **Load Tests**: Realistic multi-agent load testing scenarios
- **Benchmarks**: Latency, throughput, and resource usage benchmarking
- **Stress Tests**: Workflow stress testing with gradual load increases
- **Reports**: Automated performance reporting and trend analysis
- **CI/CD Integration**: Continuous performance validation

Example usage:

    # Run basic performance tests
    python -m pytest tests/performance/benchmarks/ -v

    # Run load tests
    python -m pytest tests/performance/load_tests/ -v

    # Run comprehensive performance suite
    python scripts/run_performance_tests.py --suite comprehensive

    # Generate performance reports
    from tests.performance.reports.performance_report import PerformanceReporter
    reporter = PerformanceReporter()
    dashboard = reporter.generate_summary_dashboard()

Key Features:

- Realistic agent concurrency testing (1-50 concurrent agents)
- Performance baseline establishment and regression detection
- Resource monitoring during tests (CPU, memory, disk, network)
- Automated performance reporting with trend analysis
- CI/CD integration for continuous performance validation
- Configurable thresholds and alerts
- Historical performance tracking

Test Organization:

- `load_tests/`: Multi-agent load testing scenarios
- `benchmarks/`: Performance benchmarking suites
- `reports/`: Performance reporting and analysis
- `conftest.py`: Pytest configuration and fixtures

Environment Variables:

- `NOVA_FORGE_URL`: Base URL for Nova Forge service (default: http://localhost:8100)
- `TEST_DURATION_MINUTES`: Override test duration for CI/CD
- `PERFORMANCE_THRESHOLD_P95_MS`: P95 latency threshold (default: 2000ms)
- `PERFORMANCE_THRESHOLD_RPS`: Throughput threshold (default: 50 RPS)
- `PERFORMANCE_THRESHOLD_ERROR_RATE`: Error rate threshold (default: 0.05)
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

# Ensure the backend path is available
_backend_path = Path(__file__).parent.parent.parent / "backend" / "forge_orchestrator"
if str(_backend_path) not in sys.path:
    sys.path.insert(0, str(_backend_path))

# Performance test configuration
PERFORMANCE_CONFIG = {
    "default_base_url": "http://localhost:8100",
    "default_test_duration": 300,  # 5 minutes
    "default_max_concurrent": 50,
    "default_error_threshold": 0.05,  # 5%
    "default_latency_threshold_p95": 2000,  # 2 seconds
    "default_throughput_threshold": 50,  # 50 RPS
}

# Setup performance testing logger
def setup_performance_logger(level: str = "INFO") -> logging.Logger:
    """Setup logger for performance tests."""
    logger = logging.getLogger("nova_forge.performance")
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(getattr(logging, level.upper()))
    return logger

# Export key components
__all__ = [
    "PERFORMANCE_CONFIG",
    "setup_performance_logger",
]

# Version information
__version__ = "1.0.0"
__author__ = "Nova Forge Team"
__description__ = "Comprehensive performance testing suite for Nova Forge"