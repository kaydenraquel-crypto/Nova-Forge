"""Connector-related schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ConnectorRunRecord(BaseModel):
    """Serialized view of a connector execution."""

    id: Optional[int]
    task_id: str
    connector_name: str
    stage: str
    action: str
    request_id: str
    status: str
    summary: str
    objective: str
    artifacts: List[Dict[str, Any]] = Field(default_factory=list)
    log: List[str] = Field(default_factory=list)
    created_at: datetime


__all__ = ["ConnectorRunRecord"]