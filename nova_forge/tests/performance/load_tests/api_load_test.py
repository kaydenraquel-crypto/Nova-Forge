"""API Load Testing Suite for Nova Forge.

This module provides comprehensive API load testing with realistic patterns,
targeting the Nova Forge orchestrator API endpoints with concurrent agent scenarios.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

import httpx
import pytest
from faker import Faker

from ..load.load_tester import (
    LoadTester,
    LoadTestConfig,
    LoadTestResult,
    LoadTestStatus,
    RequestResult,
)


@dataclass
class APIEndpoint:
    """Definition of an API endpoint for testing."""

    path: str
    method: str = "GET"
    headers: Dict[str, str] = field(default_factory=dict)
    payload: Optional[Dict[str, Any]] = None
    auth_required: bool = False
    expected_status: int = 200
    weight: float = 1.0  # Relative frequency of this endpoint


@dataclass
class AgentWorkload:
    """Defines a realistic agent workload pattern."""

    name: str
    description: str
    endpoints: List[APIEndpoint]
    requests_per_session: int
    think_time_range: Tuple[float, float] = (0.5, 2.0)
    session_duration_range: Tuple[int, int] = (30, 300)  # seconds


class APILoadTester:
    """Specialized load tester for Nova Forge API endpoints."""

    def __init__(
        self,
        base_url: str = "http://localhost:8100",
        logger: Optional[logging.Logger] = None
    ):
        """Initialize API load tester."""
        self.base_url = base_url.rstrip("/")
        self.logger = logger or logging.getLogger("nova_forge.api_load_test")
        self.load_tester = LoadTester(logger)
        self.fake = Faker()

        # Define Nova Forge API endpoints
        self.endpoints = {
            "health": APIEndpoint("/health", "GET"),
            "tasks_list": APIEndpoint("/api/v1/tasks", "GET"),
            "tasks_create": APIEndpoint(
                "/api/v1/tasks",
                "POST",
                headers={"Content-Type": "application/json"},
                payload=self._generate_task_payload
            ),
            "workflows_list": APIEndpoint("/api/v1/workflows", "GET"),
            "workflows_create": APIEndpoint(
                "/api/v1/workflows",
                "POST",
                headers={"Content-Type": "application/json"},
                payload=self._generate_workflow_payload
            ),
            "connectors_list": APIEndpoint("/api/v1/connectors", "GET"),
            "connectors_status": APIEndpoint("/api/v1/connectors/status", "GET"),
            "agents_list": APIEndpoint("/api/v1/agents", "GET"),
            "agents_create": APIEndpoint(
                "/api/v1/agents",
                "POST",
                headers={"Content-Type": "application/json"},
                payload=self._generate_agent_payload
            ),
            "metrics": APIEndpoint("/api/v1/metrics", "GET"),
            "system_info": APIEndpoint("/api/v1/system/info", "GET"),
        }

        # Define realistic agent workloads
        self.workloads = {
            "light_monitoring": AgentWorkload(
                name="Light Monitoring Agent",
                description="Agent that periodically checks system status",
                endpoints=[
                    self.endpoints["health"],
                    self.endpoints["system_info"],
                    self.endpoints["connectors_status"],
                ],
                requests_per_session=5,
                think_time_range=(2.0, 5.0),
            ),
            "task_processor": AgentWorkload(
                name="Task Processing Agent",
                description="Agent that creates and monitors tasks",
                endpoints=[
                    self.endpoints["tasks_list"],
                    self.endpoints["tasks_create"],
                    self.endpoints["workflows_list"],
                ],
                requests_per_session=10,
                think_time_range=(1.0, 3.0),
            ),
            "workflow_manager": AgentWorkload(
                name="Workflow Management Agent",
                description="Agent that manages complex workflows",
                endpoints=[
                    self.endpoints["workflows_list"],
                    self.endpoints["workflows_create"],
                    self.endpoints["tasks_list"],
                    self.endpoints["agents_list"],
                ],
                requests_per_session=15,
                think_time_range=(0.5, 2.0),
            ),
            "system_administrator": AgentWorkload(
                name="System Admin Agent",
                description="Agent that monitors and manages the system",
                endpoints=[
                    self.endpoints["metrics"],
                    self.endpoints["system_info"],
                    self.endpoints["connectors_status"],
                    self.endpoints["agents_list"],
                ],
                requests_per_session=8,
                think_time_range=(1.5, 4.0),
            ),
        }

    def _generate_task_payload(self) -> Dict[str, Any]:
        """Generate realistic task creation payload."""
        return {
            "name": f"task_{self.fake.word()}_{int(time.time())}",
            "description": self.fake.sentence(),
            "type": random.choice(["data_processing", "analysis", "monitoring", "automation"]),
            "priority": random.choice(["low", "medium", "high"]),
            "parameters": {
                "timeout": random.randint(30, 300),
                "retry_count": random.randint(1, 3),
                "env": random.choice(["development", "staging", "production"]),
            }
        }

    def _generate_workflow_payload(self) -> Dict[str, Any]:
        """Generate realistic workflow creation payload."""
        return {
            "name": f"workflow_{self.fake.word()}_{int(time.time())}",
            "description": self.fake.sentence(),
            "steps": [
                {
                    "name": f"step_{i}",
                    "type": random.choice(["fetch", "process", "validate", "store"]),
                    "config": {"timeout": random.randint(10, 60)}
                }
                for i in range(random.randint(2, 5))
            ],
            "triggers": [random.choice(["schedule", "event", "manual"])],
        }

    def _generate_agent_payload(self) -> Dict[str, Any]:
        """Generate realistic agent creation payload."""
        return {
            "name": f"agent_{self.fake.word()}_{int(time.time())}",
            "type": random.choice(["claude", "gemini", "gpt4"]),
            "config": {
                "max_concurrent_tasks": random.randint(1, 10),
                "timeout": random.randint(30, 120),
                "memory_limit": random.choice([512, 1024, 2048]),
            },
            "capabilities": random.sample([
                "text_processing", "data_analysis", "code_generation",
                "task_orchestration", "monitoring"
            ], k=random.randint(2, 4))
        }

    async def run_light_load_test(self) -> LoadTestResult:
        """Run light load test (1-10 concurrent agents)."""
        config = LoadTestConfig(
            test_name="API Light Load Test",
            description="Light load with 1-10 concurrent agents",
            max_users=10,
            duration_seconds=300,  # 5 minutes
            ramp_up_seconds=30,
            ramp_down_seconds=30,
            requests_per_user=5,
            think_time_seconds=2.0,
            base_url=self.base_url,
            endpoints=list(self.endpoints.keys()),
            max_error_rate=0.02,  # 2%
            max_response_time_p95=2.0,  # 2 seconds
            min_throughput=5.0,  # 5 RPS
        )
        return await self.load_tester.run_load_test(config)

    async def run_medium_load_test(self) -> LoadTestResult:
        """Run medium load test (10-25 concurrent agents)."""
        config = LoadTestConfig(
            test_name="API Medium Load Test",
            description="Medium load with 10-25 concurrent agents",
            max_users=25,
            duration_seconds=600,  # 10 minutes
            ramp_up_seconds=60,
            ramp_down_seconds=60,
            requests_per_user=10,
            think_time_seconds=1.5,
            base_url=self.base_url,
            endpoints=list(self.endpoints.keys()),
            max_error_rate=0.03,  # 3%
            max_response_time_p95=3.0,  # 3 seconds
            min_throughput=15.0,  # 15 RPS
        )
        return await self.load_tester.run_load_test(config)

    async def run_heavy_load_test(self) -> LoadTestResult:
        """Run heavy load test (25-50 concurrent agents)."""
        config = LoadTestConfig(
            test_name="API Heavy Load Test",
            description="Heavy load with 25-50 concurrent agents",
            max_users=50,
            duration_seconds=900,  # 15 minutes
            ramp_up_seconds=120,
            ramp_down_seconds=120,
            requests_per_user=15,
            think_time_seconds=1.0,
            base_url=self.base_url,
            endpoints=list(self.endpoints.keys()),
            max_error_rate=0.05,  # 5%
            max_response_time_p95=5.0,  # 5 seconds
            min_throughput=30.0,  # 30 RPS
        )
        return await self.load_tester.run_load_test(config)

    async def run_spike_test(self) -> LoadTestResult:
        """Run spike test with sudden load increases."""
        config = LoadTestConfig(
            test_name="API Spike Test",
            description="Spike test with sudden load increases",
            max_users=75,
            duration_seconds=300,  # 5 minutes
            ramp_up_seconds=10,  # Very fast ramp-up
            ramp_down_seconds=10,
            requests_per_user=20,
            think_time_seconds=0.5,
            base_url=self.base_url,
            endpoints=list(self.endpoints.keys()),
            max_error_rate=0.10,  # 10% (higher tolerance for spike)
            max_response_time_p95=10.0,  # 10 seconds
            min_throughput=50.0,  # 50 RPS
        )
        return await self.load_tester.run_load_test(config)

    async def run_endurance_test(self) -> LoadTestResult:
        """Run endurance test for extended periods."""
        config = LoadTestConfig(
            test_name="API Endurance Test",
            description="Extended load test to check system stability",
            max_users=20,
            duration_seconds=3600,  # 1 hour
            ramp_up_seconds=300,  # 5 minutes
            ramp_down_seconds=300,
            requests_per_user=50,
            think_time_seconds=2.0,
            base_url=self.base_url,
            endpoints=list(self.endpoints.keys()),
            max_error_rate=0.02,  # 2%
            max_response_time_p95=3.0,  # 3 seconds
            min_throughput=10.0,  # 10 RPS
            collect_system_metrics=True,
        )
        return await self.load_tester.run_load_test(config)

    async def run_realistic_workload_test(self, workload_name: str) -> LoadTestResult:
        """Run test with realistic agent workload patterns."""
        if workload_name not in self.workloads:
            raise ValueError(f"Unknown workload: {workload_name}")

        workload = self.workloads[workload_name]
        endpoint_paths = [ep.path for ep in workload.endpoints]

        config = LoadTestConfig(
            test_name=f"Realistic Workload Test - {workload.name}",
            description=workload.description,
            max_users=15,
            duration_seconds=600,  # 10 minutes
            ramp_up_seconds=60,
            ramp_down_seconds=60,
            requests_per_user=workload.requests_per_session,
            think_time_seconds=sum(workload.think_time_range) / 2,
            base_url=self.base_url,
            endpoints=endpoint_paths,
            max_error_rate=0.03,  # 3%
            max_response_time_p95=3.0,  # 3 seconds
            min_throughput=8.0,  # 8 RPS
        )
        return await self.load_tester.run_load_test(config)


# Pytest test functions

@pytest.mark.asyncio
async def test_api_light_load():
    """Test API with light load (1-10 concurrent agents)."""
    tester = APILoadTester()
    result = await tester.run_light_load_test()

    assert result.status == LoadTestStatus.COMPLETED
    assert result.passed, f"Test failed: {result.failure_reasons}"
    assert result.error_rate <= 0.02, f"Error rate too high: {result.error_rate:.2%}"
    assert result.p95_response_time <= 2000, f"P95 response time too high: {result.p95_response_time:.1f}ms"


@pytest.mark.asyncio
async def test_api_medium_load():
    """Test API with medium load (10-25 concurrent agents)."""
    tester = APILoadTester()
    result = await tester.run_medium_load_test()

    assert result.status == LoadTestStatus.COMPLETED
    assert result.passed, f"Test failed: {result.failure_reasons}"
    assert result.error_rate <= 0.03, f"Error rate too high: {result.error_rate:.2%}"
    assert result.p95_response_time <= 3000, f"P95 response time too high: {result.p95_response_time:.1f}ms"


@pytest.mark.asyncio
async def test_api_heavy_load():
    """Test API with heavy load (25-50 concurrent agents)."""
    tester = APILoadTester()
    result = await tester.run_heavy_load_test()

    assert result.status == LoadTestStatus.COMPLETED
    assert result.passed, f"Test failed: {result.failure_reasons}"
    assert result.error_rate <= 0.05, f"Error rate too high: {result.error_rate:.2%}"
    assert result.p95_response_time <= 5000, f"P95 response time too high: {result.p95_response_time:.1f}ms"


@pytest.mark.asyncio
@pytest.mark.slow
async def test_api_spike_load():
    """Test API with sudden spike in load."""
    tester = APILoadTester()
    result = await tester.run_spike_test()

    assert result.status == LoadTestStatus.COMPLETED
    # More lenient assertions for spike tests
    assert result.error_rate <= 0.10, f"Error rate too high for spike test: {result.error_rate:.2%}"


@pytest.mark.asyncio
@pytest.mark.slow
async def test_api_endurance():
    """Test API endurance over extended period."""
    tester = APILoadTester()
    result = await tester.run_endurance_test()

    assert result.status == LoadTestStatus.COMPLETED
    assert result.passed, f"Endurance test failed: {result.failure_reasons}"
    assert result.error_rate <= 0.02, f"Error rate too high in endurance test: {result.error_rate:.2%}"


@pytest.mark.asyncio
@pytest.mark.parametrize("workload", ["light_monitoring", "task_processor", "workflow_manager", "system_administrator"])
async def test_realistic_workloads(workload: str):
    """Test API with realistic agent workload patterns."""
    tester = APILoadTester()
    result = await tester.run_realistic_workload_test(workload)

    assert result.status == LoadTestStatus.COMPLETED
    assert result.passed, f"Realistic workload test failed for {workload}: {result.failure_reasons}"
    assert result.error_rate <= 0.03, f"Error rate too high for {workload}: {result.error_rate:.2%}"


if __name__ == "__main__":
    """Run load tests directly."""
    import asyncio

    async def main():
        tester = APILoadTester()

        print("Running API load tests...")

        # Run light load test
        print("\n=== Light Load Test ===")
        result = await tester.run_light_load_test()
        print(f"Status: {result.status}")
        print(f"Passed: {result.passed}")
        print(f"Total Requests: {result.total_requests}")
        print(f"Error Rate: {result.error_rate:.2%}")
        print(f"P95 Response Time: {result.p95_response_time:.1f}ms")
        print(f"Throughput: {result.throughput_rps:.1f} RPS")

        # Run realistic workload
        print("\n=== Task Processor Workload ===")
        result = await tester.run_realistic_workload_test("task_processor")
        print(f"Status: {result.status}")
        print(f"Passed: {result.passed}")
        print(f"Total Requests: {result.total_requests}")
        print(f"Error Rate: {result.error_rate:.2%}")
        print(f"P95 Response Time: {result.p95_response_time:.1f}ms")
        print(f"Throughput: {result.throughput_rps:.1f} RPS")

    asyncio.run(main())