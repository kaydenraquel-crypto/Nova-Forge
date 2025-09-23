"""Shared base implementations for MCP-backed connectors."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Dict, Iterable, List, Optional, Sequence

from ..base import BaseConnector
from ..protocols import (
    ConnectorError,
    ConnectorRequest,
    ConnectorResult,
    ConnectorStatus,
)
from .client import MCPClientError, MCPSubprocessClient

logger = logging.getLogger("nova_forge.connectors.mcp")


class MCPConfigurationError(RuntimeError):
    """Raised when an MCP connector is misconfigured."""


class BaseMCPConnector(BaseConnector, ABC):
    """Common scaffolding for connectors that communicate over MCP."""

    def __init__(
        self,
        *,
        name: str,
        capabilities: Iterable[str],
        command: Optional[Sequence[str]] = None,
        timeout: int = 300,
        simulated: bool = False,
    ) -> None:
        # Import ConnectorConfig here to avoid circular imports
        from ..base.connector import ConnectorConfig

        # Create a basic config for the complex BaseConnector
        config = ConnectorConfig(
            name=name,
            agent_type=name,
            mcp_endpoint=f"http://localhost:3000/{name}",
        )
        super().__init__(config)

        # Store MCP-specific attributes
        self.name = name
        self.capabilities = list(capabilities)
        self._command = list(command) if command else None
        self._timeout = timeout
        if not simulated and not self._command:
            raise MCPConfigurationError(
                f"{name} MCP connector requires a command when simulation is disabled. "
                "Set FORGE_USE_SIMULATED_CONNECTORS=true or provide the "
                f"FORGE_CONNECTOR_{name.upper()}_CMD environment variable."
            )
        self._simulate = simulated
        if self._simulate and not self._command:
            logger.info(
                "Running %s connector in simulated mode because no command was supplied.",
                name,
            )

    def execute(self, request: ConnectorRequest) -> ConnectorResult:
        if self._simulate:
            return self._execute_simulated(request)
        return self._execute_mcp(request)

    def _execute_mcp(self, request: ConnectorRequest) -> ConnectorResult:
        assert self._command is not None
        command_repr = " ".join(self._command)
        log: List[str] = [f"Launching {self.name} MCP process: {command_repr}"]
        logger.info("Starting %s MCP subprocess for task %s", self.name, request.task_id)
        try:
            with MCPSubprocessClient(self._command, timeout=self._timeout) as client:
                init_payload = self._build_initialize_payload(request)
                log.append(f"REQUEST initialize {self._serialize_payload(init_payload)}")
                init_response = client.initialize(init_payload)
                log.append(f"RESPONSE initialize {init_response.raw}")

                run_params = self._build_run_params(request)
                log.append(f"REQUEST run_task {self._serialize_payload(run_params)}")
                run_response = client.run_task(run_params)
                log.append(f"RESPONSE run_task {run_response.raw}")
                result_payload = self._extract_result_payload(run_response.payload)
        except MCPClientError as exc:
            logger.error("%s MCP invocation failed: %s", self.name, exc)
            return self._build_error_result(request, log, str(exc))

        logger.info("%s MCP subprocess completed for task %s", self.name, request.task_id)
        return self._build_success_result(request, result_payload, log)

    def _build_error_result(
        self,
        request: ConnectorRequest,
        log: List[str],
        message: str,
    ) -> ConnectorResult:
        return ConnectorResult(
            request_id=request.request_id,
            task_id=request.task_id,
            status=ConnectorStatus.FAILED,
            summary=f"{self.name} MCP invocation failed.",
            error=ConnectorError(code="mcp_error", message=message),
            log=log,
        )

    @staticmethod
    def _extract_result_payload(payload: Dict[str, object]) -> Dict[str, object]:
        result = payload.get("result") if isinstance(payload, dict) else None
        if isinstance(result, dict):
            return result
        return {}

    @staticmethod
    def _serialize_payload(payload: Dict[str, object]) -> str:
        try:
            import json

            return json.dumps(payload)
        except Exception:  # pragma: no cover - defensive
            return str(payload)

    @abstractmethod
    def _execute_simulated(self, request: ConnectorRequest) -> ConnectorResult:
        """Execute the connector in simulated mode."""

    @abstractmethod
    def _build_run_params(self, request: ConnectorRequest) -> Dict[str, object]:
        """Construct the payload for the MCP run_task call."""

    @abstractmethod
    def _build_success_result(
        self,
        request: ConnectorRequest,
        payload: Dict[str, object],
        log: List[str],
    ) -> ConnectorResult:
        """Translate the MCP response payload into a ConnectorResult."""

    def _build_initialize_payload(self, request: ConnectorRequest) -> Dict[str, object]:
        del request  # not used by default
        return {"capabilities": ["run_task"]}

    # Implementation of abstract methods required by BaseConnector
    async def authenticate(self) -> bool:
        """Authenticate with the agent - MCP connectors handle auth via process execution"""
        return True

    async def get_capabilities(self) -> Dict[str, object]:
        """Get agent-specific capabilities"""
        return {
            "name": self.name,
            "capabilities": self.capabilities,
            "simulated": self._simulate,
            "mcp_enabled": True
        }

    async def validate_message(self, message) -> bool:
        """Validate agent-specific message format"""
        # Basic validation for MCP connectors
        return True


__all__ = ["BaseMCPConnector", "MCPConfigurationError"]
