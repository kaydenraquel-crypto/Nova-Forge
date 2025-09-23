"""Test orchestration service with Redis/Celery queue integration."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime, UTC
from typing import Any, Dict, List, Optional, Set
from uuid import uuid4

from redis import Redis
from sqlalchemy.orm import Session

from ..models import (
    TestSuiteModel,
    TestExecutionModel,
    TestEnvironmentModel,
    TestResultModel,
    TestStatus,
    TestEnvironmentStatus,
)
from ...forge_orchestrator.persistence import ForgeSessionManager

logger = logging.getLogger("nova_forge.testing.orchestrator")


class TestExecutionQueue:
    """Redis-based test execution queue."""

    def __init__(self, redis_client: Redis, queue_name: str = "test_executions"):
        self.redis = redis_client
        self.queue_name = queue_name
        self.processing_key = f"{queue_name}:processing"
        self.results_key = f"{queue_name}:results"

    async def enqueue_execution(self, execution_data: Dict[str, Any]) -> str:
        """Add a test execution to the queue."""
        task_id = str(uuid4())
        task_data = {
            "task_id": task_id,
            "execution_data": execution_data,
            "queued_at": datetime.now(UTC).isoformat(),
            "status": "queued",
        }

        # Add to queue
        self.redis.lpush(self.queue_name, json.dumps(task_data))

        return task_id

    async def dequeue_execution(self) -> Optional[Dict[str, Any]]:
        """Get the next test execution from the queue."""
        # Pop from queue with blocking behavior
        result = self.redis.brpop(self.queue_name, timeout=1)
        if not result:
            return None

        _, task_data_json = result
        task_data = json.loads(task_data_json)

        # Move to processing
        task_data["status"] = "processing"
        task_data["started_at"] = datetime.now(UTC).isoformat()
        self.redis.hset(self.processing_key, task_data["task_id"], json.dumps(task_data))

        return task_data

    async def mark_completed(self, task_id: str, result: Dict[str, Any]) -> None:
        """Mark a task as completed and store results."""
        # Remove from processing
        self.redis.hdel(self.processing_key, task_id)

        # Store result
        result_data = {
            "task_id": task_id,
            "completed_at": datetime.now(UTC).isoformat(),
            "result": result,
        }
        self.redis.hset(self.results_key, task_id, json.dumps(result_data))

        # Set expiration for results (24 hours)
        self.redis.expire(f"{self.results_key}:{task_id}", 86400)

    async def mark_failed(self, task_id: str, error: str) -> None:
        """Mark a task as failed."""
        # Remove from processing
        self.redis.hdel(self.processing_key, task_id)

        # Store error
        error_data = {
            "task_id": task_id,
            "failed_at": datetime.now(UTC).isoformat(),
            "error": error,
            "status": "failed",
        }
        self.redis.hset(self.results_key, task_id, json.dumps(error_data))

    async def get_queue_status(self) -> Dict[str, Any]:
        """Get current queue status."""
        return {
            "queued_count": self.redis.llen(self.queue_name),
            "processing_count": self.redis.hlen(self.processing_key),
            "completed_count": self.redis.hlen(self.results_key),
        }


class EnvironmentManager:
    """Manages test environments and their lifecycle."""

    def __init__(self, session_manager: ForgeSessionManager):
        self.session_manager = session_manager
        self.active_environments: Dict[int, Dict[str, Any]] = {}

    async def provision_environment(self, environment_id: int) -> Dict[str, Any]:
        """Provision a test environment."""
        with self.session_manager.get_session() as session:
            environment = session.query(TestEnvironmentModel).filter(
                TestEnvironmentModel.id == environment_id
            ).first()

            if not environment:
                raise ValueError(f"Environment {environment_id} not found")

            try:
                # Update status to creating
                environment.status = TestEnvironmentStatus.CREATING
                session.commit()

                # Simulate environment provisioning based on type
                provisioning_result = await self._provision_by_type(environment)

                # Update status to active
                environment.status = TestEnvironmentStatus.ACTIVE
                environment.env_metadata.update(provisioning_result)
                session.commit()

                # Track in active environments
                self.active_environments[environment_id] = {
                    "status": "active",
                    "provisioned_at": datetime.now(UTC).isoformat(),
                    "resources": provisioning_result,
                }

                return provisioning_result

            except Exception as e:
                environment.status = TestEnvironmentStatus.ERROR
                session.commit()
                raise

    async def _provision_by_type(self, environment: TestEnvironmentModel) -> Dict[str, Any]:
        """Provision environment based on its type."""
        env_type = environment.environment_type.lower()

        if env_type == "docker":
            return await self._provision_docker_environment(environment)
        elif env_type == "kubernetes":
            return await self._provision_k8s_environment(environment)
        elif env_type == "vm":
            return await self._provision_vm_environment(environment)
        else:
            return await self._provision_mock_environment(environment)

    async def _provision_docker_environment(self, environment: TestEnvironmentModel) -> Dict[str, Any]:
        """Provision Docker-based test environment."""
        # Simulate Docker provisioning
        await asyncio.sleep(2)  # Simulate provisioning time

        return {
            "container_id": f"test-{environment.name}-{uuid4().hex[:8]}",
            "ports": {"8080": "8080", "5432": "5432"},
            "networks": ["test-network"],
            "status": "running",
        }

    async def _provision_k8s_environment(self, environment: TestEnvironmentModel) -> Dict[str, Any]:
        """Provision Kubernetes-based test environment."""
        # Simulate K8s provisioning
        await asyncio.sleep(5)  # Simulate longer provisioning time

        return {
            "namespace": f"test-{environment.name}",
            "deployment": f"test-app-{environment.name}",
            "service": f"test-service-{environment.name}",
            "ingress": f"test-{environment.name}.local",
            "status": "running",
        }

    async def _provision_vm_environment(self, environment: TestEnvironmentModel) -> Dict[str, Any]:
        """Provision VM-based test environment."""
        # Simulate VM provisioning
        await asyncio.sleep(10)  # Simulate longest provisioning time

        return {
            "vm_id": f"vm-{environment.name}-{uuid4().hex[:8]}",
            "ip_address": f"192.168.1.{hash(environment.name) % 200 + 50}",
            "ssh_port": 22,
            "status": "running",
        }

    async def _provision_mock_environment(self, environment: TestEnvironmentModel) -> Dict[str, Any]:
        """Provision mock test environment for development."""
        # Simulate quick mock provisioning
        await asyncio.sleep(1)

        return {
            "type": "mock",
            "endpoint": f"http://localhost:8080/mock-{environment.name}",
            "status": "running",
        }

    async def destroy_environment(self, environment_id: int) -> None:
        """Destroy a test environment."""
        with self.session_manager.get_session() as session:
            environment = session.query(TestEnvironmentModel).filter(
                TestEnvironmentModel.id == environment_id
            ).first()

            if environment:
                environment.status = TestEnvironmentStatus.DESTROYING
                session.commit()

                # Simulate destruction
                await asyncio.sleep(1)

                environment.status = TestEnvironmentStatus.DESTROYED
                environment.destroyed_at = datetime.now(UTC)
                session.commit()

                # Remove from active environments
                self.active_environments.pop(environment_id, None)

    async def get_environment_health(self, environment_id: int) -> Dict[str, Any]:
        """Check environment health status."""
        if environment_id not in self.active_environments:
            return {"status": "not_found", "healthy": False}

        # Simulate health check
        await asyncio.sleep(0.1)

        return {
            "status": "healthy",
            "healthy": True,
            "response_time": 45.2,
            "checks": {
                "connectivity": True,
                "services": True,
                "resources": True,
            },
            "timestamp": datetime.now(UTC).isoformat(),
        }


class TestOrchestrator:
    """Main test orchestration service."""

    def __init__(
        self,
        session_manager: ForgeSessionManager,
        redis_client: Optional[Redis] = None
    ):
        self.session_manager = session_manager
        self.redis_client = redis_client
        self.execution_queue = TestExecutionQueue(redis_client) if redis_client else None
        self.environment_manager = EnvironmentManager(session_manager)
        self.active_executions: Dict[str, Dict[str, Any]] = {}
        self.configuration: Dict[str, Any] = self._default_configuration()

    def _default_configuration(self) -> Dict[str, Any]:
        """Get default orchestration configuration."""
        return {
            "max_concurrent_executions": 5,
            "default_timeout": 3600,  # 1 hour
            "retry_failed_tests": True,
            "max_retries": 3,
            "parallel_execution_enabled": True,
            "environment_cleanup_enabled": True,
            "result_retention_days": 30,
        }

    async def provision_environment(self, environment_id: int) -> Dict[str, Any]:
        """Provision a test environment."""
        return await self.environment_manager.provision_environment(environment_id)

    async def execute_test_suite(
        self,
        execution_id: str,
        test_suite_id: int,
        environment_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """Execute a test suite."""
        try:
            # Update execution status to running
            with self.session_manager.get_session() as session:
                execution = session.query(TestExecutionModel).filter(
                    TestExecutionModel.execution_id == execution_id
                ).first()

                if not execution:
                    raise ValueError(f"Execution {execution_id} not found")

                execution.status = TestStatus.RUNNING
                execution.started_at = datetime.now(UTC)
                session.commit()

            # Track active execution
            self.active_executions[execution_id] = {
                "status": "running",
                "started_at": datetime.now(UTC).isoformat(),
                "test_suite_id": test_suite_id,
                "environment_id": environment_id,
            }

            # Get test suite
            with self.session_manager.get_session() as session:
                test_suite = session.query(TestSuiteModel).filter(
                    TestSuiteModel.id == test_suite_id
                ).first()

                if not test_suite:
                    raise ValueError(f"Test suite {test_suite_id} not found")

                # Execute tests
                results = await self._execute_test_cases(
                    execution_id, test_suite, environment_id
                )

                # Update execution with results
                execution = session.query(TestExecutionModel).filter(
                    TestExecutionModel.execution_id == execution_id
                ).first()

                execution.status = TestStatus.PASSED if results["success"] else TestStatus.FAILED
                execution.completed_at = datetime.now(UTC)
                execution.duration_seconds = results["duration"]
                session.commit()

                # Remove from active executions
                self.active_executions.pop(execution_id, None)

                return results

        except Exception as e:
            logger.error(f"Test execution failed: {e}")

            # Update execution status to error
            with self.session_manager.get_session() as session:
                execution = session.query(TestExecutionModel).filter(
                    TestExecutionModel.execution_id == execution_id
                ).first()

                if execution:
                    execution.status = TestStatus.ERROR
                    execution.completed_at = datetime.now(UTC)
                    session.commit()

            # Remove from active executions
            self.active_executions.pop(execution_id, None)

            raise

    async def _execute_test_cases(
        self,
        execution_id: str,
        test_suite: TestSuiteModel,
        environment_id: Optional[int]
    ) -> Dict[str, Any]:
        """Execute individual test cases."""
        start_time = time.time()
        test_results = []

        for test_case in test_suite.test_cases:
            # Simulate test execution
            test_result = await self._execute_single_test(
                execution_id, test_case, environment_id
            )
            test_results.append(test_result)

        duration = time.time() - start_time

        # Calculate summary
        passed = sum(1 for r in test_results if r["status"] == "passed")
        failed = sum(1 for r in test_results if r["status"] == "failed")
        skipped = sum(1 for r in test_results if r["status"] == "skipped")

        return {
            "execution_id": execution_id,
            "total_tests": len(test_results),
            "passed": passed,
            "failed": failed,
            "skipped": skipped,
            "duration": duration,
            "success": failed == 0,
            "test_results": test_results,
        }

    async def _execute_single_test(
        self,
        execution_id: str,
        test_case: str,
        environment_id: Optional[int]
    ) -> Dict[str, Any]:
        """Execute a single test case."""
        # Simulate test execution with random results
        await asyncio.sleep(0.1)  # Simulate test execution time

        import random
        success_rate = 0.85  # 85% success rate for simulation

        if random.random() < success_rate:
            status = "passed"
            error_message = None
        else:
            status = "failed"
            error_message = f"Simulated failure in {test_case}"

        # Store test result in database
        with self.session_manager.get_session() as session:
            test_result = TestResultModel(
                execution_id=execution_id,
                test_case_name=test_case,
                test_case_path=f"tests/{test_case}.py",
                status=TestStatus(status),
                duration_seconds=0.1,
                error_message=error_message,
            )
            session.add(test_result)
            session.commit()

        return {
            "test_case": test_case,
            "status": status,
            "duration": 0.1,
            "error_message": error_message,
        }

    async def cancel_execution(self, execution_id: str) -> None:
        """Cancel a running test execution."""
        if execution_id in self.active_executions:
            # Mark as cancelled in tracking
            self.active_executions[execution_id]["status"] = "cancelling"

            # Update database
            with self.session_manager.get_session() as session:
                execution = session.query(TestExecutionModel).filter(
                    TestExecutionModel.execution_id == execution_id
                ).first()

                if execution:
                    execution.status = TestStatus.CANCELLED
                    execution.completed_at = datetime.now(UTC)
                    session.commit()

            # Remove from active executions
            self.active_executions.pop(execution_id, None)

    async def get_execution_results(self, execution_id: str) -> Dict[str, Any]:
        """Get detailed results for an execution."""
        with self.session_manager.get_session() as session:
            execution = session.query(TestExecutionModel).filter(
                TestExecutionModel.execution_id == execution_id
            ).first()

            if not execution:
                raise ValueError(f"Execution {execution_id} not found")

            # Get test results
            test_results = session.query(TestResultModel).filter(
                TestResultModel.execution_id == execution_id
            ).all()

            return {
                "execution_id": execution_id,
                "status": execution.status,
                "total_tests": len(test_results),
                "passed": sum(1 for r in test_results if r.status == TestStatus.PASSED),
                "failed": sum(1 for r in test_results if r.status == TestStatus.FAILED),
                "skipped": sum(1 for r in test_results if r.status == TestStatus.SKIPPED),
                "duration": execution.duration_seconds,
                "test_results": [
                    {
                        "test_case": result.test_case_name,
                        "status": result.status,
                        "duration": result.duration_seconds,
                        "error_message": result.error_message,
                    }
                    for result in test_results
                ],
            }

    async def update_configuration(self, config: Dict[str, Any]) -> None:
        """Update orchestration configuration."""
        self.configuration.update(config)
        logger.info(f"Orchestration configuration updated: {config}")

    async def get_status(self) -> Dict[str, Any]:
        """Get current orchestration status."""
        queue_status = {}
        if self.execution_queue:
            queue_status = await self.execution_queue.get_queue_status()

        return {
            "active_executions": len(self.active_executions),
            "queue_status": queue_status,
            "configuration": self.configuration,
            "environment_count": len(self.environment_manager.active_environments),
            "status": "healthy",
        }