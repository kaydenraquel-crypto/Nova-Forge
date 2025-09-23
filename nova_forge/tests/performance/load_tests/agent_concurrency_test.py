"""Agent Concurrency Testing Suite for Nova Forge.

This module tests the Nova Forge system's ability to handle multiple
concurrent agents with realistic multi-agent workflow scenarios.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import uuid4

import httpx
import pytest
from faker import Faker

from backend.forge_orchestrator.profiling import ProfilerSuite, ProfilingSnapshot


@dataclass
class AgentSimulation:
    """Represents a simulated agent with specific behavior patterns."""

    agent_id: str
    agent_type: str
    capabilities: List[str]
    max_concurrent_tasks: int
    response_time_profile: str  # "fast", "medium", "slow"
    error_rate: float = 0.01  # Expected error rate
    session_duration: int = 300  # Duration in seconds
    think_time_range: Tuple[float, float] = (0.5, 2.0)


@dataclass
class MultiAgentScenario:
    """Defines a multi-agent workflow scenario."""

    name: str
    description: str
    agents: List[AgentSimulation]
    coordination_pattern: str  # "independent", "sequential", "parallel", "hierarchical"
    shared_resources: List[str] = field(default_factory=list)
    communication_frequency: float = 0.1  # Frequency of inter-agent communication


@dataclass
class ConcurrencyMetrics:
    """Metrics for agent concurrency testing."""

    test_id: str
    scenario_name: str
    start_time: datetime
    end_time: datetime
    total_agents: int
    peak_concurrent_agents: int
    total_tasks_created: int
    total_tasks_completed: int
    total_workflows_created: int
    total_workflows_completed: int
    agent_conflicts: int = 0
    resource_contention_events: int = 0
    deadlock_events: int = 0
    average_task_completion_time: float = 0.0
    agent_utilization_rates: Dict[str, float] = field(default_factory=dict)
    system_resource_usage: Dict[str, float] = field(default_factory=dict)
    errors_by_agent: Dict[str, int] = field(default_factory=dict)
    performance_degradation: float = 0.0  # Percentage degradation vs single agent


class AgentConcurrencyTester:
    """Tests Nova Forge's multi-agent concurrency capabilities."""

    def __init__(
        self,
        base_url: str = "http://localhost:8100",
        logger: Optional[logging.Logger] = None
    ):
        """Initialize agent concurrency tester."""
        self.base_url = base_url.rstrip("/")
        self.logger = logger or logging.getLogger("nova_forge.agent_concurrency_test")
        self.fake = Faker()
        self.profiler = ProfilerSuite()
        self.active_agents: Set[str] = set()
        self.agent_metrics: Dict[str, List[Dict[str, Any]]] = {}

        # Define agent types with different characteristics
        self.agent_types = {
            "claude_specialist": AgentSimulation(
                agent_id="",
                agent_type="claude",
                capabilities=["code_generation", "analysis", "reasoning"],
                max_concurrent_tasks=5,
                response_time_profile="medium",
                error_rate=0.005,
                session_duration=600,
                think_time_range=(1.0, 3.0)
            ),
            "data_processor": AgentSimulation(
                agent_id="",
                agent_type="processing",
                capabilities=["data_analysis", "transformation", "validation"],
                max_concurrent_tasks=10,
                response_time_profile="fast",
                error_rate=0.01,
                session_duration=300,
                think_time_range=(0.2, 1.0)
            ),
            "workflow_coordinator": AgentSimulation(
                agent_id="",
                agent_type="coordinator",
                capabilities=["orchestration", "monitoring", "scheduling"],
                max_concurrent_tasks=3,
                response_time_profile="slow",
                error_rate=0.003,
                session_duration=1200,
                think_time_range=(2.0, 5.0)
            ),
            "monitoring_agent": AgentSimulation(
                agent_id="",
                agent_type="monitor",
                capabilities=["system_monitoring", "alerting", "diagnostics"],
                max_concurrent_tasks=8,
                response_time_profile="fast",
                error_rate=0.008,
                session_duration=3600,
                think_time_range=(0.5, 2.0)
            ),
        }

        # Define multi-agent scenarios
        self.scenarios = {
            "independent_processing": MultiAgentScenario(
                name="Independent Processing",
                description="Multiple agents working independently on different tasks",
                agents=[self._create_agent("data_processor") for _ in range(10)],
                coordination_pattern="independent",
                shared_resources=["database", "cache"],
                communication_frequency=0.01
            ),
            "collaborative_workflow": MultiAgentScenario(
                name="Collaborative Workflow",
                description="Agents collaborating on complex multi-step workflows",
                agents=[
                    self._create_agent("workflow_coordinator"),
                    *[self._create_agent("claude_specialist") for _ in range(3)],
                    *[self._create_agent("data_processor") for _ in range(5)],
                ],
                coordination_pattern="hierarchical",
                shared_resources=["workflow_state", "task_queue", "results_store"],
                communication_frequency=0.3
            ),
            "parallel_execution": MultiAgentScenario(
                name="Parallel Execution",
                description="Agents executing tasks in parallel with synchronization points",
                agents=[
                    *[self._create_agent("claude_specialist") for _ in range(4)],
                    *[self._create_agent("data_processor") for _ in range(8)],
                ],
                coordination_pattern="parallel",
                shared_resources=["synchronization_barrier", "shared_memory"],
                communication_frequency=0.2
            ),
            "sequential_pipeline": MultiAgentScenario(
                name="Sequential Pipeline",
                description="Agents forming a processing pipeline with handoffs",
                agents=[
                    self._create_agent("data_processor"),  # Input processor
                    self._create_agent("claude_specialist"),  # Analysis
                    self._create_agent("data_processor"),  # Transform
                    self._create_agent("workflow_coordinator"),  # Output coordinator
                ],
                coordination_pattern="sequential",
                shared_resources=["pipeline_queue", "intermediate_storage"],
                communication_frequency=0.8
            ),
            "high_concurrency_stress": MultiAgentScenario(
                name="High Concurrency Stress",
                description="Maximum concurrent agents to test system limits",
                agents=[
                    *[self._create_agent("data_processor") for _ in range(15)],
                    *[self._create_agent("claude_specialist") for _ in range(10)],
                    *[self._create_agent("monitoring_agent") for _ in range(5)],
                    *[self._create_agent("workflow_coordinator") for _ in range(3)],
                ],
                coordination_pattern="independent",
                shared_resources=["database", "cache", "task_queue", "metrics_store"],
                communication_frequency=0.05
            ),
        }

    def _create_agent(self, agent_type: str) -> AgentSimulation:
        """Create an agent instance with unique ID."""
        template = self.agent_types[agent_type]
        agent = AgentSimulation(
            agent_id=f"{agent_type}_{uuid4().hex[:8]}",
            agent_type=template.agent_type,
            capabilities=template.capabilities.copy(),
            max_concurrent_tasks=template.max_concurrent_tasks,
            response_time_profile=template.response_time_profile,
            error_rate=template.error_rate,
            session_duration=template.session_duration,
            think_time_range=template.think_time_range
        )
        return agent

    async def run_concurrency_test(self, scenario_name: str) -> ConcurrencyMetrics:
        """Run a multi-agent concurrency test scenario."""
        if scenario_name not in self.scenarios:
            raise ValueError(f"Unknown scenario: {scenario_name}")

        scenario = self.scenarios[scenario_name]
        test_id = str(uuid4())
        start_time = datetime.now(timezone.utc)

        self.logger.info(
            "Starting concurrency test: %s with %d agents",
            scenario.name, len(scenario.agents)
        )

        metrics = ConcurrencyMetrics(
            test_id=test_id,
            scenario_name=scenario.name,
            start_time=start_time,
            end_time=start_time,  # Will be updated
            total_agents=len(scenario.agents),
            peak_concurrent_agents=0,
            total_tasks_created=0,
            total_tasks_completed=0,
            total_workflows_created=0,
            total_workflows_completed=0
        )

        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(30.0),
                limits=httpx.Limits(max_connections=100)
            ) as client:

                # Start system monitoring
                monitor_task = asyncio.create_task(
                    self._monitor_system_resources(metrics)
                )

                # Execute scenario based on coordination pattern
                if scenario.coordination_pattern == "independent":
                    await self._run_independent_agents(client, scenario, metrics)
                elif scenario.coordination_pattern == "sequential":
                    await self._run_sequential_pipeline(client, scenario, metrics)
                elif scenario.coordination_pattern == "parallel":
                    await self._run_parallel_execution(client, scenario, metrics)
                elif scenario.coordination_pattern == "hierarchical":
                    await self._run_hierarchical_coordination(client, scenario, metrics)

                # Stop monitoring
                monitor_task.cancel()
                try:
                    await monitor_task
                except asyncio.CancelledError:
                    pass

        except Exception as e:
            self.logger.error("Concurrency test failed: %s", e)
            raise

        finally:
            metrics.end_time = datetime.now(timezone.utc)

        # Calculate final metrics
        self._calculate_final_metrics(metrics)

        self.logger.info(
            "Concurrency test completed: %d tasks created, %d completed, %.1f%% success rate",
            metrics.total_tasks_created,
            metrics.total_tasks_completed,
            (metrics.total_tasks_completed / max(metrics.total_tasks_created, 1)) * 100
        )

        return metrics

    async def _run_independent_agents(
        self,
        client: httpx.AsyncClient,
        scenario: MultiAgentScenario,
        metrics: ConcurrencyMetrics
    ) -> None:
        """Run agents independently without coordination."""
        agent_tasks = []

        for agent in scenario.agents:
            task = asyncio.create_task(
                self._simulate_agent_behavior(client, agent, metrics)
            )
            agent_tasks.append(task)

        # Wait for all agents to complete
        results = await asyncio.gather(*agent_tasks, return_exceptions=True)

        # Process results
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                self.logger.error("Agent %s failed: %s", scenario.agents[i].agent_id, result)
                metrics.errors_by_agent[scenario.agents[i].agent_id] = 1

    async def _run_sequential_pipeline(
        self,
        client: httpx.AsyncClient,
        scenario: MultiAgentScenario,
        metrics: ConcurrencyMetrics
    ) -> None:
        """Run agents in a sequential pipeline."""
        for agent in scenario.agents:
            self.logger.info("Starting pipeline stage: %s", agent.agent_id)

            # Simulate passing data between pipeline stages
            await self._simulate_agent_behavior(client, agent, metrics)

            # Small delay between pipeline stages
            await asyncio.sleep(1.0)

    async def _run_parallel_execution(
        self,
        client: httpx.AsyncClient,
        scenario: MultiAgentScenario,
        metrics: ConcurrencyMetrics
    ) -> None:
        """Run agents in parallel with synchronization points."""
        # Group agents for parallel execution
        batch_size = 4
        agent_batches = [
            scenario.agents[i:i + batch_size]
            for i in range(0, len(scenario.agents), batch_size)
        ]

        for batch_num, batch in enumerate(agent_batches):
            self.logger.info("Starting parallel batch %d with %d agents", batch_num + 1, len(batch))

            # Run batch in parallel
            batch_tasks = [
                asyncio.create_task(self._simulate_agent_behavior(client, agent, metrics))
                for agent in batch
            ]

            await asyncio.gather(*batch_tasks, return_exceptions=True)

            # Synchronization point between batches
            if batch_num < len(agent_batches) - 1:
                await asyncio.sleep(2.0)

    async def _run_hierarchical_coordination(
        self,
        client: httpx.AsyncClient,
        scenario: MultiAgentScenario,
        metrics: ConcurrencyMetrics
    ) -> None:
        """Run agents with hierarchical coordination."""
        # Find coordinator
        coordinator = next(
            (agent for agent in scenario.agents if "coordinator" in agent.agent_type),
            scenario.agents[0]
        )

        # Start coordinator first
        coordinator_task = asyncio.create_task(
            self._simulate_agent_behavior(client, coordinator, metrics)
        )

        # Small delay, then start worker agents
        await asyncio.sleep(2.0)

        worker_agents = [agent for agent in scenario.agents if agent != coordinator]
        worker_tasks = [
            asyncio.create_task(self._simulate_agent_behavior(client, agent, metrics))
            for agent in worker_agents
        ]

        # Wait for all agents
        await asyncio.gather(coordinator_task, *worker_tasks, return_exceptions=True)

    async def _simulate_agent_behavior(
        self,
        client: httpx.AsyncClient,
        agent: AgentSimulation,
        metrics: ConcurrencyMetrics
    ) -> None:
        """Simulate realistic agent behavior patterns."""
        self.active_agents.add(agent.agent_id)
        metrics.peak_concurrent_agents = max(
            metrics.peak_concurrent_agents,
            len(self.active_agents)
        )

        try:
            session_start = time.time()
            agent_metrics = []

            while time.time() - session_start < agent.session_duration:
                # Create and execute tasks based on agent capabilities
                for _ in range(random.randint(1, agent.max_concurrent_tasks)):
                    task_start = time.time()

                    # Choose task type based on capabilities
                    capability = random.choice(agent.capabilities)
                    task_result = await self._execute_agent_task(
                        client, agent, capability, metrics
                    )

                    task_duration = time.time() - task_start
                    agent_metrics.append({
                        "task_duration": task_duration,
                        "capability": capability,
                        "success": task_result["success"],
                        "timestamp": datetime.now(timezone.utc)
                    })

                    metrics.total_tasks_created += 1
                    if task_result["success"]:
                        metrics.total_tasks_completed += 1

                # Think time between task batches
                think_time = random.uniform(*agent.think_time_range)
                await asyncio.sleep(think_time)

            # Calculate agent utilization
            if agent_metrics:
                total_task_time = sum(m["task_duration"] for m in agent_metrics)
                utilization = total_task_time / agent.session_duration
                metrics.agent_utilization_rates[agent.agent_id] = utilization

            self.agent_metrics[agent.agent_id] = agent_metrics

        except Exception as e:
            self.logger.error("Agent %s simulation failed: %s", agent.agent_id, e)
            metrics.errors_by_agent[agent.agent_id] = metrics.errors_by_agent.get(agent.agent_id, 0) + 1

        finally:
            self.active_agents.discard(agent.agent_id)

    async def _execute_agent_task(
        self,
        client: httpx.AsyncClient,
        agent: AgentSimulation,
        capability: str,
        metrics: ConcurrencyMetrics
    ) -> Dict[str, Any]:
        """Execute a specific agent task based on capability."""
        try:
            # Simulate different types of work based on capability
            if capability == "code_generation":
                response = await client.post(
                    "/api/v1/tasks",
                    json={
                        "name": f"code_gen_{agent.agent_id}_{int(time.time())}",
                        "type": "code_generation",
                        "parameters": {"language": "python", "complexity": "medium"}
                    }
                )
            elif capability == "data_analysis":
                response = await client.post(
                    "/api/v1/tasks",
                    json={
                        "name": f"data_analysis_{agent.agent_id}_{int(time.time())}",
                        "type": "data_analysis",
                        "parameters": {"dataset_size": "large", "algorithm": "ml"}
                    }
                )
            elif capability == "orchestration":
                response = await client.post(
                    "/api/v1/workflows",
                    json={
                        "name": f"workflow_{agent.agent_id}_{int(time.time())}",
                        "steps": [{"type": "process", "agent": agent.agent_id}]
                    }
                )
                metrics.total_workflows_created += 1
            else:
                # Generic task
                response = await client.get("/api/v1/tasks")

            # Simulate response time based on agent profile
            if agent.response_time_profile == "fast":
                await asyncio.sleep(random.uniform(0.1, 0.5))
            elif agent.response_time_profile == "medium":
                await asyncio.sleep(random.uniform(0.5, 2.0))
            else:  # slow
                await asyncio.sleep(random.uniform(2.0, 5.0))

            # Simulate occasional errors
            if random.random() < agent.error_rate:
                raise Exception("Simulated agent error")

            return {"success": response.status_code < 400, "status_code": response.status_code}

        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _monitor_system_resources(self, metrics: ConcurrencyMetrics) -> None:
        """Monitor system resources during testing."""
        import psutil

        while True:
            try:
                cpu_percent = psutil.cpu_percent()
                memory_percent = psutil.virtual_memory().percent
                disk_io = psutil.disk_io_counters()
                network_io = psutil.net_io_counters()

                metrics.system_resource_usage = {
                    "cpu_percent": cpu_percent,
                    "memory_percent": memory_percent,
                    "disk_read_mb": disk_io.read_bytes / 1024 / 1024,
                    "disk_write_mb": disk_io.write_bytes / 1024 / 1024,
                    "network_sent_mb": network_io.bytes_sent / 1024 / 1024,
                    "network_recv_mb": network_io.bytes_recv / 1024 / 1024,
                    "active_agents": len(self.active_agents),
                }

                await asyncio.sleep(1.0)

            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Resource monitoring error: %s", e)
                await asyncio.sleep(1.0)

    def _calculate_final_metrics(self, metrics: ConcurrencyMetrics) -> None:
        """Calculate final performance metrics."""
        # Calculate average task completion time
        all_durations = []
        for agent_id, agent_metrics in self.agent_metrics.items():
            durations = [m["task_duration"] for m in agent_metrics if m["success"]]
            all_durations.extend(durations)

        if all_durations:
            metrics.average_task_completion_time = sum(all_durations) / len(all_durations)

        # Calculate performance degradation (simplified)
        # This would typically compare against single-agent baseline
        if metrics.total_agents > 1:
            # Estimate degradation based on resource contention
            avg_utilization = sum(metrics.agent_utilization_rates.values()) / len(metrics.agent_utilization_rates) if metrics.agent_utilization_rates else 0
            expected_linear_performance = 1.0 / metrics.total_agents
            actual_performance = avg_utilization
            if expected_linear_performance > 0:
                metrics.performance_degradation = max(0, (expected_linear_performance - actual_performance) / expected_linear_performance * 100)


# Pytest test functions

@pytest.mark.asyncio
async def test_independent_processing():
    """Test independent agent processing scenario."""
    tester = AgentConcurrencyTester()
    metrics = await tester.run_concurrency_test("independent_processing")

    assert metrics.total_tasks_created > 0, "No tasks were created"
    success_rate = metrics.total_tasks_completed / metrics.total_tasks_created
    assert success_rate >= 0.95, f"Success rate too low: {success_rate:.2%}"
    assert metrics.peak_concurrent_agents >= 5, "Insufficient concurrency achieved"


@pytest.mark.asyncio
async def test_collaborative_workflow():
    """Test collaborative multi-agent workflow scenario."""
    tester = AgentConcurrencyTester()
    metrics = await tester.run_concurrency_test("collaborative_workflow")

    assert metrics.total_workflows_created > 0, "No workflows were created"
    assert metrics.total_tasks_created > 0, "No tasks were created"
    success_rate = metrics.total_tasks_completed / metrics.total_tasks_created
    assert success_rate >= 0.90, f"Success rate too low for collaboration: {success_rate:.2%}"


@pytest.mark.asyncio
async def test_parallel_execution():
    """Test parallel agent execution with synchronization."""
    tester = AgentConcurrencyTester()
    metrics = await tester.run_concurrency_test("parallel_execution")

    assert metrics.peak_concurrent_agents >= 4, "Insufficient parallel execution"
    assert metrics.average_task_completion_time > 0, "No tasks completed"
    assert len(metrics.errors_by_agent) <= 2, "Too many agent errors in parallel execution"


@pytest.mark.asyncio
async def test_sequential_pipeline():
    """Test sequential pipeline agent coordination."""
    tester = AgentConcurrencyTester()
    metrics = await tester.run_concurrency_test("sequential_pipeline")

    assert metrics.total_tasks_created > 0, "Pipeline did not create tasks"
    # In sequential execution, peak concurrency should be low
    assert metrics.peak_concurrent_agents <= 2, "Sequential pipeline had too much concurrency"


@pytest.mark.asyncio
@pytest.mark.slow
async def test_high_concurrency_stress():
    """Test system under high concurrency stress."""
    tester = AgentConcurrencyTester()
    metrics = await tester.run_concurrency_test("high_concurrency_stress")

    assert metrics.peak_concurrent_agents >= 20, "Did not achieve high concurrency"
    assert metrics.total_tasks_created >= 100, "Insufficient task load generated"
    # Allow higher error rate under stress
    success_rate = metrics.total_tasks_completed / metrics.total_tasks_created
    assert success_rate >= 0.80, f"Success rate too low under stress: {success_rate:.2%}"


if __name__ == "__main__":
    """Run concurrency tests directly."""
    import asyncio

    async def main():
        tester = AgentConcurrencyTester()

        print("Running agent concurrency tests...")

        # Test independent processing
        print("\n=== Independent Processing ===")
        metrics = await tester.run_concurrency_test("independent_processing")
        print(f"Total Agents: {metrics.total_agents}")
        print(f"Peak Concurrent: {metrics.peak_concurrent_agents}")
        print(f"Tasks Created: {metrics.total_tasks_created}")
        print(f"Tasks Completed: {metrics.total_tasks_completed}")
        print(f"Success Rate: {(metrics.total_tasks_completed/max(metrics.total_tasks_created, 1)):.2%}")

        # Test collaborative workflow
        print("\n=== Collaborative Workflow ===")
        metrics = await tester.run_concurrency_test("collaborative_workflow")
        print(f"Total Agents: {metrics.total_agents}")
        print(f"Peak Concurrent: {metrics.peak_concurrent_agents}")
        print(f"Tasks Created: {metrics.total_tasks_created}")
        print(f"Workflows Created: {metrics.total_workflows_created}")
        print(f"Average Task Time: {metrics.average_task_completion_time:.2f}s")

    asyncio.run(main())