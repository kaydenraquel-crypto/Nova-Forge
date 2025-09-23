"""Pydantic schemas used by the Nova Forge API."""

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    """Lifecycle states for orchestration tasks."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskCreate(BaseModel):
    """Incoming payload when a new task is registered with Nova Forge."""

    task_id: str = Field(..., description="Stable identifier used to resume runs.")
    description: str
    required_capabilities: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Task(TaskCreate):
    """Task representation persisted in the store."""

    status: TaskStatus = TaskStatus.PENDING
    last_run_id: Optional[str] = None


class ForgeRunRequest(BaseModel):
    """Request payload to trigger a Forge run for an existing or ad-hoc task."""

    task_id: str
    description: Optional[str] = None


class ForgeRun(BaseModel):
    """Result of executing a planner ? builder loop."""

    run_id: str
    task_id: str
    plan: str
    build_summary: str
    log: List[str]
    status: TaskStatus


class HealthResponse(BaseModel):
    """Simple health probe response."""

    status: str = "ok"
    version: str = "0.1.0"
