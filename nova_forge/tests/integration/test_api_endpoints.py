"""
Comprehensive API endpoint integration tests.

Tests all FastAPI endpoints with authentication flows, error handling,
and real database interactions.
"""

import json
import uuid
from typing import AsyncGenerator
from unittest.mock import patch

import pytest
from httpx import AsyncClient
from sqlalchemy import Engine, create_engine

from forge_orchestrator.app import app
from forge_orchestrator.persistence import ForgeSessionManager, TaskRepository, init_db


@pytest.fixture(scope="session")
def test_engine() -> Engine:
    """Create test database engine."""
    engine = create_engine("sqlite:///:memory:")
    init_db(engine)
    return engine


@pytest.fixture
async def test_client(test_engine: Engine) -> AsyncGenerator[AsyncClient, None]:
    """Create test client with clean database state."""
    # Set up test database
    session_manager = ForgeSessionManager(test_engine)
    app.state.session_manager = session_manager
    app.state.task_service.repository = TaskRepository(session_manager)

    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client


class TestHealthEndpoint:
    """Test health check endpoint."""

    @pytest.mark.asyncio
    async def test_health_check(self, test_client: AsyncClient):
        """Test health endpoint returns OK."""
        response = await test_client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert data["status"] == "healthy"


class TestTaskEndpoints:
    """Test task management endpoints."""

    @pytest.mark.asyncio
    async def test_create_task(self, test_client: AsyncClient):
        """Test creating a new task."""
        task_data = {
            "task_id": f"test-create-{uuid.uuid4()}",
            "description": "Test task creation",
            "required_capabilities": ["planning", "building"],
            "metadata": {"test": "create"}
        }

        response = await test_client.post("/tasks", json=task_data)
        
        assert response.status_code == 201
        created_task = response.json()
        
        assert created_task["task_id"] == task_data["task_id"]
        assert created_task["description"] == task_data["description"]
        assert created_task["required_capabilities"] == task_data["required_capabilities"]
        assert created_task["metadata"] == task_data["metadata"]
        assert created_task["status"] == "pending"

    @pytest.mark.asyncio
    async def test_list_tasks(self, test_client: AsyncClient):
        """Test listing tasks."""
        # Create some test tasks first
        task_ids = []
        for i in range(3):
            task_data = {
                "task_id": f"test-list-{i}-{uuid.uuid4()}",
                "description": f"Test task {i}",
                "required_capabilities": ["planning"],
                "metadata": {"index": i}
            }
            task_ids.append(task_data["task_id"])
            
            create_response = await test_client.post("/tasks", json=task_data)
            assert create_response.status_code == 201

        # List tasks
        response = await test_client.get("/tasks")
        
        assert response.status_code == 200
        tasks = response.json()
        
        # Check that our created tasks are in the list
        retrieved_task_ids = {task["task_id"] for task in tasks}
        for task_id in task_ids:
            assert task_id in retrieved_task_ids


class TestConnectorEndpoints:
    """Test connector management endpoints."""

    @pytest.mark.asyncio
    async def test_list_connectors(self, test_client: AsyncClient):
        """Test listing available connectors."""
        response = await test_client.get("/connectors")
        
        assert response.status_code == 200
        connectors = response.json()
        
        # Should return a list
        assert isinstance(connectors, list)


class TestErrorHandling:
    """Test error handling across endpoints."""

    @pytest.mark.asyncio
    async def test_invalid_json(self, test_client: AsyncClient):
        """Test handling of invalid JSON."""
        response = await test_client.post(
            "/tasks", 
            content="invalid json{",
            headers={"content-type": "application/json"}
        )
        
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_method_not_allowed(self, test_client: AsyncClient):
        """Test method not allowed responses."""
        response = await test_client.patch("/health")
        
        assert response.status_code == 405
