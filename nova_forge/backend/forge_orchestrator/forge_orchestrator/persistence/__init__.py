from __future__ import annotations

import sys

from .database import ForgeSessionManager, create_engine_from_settings, init_db, provide_session, get_session
from .models import ConnectorRunModel, ForgeRunModel, LangGraphCheckpointModel, TaskModel
from .repositories import CheckpointRepository, TaskRepository

# Ensure legacy import paths (`forge_orchestrator.persistence`) resolve to this module
sys.modules.setdefault("forge_orchestrator.persistence", sys.modules[__name__])

__all__ = [
    "ConnectorRunModel",
    "ForgeRunModel",
    "LangGraphCheckpointModel",
    "TaskModel",
    "TaskRepository",
    "CheckpointRepository",
    "ForgeSessionManager",
    "create_engine_from_settings",
    "init_db",
    "provide_session",
    "get_session",
]
