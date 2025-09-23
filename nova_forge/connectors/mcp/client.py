"""JSON-RPC client helpers for MCP-compatible connectors."""

from __future__ import annotations

import json
import logging
import shlex
import subprocess
import threading
import time
from dataclasses import dataclass
from typing import Dict, Iterable, Optional

logger = logging.getLogger("nova_forge.connectors.mcp_client")


class MCPClientError(RuntimeError):
    """Raised when an MCP client interaction fails."""


@dataclass
class JSONRPCResponse:
    """Container for JSON-RPC responses."""

    payload: Dict[str, object]
    raw: str


class MCPSubprocessClient:
    """Blocking subprocess-based MCP client with JSON-RPC framing."""

    def __init__(
        self,
        command: Iterable[str] | str,
        *,
        cwd: Optional[str] = None,
        env: Optional[Dict[str, str]] = None,
        timeout: float = 120.0,
    ) -> None:
        if isinstance(command, str):
            self.command = shlex.split(command)
        else:
            self.command = list(command)
        self.cwd = cwd
        self.env = env
        self.timeout = timeout
        self._process: Optional[subprocess.Popen[bytes]] = None
        self._id = 0
        self._lock = threading.Lock()

    def __enter__(self) -> "MCPSubprocessClient":
        if self._process is not None:
            raise MCPClientError("Client already running")
        try:
            logger.debug("Launching MCP subprocess: %s", " ".join(self.command))
            self._process = subprocess.Popen(
                self.command,
                cwd=self.cwd,
                env=self.env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        except FileNotFoundError as exc:
            logger.error("MCP command not found: %s", exc)
            raise MCPClientError(f"Failed to start MCP process: {exc}") from exc
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._process is None:
            return
        try:
            if self._process.stdin:
                try:
                    self._process.stdin.close()
                except Exception:
                    logger.debug("Ignoring MCP stdin close error", exc_info=True)
            if self._process.stdout:
                try:
                    self._process.stdout.close()
                except Exception:
                    logger.debug("Ignoring MCP stdout close error", exc_info=True)
            if self._process.stderr:
                try:
                    stderr_data = self._process.stderr.read()
                    if stderr_data:
                        logger.warning("MCP stderr: %s", stderr_data.decode("utf-8", errors="ignore"))
                    self._process.stderr.close()
                except Exception:
                    logger.debug("Ignoring MCP stderr close error", exc_info=True)
            self._process.terminate()
        finally:
            try:
                self._process.wait(timeout=5)
            except Exception:
                logger.debug("MCP process did not terminate in time", exc_info=True)
            self._process = None

    def initialize(self, params: Optional[Dict[str, object]] = None) -> JSONRPCResponse:
        payload = params or {"capabilities": ["run_task"]}
        return self.call("initialize", payload)

    def run_task(self, params: Dict[str, object]) -> JSONRPCResponse:
        return self.call("run_task", params)

    def call(self, method: str, params: Dict[str, object]) -> JSONRPCResponse:
        request_id = self._next_id()
        request = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": params,
        }
        self._send_message(request)
        deadline = time.time() + self.timeout
        retries = 0
        while True:
            response = self._read_message(deadline)
            if response is None:
                retries += 1
                logger.warning(
                    "Timed out waiting for MCP response to %s (attempt %s)",
                    method,
                    retries,
                )
                if retries >= 3:
                    raise MCPClientError(f"Timeout waiting for response to {method}")
                continue
            if response.get("id") == request_id:
                if "error" in response:
                    logger.error("MCP error response: %s", response["error"])
                    raise MCPClientError(f"MCP error: {response['error']}")
                return JSONRPCResponse(payload=response, raw=json.dumps(response))
            logger.debug("Ignoring MCP notification: %s", response)

    def _send_message(self, payload: Dict[str, object]) -> None:
        if self._process is None or self._process.stdin is None:
            raise MCPClientError("MCP process is not running")
        encoded = json.dumps(payload).encode("utf-8")
        header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("utf-8")
        with self._lock:
            try:
                self._process.stdin.write(header)
                self._process.stdin.write(encoded)
                self._process.stdin.flush()
            except Exception as exc:  # pragma: no cover
                logger.error("Failed to write to MCP process: %s", exc)
                raise MCPClientError(f"Failed to write to MCP process: {exc}") from exc

    def _read_message(self, deadline: float) -> Optional[Dict[str, object]]:
        if self._process is None or self._process.stdout is None:
            raise MCPClientError("MCP process is not running")
        stdout = self._process.stdout
        while time.time() < deadline:
            header = self._read_until_blank_line(stdout, deadline)
            if header is None:
                return None
            try:
                content_length = self._parse_content_length(header)
            except ValueError as exc:
                logger.error("Invalid MCP header: %s", header)
                raise MCPClientError(f"Invalid MCP header: {header!r}") from exc
            body = self._read_exact(stdout, content_length, deadline)
            if body is None:
                return None
            try:
                message = json.loads(body.decode("utf-8"))
                logger.debug("Received MCP message: %s", message)
                return message
            except json.JSONDecodeError as exc:
                logger.error("Failed to decode MCP message: %s", body)
                raise MCPClientError(f"Failed to decode MCP message: {body!r}") from exc
        return None

    def _read_until_blank_line(self, stream, deadline: float) -> Optional[bytes]:
        buffer = bytearray()
        while time.time() < deadline:
            chunk = stream.readline()
            if not chunk:
                time.sleep(0.01)
                continue
            buffer.extend(chunk)
            if buffer.endswith(b"\r\n\r\n"):
                return bytes(buffer)
            if len(buffer) > 4096:
                raise MCPClientError("Header exceeded maximum size")
        return None

    def _read_exact(self, stream, length: int, deadline: float) -> Optional[bytes]:
        data = bytearray()
        while len(data) < length and time.time() < deadline:
            chunk = stream.read(length - len(data))
            if not chunk:
                time.sleep(0.01)
                continue
            data.extend(chunk)
        if len(data) != length:
            return None
        return bytes(data)

    @staticmethod
    def _parse_content_length(header: bytes) -> int:
        text = header.decode("utf-8", errors="ignore")
        for line in text.splitlines():
            if line.lower().startswith("content-length"):
                _, value = line.split(":", 1)
                return int(value.strip())
        raise ValueError("Content-Length header missing")

    def _next_id(self) -> int:
        with self._lock:
            self._id += 1
            return self._id


__all__ = ["MCPSubprocessClient", "MCPClientError", "JSONRPCResponse"]