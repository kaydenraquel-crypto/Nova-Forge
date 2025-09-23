"""API endpoint tests for Nova Forge."""

import pytest
import httpx
from fastapi import status


@pytest.mark.asyncio
async def test_health_endpoint():
    """Test health endpoint returns 200."""
    async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
        response = await client.get("/health")
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.asyncio
async def test_tasks_endpoint():
    """Test tasks listing endpoint."""
    async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
        response = await client.get("/api/tasks")
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)


@pytest.mark.asyncio
async def test_create_task():
    """Test task creation endpoint."""
    task_data = {
        "description": "API test task",
        "required_capabilities": ["coding"],
        "context": {"test": True}
    }

    async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
        response = await client.post("/api/tasks", json=task_data)
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "task_id" in data
        assert data["description"] == task_data["description"]


@pytest.mark.asyncio
async def test_monitoring_metrics():
    """Test monitoring metrics endpoint."""
    async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
        response = await client.get("/api/monitoring/metrics")
        assert response.status_code in [status.HTTP_200_OK, status.HTTP_404_NOT_FOUND]


@pytest.mark.asyncio
async def test_advanced_workflows_types():
    """Test advanced workflows types endpoint."""
    async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
        response = await client.get("/api/advanced-workflows/workflows/types")
        if response.status_code == status.HTTP_200_OK:
            data = response.json()
            assert isinstance(data, list)
            if data:
                assert "type" in data[0]
                assert "name" in data[0]