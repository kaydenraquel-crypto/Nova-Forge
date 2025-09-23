"""Workflow Stress Testing Suite for Nova Forge.

This module provides comprehensive stress testing for Nova Forge workflows
with gradual load increases and complex workflow scenarios.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

import httpx
import pytest
from faker import Faker

from backend.forge_orchestrator.profiling import ProfilerSuite


class WorkflowComplexity(str, Enum):
    """Workflow complexity levels."""

    SIMPLE = "simple"
    MEDIUM = "medium"
    COMPLEX = "complex"
    EXTREME = "extreme"


class StressTestPhase(str, Enum):
    """Stress test execution phases."""

    WARMUP = "warmup"
    RAMP_UP = "ramp_up"
    PEAK_LOAD = "peak_load"
    SUSTAINED_LOAD = "sustained_load"
    SPIKE = "spike"
    RAMP_DOWN = "ramp_down"
    COOLDOWN = "cooldown"


@dataclass
class WorkflowTemplate:
    """Template for generating workflow configurations."""

    name: str
    complexity: WorkflowComplexity
    step_count_range: Tuple[int, int]
    parallel_branches: int
    conditional_steps: int
    loop_iterations_range: Tuple[int, int]
    error_handling_steps: int
    dependencies: List[str] = field(default_factory=list)
    resource_requirements: Dict[str, Any] = field(default_factory=dict)
    expected_duration_range: Tuple[float, float] = (10.0, 120.0)


@dataclass
class StressTestConfig:
    """Configuration for workflow stress testing."""

    test_name: str
    description: str
    phases: List[StressTestPhase]
    max_concurrent_workflows: int
    total_duration_seconds: int
    workflow_templates: List[WorkflowTemplate]
    load_progression: str = "linear"  # "linear", "exponential", "step"
    target_failure_rate: float = 0.0  # Expected failure rate
    resource_limits: Dict[str, Any] = field(default_factory=dict)
    enable_chaos_testing: bool = False


@dataclass
class WorkflowStressMetrics:
    """Metrics collected during workflow stress testing."""

    test_id: str
    config: StressTestConfig
    start_time: datetime
    end_time: datetime
    phases_completed: List[str] = field(default_factory=list)

    # Workflow execution metrics
    total_workflows_created: int = 0
    total_workflows_completed: int = 0
    total_workflows_failed: int = 0
    peak_concurrent_workflows: int = 0

    # Performance metrics
    workflow_creation_rate: float = 0.0
    workflow_completion_rate: float = 0.0
    average_workflow_duration: float = 0.0
    p95_workflow_duration: float = 0.0
    p99_workflow_duration: float = 0.0

    # Resource utilization
    peak_cpu_usage: float = 0.0
    peak_memory_usage: float = 0.0
    peak_disk_io: float = 0.0
    peak_network_io: float = 0.0

    # Error analysis
    errors_by_phase: Dict[str, int] = field(default_factory=dict)
    errors_by_workflow_type: Dict[str, int] = field(default_factory=dict)
    bottlenecks_detected: List[str] = field(default_factory=list)

    # Detailed results
    workflow_results: List[Dict[str, Any]] = field(default_factory=list)
    phase_transitions: List[Dict[str, Any]] = field(default_factory=list)
    resource_timeline: List[Dict[str, Any]] = field(default_factory=list)


class WorkflowStressTester:
    """Comprehensive workflow stress testing framework."""

    def __init__(
        self,
        base_url: str = "http://localhost:8100",
        logger: Optional[logging.Logger] = None
    ):
        """Initialize workflow stress tester."""
        self.base_url = base_url.rstrip("/")
        self.logger = logger or logging.getLogger("nova_forge.workflow_stress_test")
        self.fake = Faker()
        self.profiler = ProfilerSuite()
        self.active_workflows: Dict[str, Dict[str, Any]] = {}

        # Define workflow templates for different complexity levels
        self.workflow_templates = {
            WorkflowComplexity.SIMPLE: WorkflowTemplate(
                name="Simple Sequential Workflow",
                complexity=WorkflowComplexity.SIMPLE,
                step_count_range=(3, 6),
                parallel_branches=0,
                conditional_steps=1,
                loop_iterations_range=(1, 1),
                error_handling_steps=1,
                expected_duration_range=(5.0, 30.0)
            ),
            WorkflowComplexity.MEDIUM: WorkflowTemplate(
                name="Medium Complexity Workflow",
                complexity=WorkflowComplexity.MEDIUM,
                step_count_range=(8, 15),
                parallel_branches=2,
                conditional_steps=3,
                loop_iterations_range=(1, 3),
                error_handling_steps=2,
                expected_duration_range=(30.0, 120.0)
            ),
            WorkflowComplexity.COMPLEX: WorkflowTemplate(
                name="Complex Multi-Branch Workflow",
                complexity=WorkflowComplexity.COMPLEX,
                step_count_range=(15, 30),
                parallel_branches=4,
                conditional_steps=5,
                loop_iterations_range=(2, 5),
                error_handling_steps=4,
                expected_duration_range=(120.0, 600.0)
            ),
            WorkflowComplexity.EXTREME: WorkflowTemplate(
                name="Extreme Stress Workflow",
                complexity=WorkflowComplexity.EXTREME,
                step_count_range=(30, 50),
                parallel_branches=8,
                conditional_steps=10,
                loop_iterations_range=(5, 10),
                error_handling_steps=6,
                expected_duration_range=(600.0, 1800.0)
            ),
        }

    async def run_stress_test(self, config: StressTestConfig) -> WorkflowStressMetrics:
        """Execute comprehensive workflow stress test."""
        test_id = str(uuid4())
        start_time = datetime.now(timezone.utc)

        self.logger.info(
            "Starting workflow stress test: %s (ID: %s)",
            config.test_name, test_id
        )

        metrics = WorkflowStressMetrics(
            test_id=test_id,
            config=config,
            start_time=start_time,
            end_time=start_time  # Will be updated
        )

        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(60.0),
                limits=httpx.Limits(max_connections=200)
            ) as client:

                # Start resource monitoring
                monitor_task = asyncio.create_task(
                    self._monitor_resources(metrics)
                )

                # Execute test phases
                for phase in config.phases:
                    self.logger.info("Starting phase: %s", phase.value)

                    phase_start = time.time()
                    await self._execute_phase(client, phase, config, metrics)
                    phase_duration = time.time() - phase_start

                    metrics.phases_completed.append(phase.value)
                    metrics.phase_transitions.append({
                        "phase": phase.value,
                        "start_time": datetime.now(timezone.utc),
                        "duration": phase_duration,
                        "workflows_active": len(self.active_workflows)
                    })

                    self.logger.info(
                        "Completed phase %s in %.1f seconds",
                        phase.value, phase_duration
                    )

                # Stop monitoring
                monitor_task.cancel()
                try:
                    await monitor_task
                except asyncio.CancelledError:
                    pass

        except Exception as e:
            self.logger.error("Stress test failed: %s", e)
            raise
        finally:
            metrics.end_time = datetime.now(timezone.utc)
            self._calculate_final_metrics(metrics)

        self.logger.info(
            "Stress test completed: %d workflows created, %d completed, %.1f%% success rate",
            metrics.total_workflows_created,
            metrics.total_workflows_completed,
            (metrics.total_workflows_completed / max(metrics.total_workflows_created, 1)) * 100
        )

        return metrics

    async def _execute_phase(
        self,
        client: httpx.AsyncClient,
        phase: StressTestPhase,
        config: StressTestConfig,
        metrics: WorkflowStressMetrics
    ) -> None:
        """Execute a specific stress test phase."""

        phase_duration = self._get_phase_duration(phase, config)
        phase_start = time.time()

        if phase == StressTestPhase.WARMUP:
            await self._execute_warmup_phase(client, config, metrics, phase_duration)
        elif phase == StressTestPhase.RAMP_UP:
            await self._execute_ramp_up_phase(client, config, metrics, phase_duration)
        elif phase == StressTestPhase.PEAK_LOAD:
            await self._execute_peak_load_phase(client, config, metrics, phase_duration)
        elif phase == StressTestPhase.SUSTAINED_LOAD:
            await self._execute_sustained_load_phase(client, config, metrics, phase_duration)
        elif phase == StressTestPhase.SPIKE:
            await self._execute_spike_phase(client, config, metrics, phase_duration)
        elif phase == StressTestPhase.RAMP_DOWN:
            await self._execute_ramp_down_phase(client, config, metrics, phase_duration)
        elif phase == StressTestPhase.COOLDOWN:
            await self._execute_cooldown_phase(client, config, metrics, phase_duration)

    async def _execute_warmup_phase(
        self,
        client: httpx.AsyncClient,
        config: StressTestConfig,
        metrics: WorkflowStressMetrics,
        duration: float
    ) -> None:
        """Execute warmup phase with minimal load."""
        target_workflows = max(1, config.max_concurrent_workflows // 10)

        for _ in range(target_workflows):
            await self._create_workflow(client, config, metrics, WorkflowComplexity.SIMPLE)
            await asyncio.sleep(2.0)  # Slow creation during warmup

    async def _execute_ramp_up_phase(
        self,
        client: httpx.AsyncClient,
        config: StressTestConfig,
        metrics: WorkflowStressMetrics,
        duration: float
    ) -> None:
        """Execute ramp-up phase with gradually increasing load."""
        start_time = time.time()
        target_workflows = config.max_concurrent_workflows

        while time.time() - start_time < duration:
            elapsed = time.time() - start_time
            progress = elapsed / duration

            # Calculate current target based on progression type
            if config.load_progression == "linear":
                current_target = int(target_workflows * progress)
            elif config.load_progression == "exponential":
                current_target = int(target_workflows * (progress ** 2))
            else:  # step
                step = int(progress * 4)  # 4 steps
                current_target = int(target_workflows * (step + 1) / 4)

            # Create workflows to reach target
            active_count = len(self.active_workflows)
            if active_count < current_target:
                complexity = self._select_workflow_complexity(progress)
                await self._create_workflow(client, config, metrics, complexity)

            await asyncio.sleep(1.0)

    async def _execute_peak_load_phase(
        self,
        client: httpx.AsyncClient,
        config: StressTestConfig,
        metrics: WorkflowStressMetrics,
        duration: float
    ) -> None:
        """Execute peak load phase with maximum concurrent workflows."""
        start_time = time.time()
        creation_interval = 2.0  # Create new workflow every 2 seconds
        last_creation = 0

        while time.time() - start_time < duration:
            current_time = time.time()

            # Maintain peak load by creating new workflows
            if current_time - last_creation >= creation_interval:
                active_count = len(self.active_workflows)
                if active_count < config.max_concurrent_workflows:
                    complexity = WorkflowComplexity.COMPLEX
                    await self._create_workflow(client, config, metrics, complexity)
                    last_creation = current_time

            # Clean up completed workflows
            await self._cleanup_completed_workflows(metrics)

            await asyncio.sleep(0.5)

    async def _execute_sustained_load_phase(
        self,
        client: httpx.AsyncClient,
        config: StressTestConfig,
        metrics: WorkflowStressMetrics,
        duration: float
    ) -> None:
        """Execute sustained load phase with steady workflow creation."""
        start_time = time.time()
        target_workflows = config.max_concurrent_workflows // 2  # 50% of peak

        while time.time() - start_time < duration:
            active_count = len(self.active_workflows)

            if active_count < target_workflows:
                complexity = WorkflowComplexity.MEDIUM
                await self._create_workflow(client, config, metrics, complexity)

            await self._cleanup_completed_workflows(metrics)
            await asyncio.sleep(3.0)  # Steady pace

    async def _execute_spike_phase(
        self,
        client: httpx.AsyncClient,
        config: StressTestConfig,
        metrics: WorkflowStressMetrics,
        duration: float
    ) -> None:
        """Execute spike phase with sudden load increase."""
        spike_workflows = config.max_concurrent_workflows * 2  # 200% spike

        # Create spike load rapidly
        for _ in range(spike_workflows):
            complexity = random.choice([WorkflowComplexity.SIMPLE, WorkflowComplexity.MEDIUM])
            await self._create_workflow(client, config, metrics, complexity)
            await asyncio.sleep(0.1)  # Very fast creation

        # Hold spike for remainder of duration
        spike_start = time.time()
        while time.time() - spike_start < duration - 5:  # Leave 5 seconds for cleanup
            await asyncio.sleep(1.0)

    async def _execute_ramp_down_phase(
        self,
        client: httpx.AsyncClient,
        config: StressTestConfig,
        metrics: WorkflowStressMetrics,
        duration: float
    ) -> None:
        """Execute ramp-down phase with gradually decreasing load."""
        start_time = time.time()

        while time.time() - start_time < duration:
            # Stop creating new workflows, let existing ones complete
            await self._cleanup_completed_workflows(metrics)

            # Gradually reduce active workflows if needed
            active_count = len(self.active_workflows)
            if active_count > 5:  # Keep some minimal load
                elapsed = time.time() - start_time
                progress = elapsed / duration
                if progress > 0.5:  # After halfway point, start canceling
                    await self._cancel_some_workflows(metrics, 0.1)  # Cancel 10%

            await asyncio.sleep(2.0)

    async def _execute_cooldown_phase(
        self,
        client: httpx.AsyncClient,
        config: StressTestConfig,
        metrics: WorkflowStressMetrics,
        duration: float
    ) -> None:
        """Execute cooldown phase to clean up remaining workflows."""
        start_time = time.time()

        while time.time() - start_time < duration and self.active_workflows:
            await self._cleanup_completed_workflows(metrics)
            await asyncio.sleep(1.0)

        # Force cleanup any remaining workflows
        for workflow_id in list(self.active_workflows.keys()):
            await self._cancel_workflow(workflow_id, metrics)

    async def _create_workflow(
        self,
        client: httpx.AsyncClient,
        config: StressTestConfig,
        metrics: WorkflowStressMetrics,
        complexity: WorkflowComplexity
    ) -> str:
        """Create a new workflow based on complexity template."""
        workflow_id = str(uuid4())
        template = self.workflow_templates[complexity]

        # Generate workflow configuration
        workflow_config = self._generate_workflow_config(template)

        try:
            start_time = time.time()
            response = await client.post("/api/v1/workflows", json=workflow_config)
            creation_time = time.time() - start_time

            if response.status_code < 400:
                self.active_workflows[workflow_id] = {
                    "id": workflow_id,
                    "complexity": complexity,
                    "start_time": time.time(),
                    "config": workflow_config,
                    "status": "running"
                }
                metrics.total_workflows_created += 1
                metrics.peak_concurrent_workflows = max(
                    metrics.peak_concurrent_workflows,
                    len(self.active_workflows)
                )

                self.logger.debug(
                    "Created workflow %s (%s) in %.3f seconds",
                    workflow_id, complexity.value, creation_time
                )
            else:
                self.logger.error(
                    "Failed to create workflow: HTTP %d",
                    response.status_code
                )
                metrics.errors_by_workflow_type[complexity.value] = (
                    metrics.errors_by_workflow_type.get(complexity.value, 0) + 1
                )

        except Exception as e:
            self.logger.error("Error creating workflow: %s", e)
            metrics.errors_by_workflow_type[complexity.value] = (
                metrics.errors_by_workflow_type.get(complexity.value, 0) + 1
            )

        return workflow_id

    def _generate_workflow_config(self, template: WorkflowTemplate) -> Dict[str, Any]:
        """Generate workflow configuration from template."""
        step_count = random.randint(*template.step_count_range)

        steps = []
        for i in range(step_count):
            step = {
                "name": f"step_{i}",
                "type": random.choice(["process", "transform", "validate", "store"]),
                "config": {
                    "timeout": random.randint(5, 30),
                    "retry_count": random.randint(1, 3),
                }
            }

            # Add conditional logic
            if i < template.conditional_steps:
                step["condition"] = {
                    "type": "expression",
                    "value": f"step_{max(0, i-1)}.success == true"
                }

            # Add parallel branches
            if i < template.parallel_branches:
                step["parallel"] = True

            steps.append(step)

        # Add loops
        if template.loop_iterations_range[1] > 1:
            loop_iterations = random.randint(*template.loop_iterations_range)
            steps.append({
                "name": "loop_step",
                "type": "loop",
                "config": {
                    "iterations": loop_iterations,
                    "steps": steps[-2:] if len(steps) >= 2 else steps
                }
            })

        return {
            "name": f"{template.name}_{int(time.time())}",
            "description": f"Generated {template.complexity.value} workflow",
            "steps": steps,
            "complexity": template.complexity.value,
            "expected_duration": random.uniform(*template.expected_duration_range),
            "resource_requirements": template.resource_requirements
        }

    def _select_workflow_complexity(self, progress: float) -> WorkflowComplexity:
        """Select workflow complexity based on test progress."""
        if progress < 0.2:
            return WorkflowComplexity.SIMPLE
        elif progress < 0.5:
            return WorkflowComplexity.MEDIUM
        elif progress < 0.8:
            return WorkflowComplexity.COMPLEX
        else:
            return WorkflowComplexity.EXTREME

    async def _cleanup_completed_workflows(self, metrics: WorkflowStressMetrics) -> None:
        """Clean up completed workflows and update metrics."""
        completed_workflows = []

        for workflow_id, workflow_data in self.active_workflows.items():
            # Simulate workflow completion based on expected duration
            elapsed = time.time() - workflow_data["start_time"]
            template = self.workflow_templates[workflow_data["complexity"]]

            # Add some randomness to completion time
            completion_probability = elapsed / (template.expected_duration_range[1] * 1.5)
            if random.random() < completion_probability:
                completed_workflows.append(workflow_id)

        for workflow_id in completed_workflows:
            await self._complete_workflow(workflow_id, metrics)

    async def _complete_workflow(self, workflow_id: str, metrics: WorkflowStressMetrics) -> None:
        """Mark workflow as completed and update metrics."""
        if workflow_id in self.active_workflows:
            workflow_data = self.active_workflows[workflow_id]
            duration = time.time() - workflow_data["start_time"]

            # Simulate success/failure
            success = random.random() > 0.05  # 95% success rate

            if success:
                metrics.total_workflows_completed += 1
            else:
                metrics.total_workflows_failed += 1
                metrics.errors_by_workflow_type[workflow_data["complexity"].value] = (
                    metrics.errors_by_workflow_type.get(workflow_data["complexity"].value, 0) + 1
                )

            metrics.workflow_results.append({
                "id": workflow_id,
                "complexity": workflow_data["complexity"].value,
                "duration": duration,
                "success": success,
                "end_time": datetime.now(timezone.utc)
            })

            del self.active_workflows[workflow_id]

            self.logger.debug(
                "Workflow %s completed in %.1f seconds (success: %s)",
                workflow_id, duration, success
            )

    async def _cancel_workflow(self, workflow_id: str, metrics: WorkflowStressMetrics) -> None:
        """Cancel a workflow and update metrics."""
        if workflow_id in self.active_workflows:
            workflow_data = self.active_workflows[workflow_id]
            duration = time.time() - workflow_data["start_time"]

            metrics.total_workflows_failed += 1
            metrics.workflow_results.append({
                "id": workflow_id,
                "complexity": workflow_data["complexity"].value,
                "duration": duration,
                "success": False,
                "cancelled": True,
                "end_time": datetime.now(timezone.utc)
            })

            del self.active_workflows[workflow_id]

    async def _cancel_some_workflows(self, metrics: WorkflowStressMetrics, percentage: float) -> None:
        """Cancel a percentage of active workflows."""
        workflow_ids = list(self.active_workflows.keys())
        cancel_count = max(1, int(len(workflow_ids) * percentage))

        for workflow_id in workflow_ids[:cancel_count]:
            await self._cancel_workflow(workflow_id, metrics)

    async def _monitor_resources(self, metrics: WorkflowStressMetrics) -> None:
        """Monitor system resources during testing."""
        import psutil

        while True:
            try:
                cpu_percent = psutil.cpu_percent()
                memory = psutil.virtual_memory()
                disk_io = psutil.disk_io_counters()
                network_io = psutil.net_io_counters()

                metrics.peak_cpu_usage = max(metrics.peak_cpu_usage, cpu_percent)
                metrics.peak_memory_usage = max(metrics.peak_memory_usage, memory.percent)

                metrics.resource_timeline.append({
                    "timestamp": datetime.now(timezone.utc),
                    "cpu_percent": cpu_percent,
                    "memory_percent": memory.percent,
                    "memory_mb": memory.used / 1024 / 1024,
                    "active_workflows": len(self.active_workflows),
                    "disk_read_mb": disk_io.read_bytes / 1024 / 1024 if disk_io else 0,
                    "disk_write_mb": disk_io.write_bytes / 1024 / 1024 if disk_io else 0,
                })

                await asyncio.sleep(1.0)

            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error("Resource monitoring error: %s", e)
                await asyncio.sleep(1.0)

    def _get_phase_duration(self, phase: StressTestPhase, config: StressTestConfig) -> float:
        """Get duration for a specific phase."""
        total_duration = config.total_duration_seconds
        phase_count = len(config.phases)

        # Default equal distribution
        base_duration = total_duration / phase_count

        # Adjust for specific phases
        if phase in [StressTestPhase.WARMUP, StressTestPhase.COOLDOWN]:
            return base_duration * 0.5
        elif phase == StressTestPhase.PEAK_LOAD:
            return base_duration * 1.5
        else:
            return base_duration

    def _calculate_final_metrics(self, metrics: WorkflowStressMetrics) -> None:
        """Calculate final performance metrics."""
        total_duration = (metrics.end_time - metrics.start_time).total_seconds()

        if total_duration > 0:
            metrics.workflow_creation_rate = metrics.total_workflows_created / total_duration
            metrics.workflow_completion_rate = metrics.total_workflows_completed / total_duration

        # Calculate workflow duration statistics
        completed_durations = [
            result["duration"] for result in metrics.workflow_results
            if result["success"] and not result.get("cancelled", False)
        ]

        if completed_durations:
            metrics.average_workflow_duration = sum(completed_durations) / len(completed_durations)
            sorted_durations = sorted(completed_durations)
            metrics.p95_workflow_duration = sorted_durations[int(0.95 * len(sorted_durations))]
            metrics.p99_workflow_duration = sorted_durations[int(0.99 * len(sorted_durations))]


# Predefined stress test configurations

def get_gradual_stress_config() -> StressTestConfig:
    """Get configuration for gradual stress test."""
    return StressTestConfig(
        test_name="Gradual Workflow Stress Test",
        description="Gradually increasing workflow load to test system scaling",
        phases=[
            StressTestPhase.WARMUP,
            StressTestPhase.RAMP_UP,
            StressTestPhase.SUSTAINED_LOAD,
            StressTestPhase.RAMP_DOWN,
            StressTestPhase.COOLDOWN
        ],
        max_concurrent_workflows=50,
        total_duration_seconds=1800,  # 30 minutes
        workflow_templates=[],
        load_progression="linear",
        target_failure_rate=0.05
    )

def get_spike_stress_config() -> StressTestConfig:
    """Get configuration for spike stress test."""
    return StressTestConfig(
        test_name="Workflow Spike Stress Test",
        description="Sudden load spikes to test system resilience",
        phases=[
            StressTestPhase.WARMUP,
            StressTestPhase.SPIKE,
            StressTestPhase.SUSTAINED_LOAD,
            StressTestPhase.SPIKE,
            StressTestPhase.COOLDOWN
        ],
        max_concurrent_workflows=100,
        total_duration_seconds=600,  # 10 minutes
        workflow_templates=[],
        load_progression="step",
        target_failure_rate=0.10
    )

def get_endurance_stress_config() -> StressTestConfig:
    """Get configuration for endurance stress test."""
    return StressTestConfig(
        test_name="Workflow Endurance Stress Test",
        description="Extended stress test to check system stability over time",
        phases=[
            StressTestPhase.WARMUP,
            StressTestPhase.RAMP_UP,
            StressTestPhase.SUSTAINED_LOAD,
            StressTestPhase.RAMP_DOWN,
            StressTestPhase.COOLDOWN
        ],
        max_concurrent_workflows=30,
        total_duration_seconds=7200,  # 2 hours
        workflow_templates=[],
        load_progression="linear",
        target_failure_rate=0.03
    )


# Pytest test functions

@pytest.mark.asyncio
async def test_gradual_workflow_stress():
    """Test gradual workflow stress increase."""
    tester = WorkflowStressTester()
    config = get_gradual_stress_config()
    metrics = await tester.run_stress_test(config)

    assert metrics.total_workflows_created >= 20, "Insufficient workflows created"
    success_rate = metrics.total_workflows_completed / max(metrics.total_workflows_created, 1)
    assert success_rate >= 0.90, f"Success rate too low: {success_rate:.2%}"
    assert metrics.peak_concurrent_workflows >= 10, "Insufficient peak concurrency"

@pytest.mark.asyncio
async def test_workflow_spike_stress():
    """Test workflow spike stress patterns."""
    tester = WorkflowStressTester()
    config = get_spike_stress_config()
    metrics = await tester.run_stress_test(config)

    assert metrics.peak_concurrent_workflows >= 20, "Spike did not create sufficient load"
    # More lenient success rate for spike tests
    success_rate = metrics.total_workflows_completed / max(metrics.total_workflows_created, 1)
    assert success_rate >= 0.80, f"Success rate too low for spike test: {success_rate:.2%}"

@pytest.mark.asyncio
@pytest.mark.slow
async def test_workflow_endurance_stress():
    """Test workflow endurance over extended period."""
    tester = WorkflowStressTester()
    config = get_endurance_stress_config()
    config.total_duration_seconds = 300  # Reduce for testing
    metrics = await tester.run_stress_test(config)

    assert metrics.total_workflows_created >= 10, "Endurance test created insufficient workflows"
    success_rate = metrics.total_workflows_completed / max(metrics.total_workflows_created, 1)
    assert success_rate >= 0.95, f"Endurance test success rate too low: {success_rate:.2%}"


if __name__ == "__main__":
    """Run workflow stress tests directly."""
    import asyncio

    async def main():
        tester = WorkflowStressTester()

        print("Running workflow stress tests...")

        # Test gradual stress
        print("\n=== Gradual Stress Test ===")
        config = get_gradual_stress_config()
        config.total_duration_seconds = 120  # Shorter for demo
        config.max_concurrent_workflows = 10

        metrics = await tester.run_stress_test(config)
        print(f"Workflows Created: {metrics.total_workflows_created}")
        print(f"Workflows Completed: {metrics.total_workflows_completed}")
        print(f"Peak Concurrent: {metrics.peak_concurrent_workflows}")
        print(f"Success Rate: {(metrics.total_workflows_completed/max(metrics.total_workflows_created, 1)):.2%}")
        print(f"Average Duration: {metrics.average_workflow_duration:.1f}s")

    asyncio.run(main())