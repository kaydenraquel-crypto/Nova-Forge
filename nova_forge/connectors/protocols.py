"""Connector protocol contracts for Nova Forge."""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class ConnectorAction(str, Enum):
    """High-level actions a connector can perform."""

    BUILD = "build"
    AUDIT = "audit"
    DOCUMENT = "document"
    ANALYZE = "analyze"


class ConnectorStatus(str, Enum):
    """Outcome state reported by connector executions."""

    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ConnectorError(BaseModel):
    """Structured error metadata for failed connector runs."""

    code: str = Field(..., description="Machine-readable error identifier.")
    message: str = Field(..., description="Human-readable summary of the error.")
    details: Dict[str, str] = Field(default_factory=dict)


class ConnectorRequest(BaseModel):
    """Request envelope sent from Nova Forge to a connector."""

    request_id: str
    task_id: str
    action: ConnectorAction
    objective: str = Field(..., description="High-level instruction for the connector.")
    metadata: Dict[str, str] = Field(default_factory=dict)
    context: Dict[str, str] = Field(default_factory=dict)
    timeout_seconds: Optional[int] = Field(default=900)


class ConnectorArtifact(BaseModel):
    """Artifact captured from connector execution (file, diff, log, etc.)."""

    name: str
    type: str
    uri: Optional[str] = None
    content: Optional[str] = None


class ConnectorResult(BaseModel):
    """Response payload returned by a connector."""

    request_id: str
    task_id: str
    status: ConnectorStatus
    summary: str
    artifacts: List[ConnectorArtifact] = Field(default_factory=list)
    log: List[str] = Field(default_factory=list)
    error: Optional[ConnectorError] = None


__all__ = [
    "ConnectorAction",
    "ConnectorStatus",
    "ConnectorError",
    "ConnectorRequest",
    "ConnectorArtifact",
    "ConnectorResult",
]