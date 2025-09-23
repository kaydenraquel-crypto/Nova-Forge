"""API routes for Nova Forge Phase 0."""

from __future__ import annotations

import asyncio

from typing import Any, Dict
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response, WebSocket, status
from fastapi.responses import StreamingResponse
from fastapi.websockets import WebSocketDisconnect
from pydantic import BaseModel, Field

from connectors.protocols import ConnectorAction, ConnectorRequest, ConnectorResult
from ..auth.middleware import get_current_active_user, TokenData

from ..connector_service import ConnectorService
from ..schemas import (
    ConnectorRunRecord,
    ForgeRun,
    ForgeRunRequest,
    HealthResponse,
    Task,
    TaskCreate,
)
from ..metrics import metrics_payload
from ..services import TaskService
from ..telemetry import TelemetryEmitter


router = APIRouter()


def get_task_service() -> TaskService:
    from ..app import app

    service: TaskService = app.state.task_service
    return service


def get_connector_service() -> ConnectorService:
    from ..app import app

    service: ConnectorService = app.state.connector_service
    return service


def get_telemetry_emitter() -> TelemetryEmitter:
    from ..app import app

    emitter: TelemetryEmitter = app.state.telemetry
    return emitter


@router.get("/health", response_model=HealthResponse)
def healthcheck() -> HealthResponse:
    """Return service health metadata."""

    return HealthResponse()


@router.post("/tasks", response_model=Task, status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate, service: TaskService = Depends(get_task_service), current_user: TokenData = Depends(get_current_active_user)) -> Task:
    return service.create_or_update_task(payload)


@router.get("/tasks", response_model=list[Task])
def list_tasks(service: TaskService = Depends(get_task_service), current_user: TokenData = Depends(get_current_active_user)) -> list[Task]:
    return service.list_tasks()


@router.post("/forge/runs", response_model=ForgeRun)
def trigger_run(
    payload: ForgeRunRequest,
    service: TaskService = Depends(get_task_service),
    current_user: TokenData = Depends(get_current_active_user),
) -> ForgeRun:
    run = service.trigger_run(payload)
    return run


@router.get("/forge/tasks/{task_id}/runs/latest", response_model=ForgeRun)
def get_latest_run(task_id: str, service: TaskService = Depends(get_task_service), current_user: TokenData = Depends(get_current_active_user)) -> ForgeRun:
    run = service.latest_run(task_id)
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    return run


@router.get("/connectors", response_model=list[dict])
def list_connectors(service: ConnectorService = Depends(get_connector_service), current_user: TokenData = Depends(get_current_active_user)) -> list[dict]:
    return service.list_connectors()


@router.get("/telemetry/stream")
async def telemetry_stream(
    request: Request,
    emitter: TelemetryEmitter = Depends(get_telemetry_emitter),
    current_user: TokenData = Depends(get_current_active_user),
) -> StreamingResponse:
    queue = emitter.subscribe()

    async def event_iterator():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=30)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                yield f"data: {message}\n\n"
        finally:
            emitter.unsubscribe(queue)

    return StreamingResponse(event_iterator(), media_type="text/event-stream")


@router.websocket("/telemetry/ws")
async def telemetry_websocket(
    websocket: WebSocket,
    emitter: TelemetryEmitter = Depends(get_telemetry_emitter),
) -> None:
    # Validate JWT token for WebSocket connection
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4001, reason="Authentication required")
        return

    try:
        from ..auth.jwt_handler import get_jwt_handler
        jwt_handler = get_jwt_handler()
        token_data = jwt_handler.verify_token(token)

        # Check if user has required role for telemetry access
        if token_data.role not in ["admin", "operator"]:
            await websocket.close(code=4003, reason="Insufficient permissions")
            return

    except Exception as e:
        await websocket.close(code=4001, reason="Invalid token")
        return

    queue = emitter.subscribe()
    await websocket.accept()
    try:
        while True:
            try:
                message = await asyncio.wait_for(queue.get(), timeout=30)
                await websocket.send_text(message)
            except asyncio.TimeoutError:
                await websocket.send_text('{"event":"keepalive"}')
            except WebSocketDisconnect:
                break
    finally:
        emitter.unsubscribe(queue)


@router.get("/metrics")
def get_metrics(current_user: TokenData = Depends(get_current_active_user)) -> Response:
    content_type, payload = metrics_payload()
    return Response(content=payload, media_type=content_type)


@router.get("/connectors/{name}/runs", response_model=list[ConnectorRunRecord])
def list_connector_runs(
    name: str,
    task_service: TaskService = Depends(get_task_service),
    current_user: TokenData = Depends(get_current_active_user),
) -> list[ConnectorRunRecord]:
    return task_service.list_connector_runs(name)


class ConnectorExecutePayload(BaseModel):
    task_id: str
    action: ConnectorAction = Field(default=ConnectorAction.BUILD)
    objective: str = Field(default="Manual connector invocation.")
    stage: str = Field(default="manual")
    metadata: Dict[str, Any] = Field(default_factory=dict)
    context: Dict[str, Any] = Field(default_factory=dict)


@router.post("/connectors/{name}/execute", response_model=ConnectorResult)
def execute_connector(
    name: str,
    payload: ConnectorExecutePayload,
    connector_service: ConnectorService = Depends(get_connector_service),
    task_service: TaskService = Depends(get_task_service),
    current_user: TokenData = Depends(get_current_active_user),
) -> ConnectorResult:
    request = ConnectorRequest(
        request_id=f"manual-{uuid4()}",
        task_id=payload.task_id,
        action=payload.action,
        objective=payload.objective,
        metadata=payload.metadata,
        context=payload.context,
    )
    try:
        result = connector_service.execute(name, request)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connector not found")
    task_service.record_manual_connector_result(
        task_id=payload.task_id,
        connector_name=name,
        action=payload.action,
        stage=payload.stage,
        request=request,
        result=result,
    )
    return result

