"""Gemini MCP connector implementation."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Dict, Iterable, List, Optional

from ..protocols import (
    ConnectorAction,
    ConnectorArtifact,
    ConnectorRequest,
    ConnectorResult,
    ConnectorStatus,
)
from .base import BaseMCPConnector
from .transport import SimulatedMCPTransport

logger = logging.getLogger("nova_forge.connectors.gemini")


class GeminiMCPConnector(BaseMCPConnector):
    """Gemini connector that can operate in simulated or subprocess MCP mode."""

    def __init__(
        self,
        *,
        command: Optional[Iterable[str]] = None,
        timeout: int = 300,
        simulated: bool = False,
    ) -> None:
        super().__init__(
            name="gemini",
            capabilities=[
                ConnectorAction.AUDIT.value,
                ConnectorAction.DOCUMENT.value,
            ],
            command=command,
            timeout=timeout,
            simulated=simulated,
        )

    def _execute_simulated(self, request: ConnectorRequest) -> ConnectorResult:
        logger.debug("Running Gemini simulator for task %s", request.task_id)
        transport = SimulatedMCPTransport(self.name)
        transport.initialize()
        run_id = transport.send_run_task(
            {
                "task_id": request.task_id,
                "mode": request.metadata.get("mode", "audit"),
                "objective": request.objective,
            }
        )
        transport.stream_log("Gemini analysing build summary and plan.")
        transport.stream_log("Gemini composing audit verdict.")

        report = {
            "score": 0.98,
            "verdict": "pass",
            "notes": "Simulated audit detected no blocking issues.",
        }
        transport.complete(
            run_id,
            {
                "summary": "Generated structured audit report.",
                "report": report,
            },
        )
        transport.close()

        timestamp = datetime.now(UTC).isoformat()
        artifacts = [
            ConnectorArtifact(
                name="gemini_audit.json",
                type="application/json",
                content=json.dumps(report, indent=2),
            )
        ]
        log: List[str] = transport.log_lines()
        log.append(f"[{timestamp}] Gemini completed simulated audit session.")
        return ConnectorResult(
            request_id=request.request_id,
            task_id=request.task_id,
            status=ConnectorStatus.SUCCESS,
            summary="Gemini simulated an audit report for the run.",
            artifacts=artifacts,
            log=log,
        )

    def _build_run_params(self, request: ConnectorRequest) -> Dict[str, object]:
        return {
            "task_id": request.task_id,
            "mode": request.metadata.get("mode", "audit"),
            "objective": request.objective,
            "metadata": request.metadata,
            "context": request.context,
        }

    def _build_success_result(
        self,
        request: ConnectorRequest,
        payload: Dict[str, object],
        log: List[str],
    ) -> ConnectorResult:
        summary = str(payload.get("summary", "Gemini MCP task completed."))
        report = payload.get("report", {}) if isinstance(payload, dict) else {}
        artifacts = self._decode_artifacts(payload.get("artifacts", []), report)
        return ConnectorResult(
            request_id=request.request_id,
            task_id=request.task_id,
            status=ConnectorStatus.SUCCESS,
            summary=summary,
            artifacts=artifacts,
            log=log,
        )

    @staticmethod
    def _decode_artifacts(
        artifacts: Iterable[object],
        report: Dict[str, object],
    ) -> List[ConnectorArtifact]:
        decoded: List[ConnectorArtifact] = []
        if report:
            decoded.append(
                ConnectorArtifact(
                    name="gemini_audit.json",
                    type="application/json",
                    content=json.dumps(report, indent=2),
                )
            )
        for artifact in artifacts:
            if isinstance(artifact, ConnectorArtifact):
                decoded.append(artifact)
                continue
            if isinstance(artifact, dict):
                decoded.append(
                    ConnectorArtifact(
                        name=str(artifact.get("name", "artifact")),
                        type=str(artifact.get("type", "text")),
                        content=artifact.get("content"),
                        uri=artifact.get("uri"),
                    )
                )
        return decoded


__all__ = ["GeminiMCPConnector"]
