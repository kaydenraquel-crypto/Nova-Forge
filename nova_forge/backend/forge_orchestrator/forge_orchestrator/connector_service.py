"""Connector service integration for the Nova Forge orchestrator."""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from connectors.base import BaseConnector
from connectors.mcp import (
    CodexMCPConnector,
    GeminiMCPConnector,
    MCPConfigurationError,
)
from connectors.protocols import (
    ConnectorAction,
    ConnectorRequest,
    ConnectorResult,
)
from connectors.registry import ConnectorRegistry

from .schemas import ForgeRun, Task


_STAGE_TO_ACTION: Dict[str, ConnectorAction] = {
    "build": ConnectorAction.BUILD,
    "review": ConnectorAction.ANALYZE,
    "audit": ConnectorAction.AUDIT,
    "document": ConnectorAction.DOCUMENT,
}


class ConnectorService:
    """Coordinates connector registration and execution."""

    def __init__(self, registry: ConnectorRegistry | None = None) -> None:
        self._registry = registry or ConnectorRegistry()

    def register(self, connector: BaseConnector) -> None:
        self._registry.register(connector)

    def register_defaults(
        self,
        *,
        simulated: bool = True,
        codex_command: Optional[Sequence[str]] = None,
        gemini_command: Optional[Sequence[str]] = None,
        timeout: int = 300,
    ) -> None:
        """Register built-in connectors used during Phase 1 development."""

        self.register(
            CodexMCPConnector(
                command=codex_command,
                timeout=timeout,
                simulated=simulated,
            )
        )
        self.register(
            GeminiMCPConnector(
                command=gemini_command,
                timeout=timeout,
                simulated=simulated,
            )
        )

    def execute(self, name: str, request: ConnectorRequest) -> ConnectorResult:
        connector = self._registry.get(name)
        if connector is None:
            raise KeyError(name)
        return connector.execute(request)

    def list_connectors(self) -> List[Dict[str, Iterable[str] | str | int | None]]:
        result: List[Dict[str, Iterable[str] | str | int | None]] = []
        for connector in self._registry.list_connectors():
            metadata: Dict[str, Iterable[str] | str | int | None] = {
                "name": connector.name,
                "capabilities": connector.capabilities,
            }
            mode = None
            timeout = None
            command = None
            if hasattr(connector, "_simulate"):
                mode = "simulated" if getattr(connector, "_simulate") else "subprocess"
            if hasattr(connector, "_timeout"):
                timeout = getattr(connector, "_timeout")
            if hasattr(connector, "_command"):
                command_list = getattr(connector, "_command")
                if isinstance(command_list, (list, tuple)):
                    command = " ".join(str(part) for part in command_list)
            if mode:
                metadata["mode"] = mode
            if timeout is not None:
                metadata["timeout_seconds"] = timeout
            if command:
                metadata["command"] = command
            result.append(metadata)
        return result

    def run_stage_connectors(
        self,
        stage: str,
        task: Task,
        run: ForgeRun,
    ) -> List[Tuple[str, ConnectorAction, ConnectorRequest, ConnectorResult]]:
        triggers = task.metadata.get("connector_triggers")
        if not isinstance(triggers, dict):
            return []
        names = triggers.get(stage, [])
        if not isinstance(names, list):
            return []
        action = _STAGE_TO_ACTION.get(stage)
        if action is None:
            return []
        executions: List[Tuple[str, ConnectorAction, ConnectorRequest, ConnectorResult]] = []
        for name in names:
            connector = self._registry.get(name)
            if connector is None:
                continue
            request = ConnectorRequest(
                request_id=f"{run.run_id}:{stage}:{name}",
                task_id=task.task_id,
                action=action,
                objective=self._build_objective(stage, task, run),
                metadata={"stage": stage, "run_id": run.run_id, "task_description": task.description},
                context={"plan": run.plan, "build_summary": run.build_summary},
            )
            result = connector.execute(request)
            executions.append((name, action, request, result))
        return executions

    @staticmethod
    def _build_objective(stage: str, task: Task, run: ForgeRun) -> str:
        if stage == "build":
            return f"Generate implementation updates for task {task.task_id}."
        if stage == "audit":
            return f"Audit run {run.run_id} for task {task.task_id}."
        if stage == "document":
            return f"Document the outcomes of run {run.run_id}."
        if stage == "review":
            return f"Review planner output for task {task.task_id}."
        return f"Perform {stage} stage for task {task.task_id}."


def bootstrap_connector_service(
    *,
    simulated: bool = True,
    codex_command: Optional[Sequence[str]] = None,
    gemini_command: Optional[Sequence[str]] = None,
    timeout: int = 300,
) -> ConnectorService:
    service = ConnectorService()
    try:
        service.register_defaults(
            simulated=simulated,
            codex_command=codex_command,
            gemini_command=gemini_command,
            timeout=timeout,
        )
    except MCPConfigurationError as exc:
        raise RuntimeError(
            "Failed to initialise MCP connectors. Set FORGE_USE_SIMULATED_CONNECTORS=true "
            "for development or provide FORGE_CONNECTOR_CODEX_CMD/"
            "FORGE_CONNECTOR_GEMINI_CMD values."
        ) from exc
    return service


__all__ = [
    "ConnectorService",
    "bootstrap_connector_service",
]