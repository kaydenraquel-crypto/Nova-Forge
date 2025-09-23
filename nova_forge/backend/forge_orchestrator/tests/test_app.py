"""Smoke tests for the Nova Forge Phase 0 API."""

from __future__ import annotations

import json
import os
from pathlib import Path
from uuid import uuid4

import httpx
import pytest_asyncio
from fastapi.testclient import TestClient

TEST_DB_PATH = Path(__file__).parent / f"test_forge_{uuid4().hex}.db"

os.environ.setdefault("FORGE_ENV", "test")
os.environ.setdefault("FORGE_DATABASE_URL", f"sqlite:///{TEST_DB_PATH}")
os.environ["FORGE_USE_SIMULATED_CONNECTORS"] = "true"
os.environ["FORGE_REDIS_URL"] = ""

from backend.forge_orchestrator.forge_orchestrator.app import app


@pytest_asyncio.fixture(scope="function")
async def client() -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        yield http_client


async def test_healthcheck(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"


async def test_create_task_and_trigger_run(client: httpx.AsyncClient) -> None:
    create_payload = {
        "task_id": "demo-task-001",
        "description": "Evaluate Phase 0 scaffolding for Nova Forge.",
        "required_capabilities": ["backend"],
    }
    create_response = await client.post("/tasks", json=create_payload)
    assert create_response.status_code == 201
    run_response = await client.post("/forge/runs", json={"task_id": "demo-task-001"})
    assert run_response.status_code == 200
    run_body = run_response.json()
    assert run_body["task_id"] == "demo-task-001"
    assert run_body["plan"]
    assert run_body["build_summary"]


async def test_latest_run_endpoint(client: httpx.AsyncClient) -> None:
    await client.post(
        "/tasks",
        json={"task_id": "demo-task-002", "description": "Generate docs."},
    )
    await client.post("/forge/runs", json={"task_id": "demo-task-002"})
    latest_response = await client.get("/forge/tasks/demo-task-002/runs/latest")
    assert latest_response.status_code == 200
    assert latest_response.json()["task_id"] == "demo-task-002"


async def test_list_connectors(client: httpx.AsyncClient) -> None:
    response = await client.get("/connectors")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert any(item["name"] == "codex" for item in body)


async def test_manual_connector_execution_records_run(client: httpx.AsyncClient) -> None:
    payload = {
        "task_id": "connector-task",
        "objective": "Generate diff",
        "metadata": {},
        "context": {},
        "stage": "manual",
    }
    response = await client.post("/connectors/codex/execute", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    runs_response = await client.get("/connectors/codex/runs")
    assert runs_response.status_code == 200
    runs_body = runs_response.json()
    assert len(runs_body) >= 1
    assert runs_body[0]["connector_name"] == "codex"


async def test_telemetry_stream(client: httpx.AsyncClient) -> None:
    async with client.stream("GET", "/telemetry/stream") as stream_response:
        assert stream_response.status_code == 200

        create_payload = {"task_id": "telemetry-task", "description": "Emit telemetry"}
        await client.post("/tasks", json=create_payload)
        await client.post("/forge/runs", json={"task_id": "telemetry-task"})

        async for line in stream_response.aiter_lines():
            if line.startswith("data: "):
                event_payload = json.loads(line.removeprefix("data: ") or "{}")
                assert event_payload.get("event") is not None
                break
        else:
            raise AssertionError("No telemetry data received")


def test_telemetry_websocket():
    from backend.forge_orchestrator.forge_orchestrator.app import app

    with TestClient(app) as client:
        with client.websocket_connect("/telemetry/ws") as websocket:
            client.post("/tasks", json={"task_id": "ws-task", "description": "WS test"})
            client.post("/forge/runs", json={"task_id": "ws-task"})
            for _ in range(10):
                message = websocket.receive_text()
                payload = json.loads(message) if message else {}
                if payload.get("event"):
                    break
            else:
                raise AssertionError("No telemetry message received over websocket")




