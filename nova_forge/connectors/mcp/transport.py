"""Simulated MCP transport layer with JSON-RPC framing."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Dict, List


@dataclass
class MCPMessage:
    """Represents a JSON-RPC message exchanged with a connector."""

    direction: str
    payload: Dict[str, object]

    def as_json(self) -> str:
        return json.dumps(self.payload)


class SimulatedMCPTransport:
    """Emulates a JSON-RPC session with an MCP-compatible CLI."""

    def __init__(self, connector_name: str) -> None:
        self.connector_name = connector_name
        self.messages: List[MCPMessage] = []
        self._next_id = 1
        self.open()

    def open(self) -> None:
        self.messages.append(
            MCPMessage(
                direction="notification",
                payload={
                    "event": "session_started",
                    "connector": self.connector_name,
                },
            )
        )

    def initialize(self) -> None:
        request_id = self._issue_id()
        init_request = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "initialize",
            "params": {"capabilities": ["run_task"]},
        }
        self.messages.append(MCPMessage("request", init_request))
        self.messages.append(
            MCPMessage(
                "response",
                {"jsonrpc": "2.0", "id": request_id, "result": {"ready": True}},
            )
        )

    def send_run_task(self, task_payload: Dict[str, object]) -> int:
        request_id = self._issue_id()
        run_request = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "run_task",
            "params": task_payload,
        }
        self.messages.append(MCPMessage("request", run_request))
        return request_id

    def stream_log(self, message: str) -> None:
        self.messages.append(
            MCPMessage(
                "notification",
                {"jsonrpc": "2.0", "method": "progress", "params": {"message": message}},
            )
        )

    def complete(self, request_id: int, result: Dict[str, object]) -> None:
        self.messages.append(
            MCPMessage(
                "response",
                {"jsonrpc": "2.0", "id": request_id, "result": result},
            )
        )

    def close(self) -> None:
        self.messages.append(
            MCPMessage(
                direction="notification",
                payload={"event": "session_closed", "connector": self.connector_name},
            )
        )

    def log_lines(self) -> List[str]:
        return [f"{msg.direction.upper()}: {msg.as_json()}" for msg in self.messages]

    def _issue_id(self) -> int:
        current = self._next_id
        self._next_id += 1
        return current


__all__ = ["SimulatedMCPTransport", "MCPMessage"]