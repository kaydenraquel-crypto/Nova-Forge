"""Dependency injection for test orchestration service."""

from __future__ import annotations

from typing import Optional

from fastapi import Depends, HTTPException, status
from redis import Redis

from ..forge_orchestrator.persistence import ForgeSessionManager
from .executor import TestExecutor
from .queue import TestExecutionQueue
from .service import TestOrchestrationService


class TestServiceContainer:
    """Container for test orchestration service dependencies."""

    def __init__(self):
        self._service: Optional[TestOrchestrationService] = None
        self._queue: Optional[TestExecutionQueue] = None
        self._executor: Optional[TestExecutor] = None

    def initialize(
        self,
        session_manager: ForgeSessionManager,
        redis_client: Optional[Redis] = None,
    ) -> None:
        """Initialize the test service with dependencies."""
        self._executor = TestExecutor(session_manager)
        self._queue = TestExecutionQueue(redis_client)
        self._service = TestOrchestrationService(
            session_manager=session_manager,
            execution_queue=self._queue,
            executor=self._executor,
        )

        # Start the queue worker if Redis is available
        if redis_client:
            self._queue.start_worker(max_concurrent=5)

    def get_service(self) -> TestOrchestrationService:
        """Get the test orchestration service."""
        if not self._service:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Test orchestration service not initialized"
            )
        return self._service

    def get_queue(self) -> TestExecutionQueue:
        """Get the test execution queue."""
        if not self._queue:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Test execution queue not initialized"
            )
        return self._queue

    def get_executor(self) -> TestExecutor:
        """Get the test executor."""
        if not self._executor:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Test executor not initialized"
            )
        return self._executor

    def shutdown(self) -> None:
        """Shutdown the test service components."""
        if self._queue:
            self._queue.stop_worker()


# Global container instance
_container = TestServiceContainer()


def get_test_service() -> TestOrchestrationService:
    """FastAPI dependency to get the test orchestration service."""
    return _container.get_service()


def get_test_queue() -> TestExecutionQueue:
    """FastAPI dependency to get the test execution queue."""
    return _container.get_queue()


def get_test_executor() -> TestExecutor:
    """FastAPI dependency to get the test executor."""
    return _container.get_executor()


def initialize_test_services(
    session_manager: ForgeSessionManager,
    redis_client: Optional[Redis] = None,
) -> None:
    """Initialize test services with the provided dependencies."""
    _container.initialize(session_manager, redis_client)


def shutdown_test_services() -> None:
    """Shutdown test services."""
    _container.shutdown()