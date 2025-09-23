"""Load testing scenarios for Nova Forge components."""

from .load_tester import LoadTestConfig, LoadTester, LoadTestResult
from typing import Dict, Any, List


class APILoadScenario:
    """API endpoint load testing scenario."""

    @staticmethod
    def create_config(
        base_url: str = "http://localhost:8100",
        max_users: int = 50,
        duration: int = 300
    ) -> LoadTestConfig:
        """Create API load test configuration."""
        return LoadTestConfig(
            test_name="API Load Test",
            description="Load test for Nova Forge API endpoints",
            base_url=base_url,
            max_users=max_users,
            duration_seconds=duration,
            endpoints=[
                "/health",
                "/metrics",
                "/tasks",
                "/connectors",
                "/forge/runs"
            ],
            requests_per_user=20,
            think_time_seconds=0.5
        )


class ConnectorLoadScenario:
    """Connector execution load testing scenario."""

    @staticmethod
    def create_config(
        base_url: str = "http://localhost:8100",
        max_users: int = 10,
        duration: int = 180
    ) -> LoadTestConfig:
        """Create connector load test configuration."""
        return LoadTestConfig(
            test_name="Connector Load Test",
            description="Load test for connector executions",
            base_url=base_url,
            max_users=max_users,
            duration_seconds=duration,
            endpoints=[
                "/connectors/codex/execute",
                "/connectors/claude/execute",
                "/connectors/gemini/execute"
            ],
            requests_per_user=5,
            think_time_seconds=2.0,
            request_timeout_seconds=60.0
        )


class DatabaseLoadScenario:
    """Database operation load testing scenario."""

    @staticmethod
    def create_config(
        base_url: str = "http://localhost:8100",
        max_users: int = 25,
        duration: int = 240
    ) -> LoadTestConfig:
        """Create database load test configuration."""
        return LoadTestConfig(
            test_name="Database Load Test",
            description="Load test for database operations",
            base_url=base_url,
            max_users=max_users,
            duration_seconds=duration,
            endpoints=[
                "/tasks",
                "/forge/tasks/test-task/runs/latest"
            ],
            requests_per_user=15,
            think_time_seconds=1.0
        )


class ConcurrentUserScenario:
    """High concurrency user simulation scenario."""

    @staticmethod
    def create_config(
        base_url: str = "http://localhost:8100",
        max_users: int = 200,
        duration: int = 600
    ) -> LoadTestConfig:
        """Create concurrent user test configuration."""
        return LoadTestConfig(
            test_name="Concurrent Users Test",
            description="High concurrency simulation",
            base_url=base_url,
            max_users=max_users,
            duration_seconds=duration,
            ramp_up_seconds=120,
            ramp_down_seconds=60,
            endpoints=[
                "/health",
                "/tasks",
                "/connectors",
                "/metrics"
            ],
            requests_per_user=10,
            think_time_seconds=3.0,
            max_error_rate=0.02,
            max_response_time_p95=2.0
        )


__all__ = [
    "APILoadScenario",
    "ConnectorLoadScenario",
    "DatabaseLoadScenario",
    "ConcurrentUserScenario",
]