# CLI Integration Technical Specifications

## Overview

This document provides detailed technical specifications and implementation patterns for integrating AI CLI tools into Nova Forge. It serves as the implementation guide for developers working on CODEX-001 and subsequent tasks.

## 1. Bridge Connector Implementation

### 1.1 Base Bridge Connector Class

```python
# File: connectors/mcp/cli_bridge.py

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List
import asyncio
import subprocess
import json
import re

from connectors.mcp.base import BaseMCPConnector
from connectors.agents.base import BaseAgentConnector
from forge_orchestrator.config.cli_config import CLIToolConfig
from forge_orchestrator.schemas.connector import ConnectorRequest, ConnectorResult


class MCPCLIBridgeConnector(BaseMCPConnector):
    """
    Bridge connector that adapts CLI execution to MCP interface.
    This allows CLI tools to be used wherever MCP connectors are expected.
    """

    def __init__(
        self,
        cli_connector: BaseAgentConnector,
        tool_config: CLIToolConfig,
        sandbox_enabled: bool = True
    ):
        """
        Initialize bridge connector.

        Args:
            cli_connector: Underlying CLI connector implementation
            tool_config: Configuration for the specific CLI tool
            sandbox_enabled: Whether to enable sandboxed execution
        """
        super().__init__(
            name=tool_config.name,
            mcp_command=tool_config.command,
            simulated=False  # Always use real execution
        )
        self.cli_connector = cli_connector
        self.tool_config = tool_config
        self.sandbox_enabled = sandbox_enabled
        self.translator = ProtocolTranslator(tool_config)

    async def _execute_mcp(self, request: ConnectorRequest) -> ConnectorResult:
        """Execute using real CLI tool through the bridge."""
        try:
            # Translate MCP request to CLI prompt
            cli_prompt = self.translator.translate_request(request)

            # Prepare execution context
            context = self._prepare_context(request)

            # Execute through CLI connector
            cli_output = await self._execute_with_retry(cli_prompt, context)

            # Translate CLI output to MCP result
            result = self.translator.translate_response(cli_output, request)

            return result

        except Exception as e:
            self.logger.error(f"CLI execution failed: {e}")
            return ConnectorResult(
                success=False,
                error=str(e),
                artifacts=[],
                metadata={"error_type": type(e).__name__}
            )

    async def _execute_with_retry(
        self,
        prompt: str,
        context: Dict[str, Any]
    ) -> Any:
        """Execute CLI command with retry logic."""
        max_retries = self.tool_config.max_retries
        retry_delay = self.tool_config.retry_delay

        for attempt in range(max_retries + 1):
            try:
                result = await self.cli_connector.execute(
                    prompt=prompt,
                    context=context,
                    timeout=self.tool_config.timeout
                )

                if result.exit_code == 0:
                    return result

                if attempt < max_retries:
                    await asyncio.sleep(retry_delay * (2 ** attempt))  # Exponential backoff

            except asyncio.TimeoutError:
                if attempt < max_retries:
                    self.logger.warning(f"Timeout on attempt {attempt + 1}, retrying...")
                    await asyncio.sleep(retry_delay)
                else:
                    raise

        raise Exception(f"CLI execution failed after {max_retries + 1} attempts")

    def _prepare_context(self, request: ConnectorRequest) -> Dict[str, Any]:
        """Prepare execution context from request."""
        return {
            "task_id": request.task_id,
            "working_directory": self.tool_config.working_directory or request.working_directory,
            "files": request.files or [],
            "metadata": request.metadata or {},
            "environment": self._prepare_environment(request)
        }

    def _prepare_environment(self, request: ConnectorRequest) -> Dict[str, str]:
        """Prepare environment variables for CLI execution."""
        env = os.environ.copy()

        # Add tool-specific environment variables
        env.update(self.tool_config.environment_vars)

        # Add request-specific variables
        env["FORGE_TASK_ID"] = request.task_id
        env["FORGE_MODE"] = "cli"

        # Remove sensitive variables if sandboxed
        if self.sandbox_enabled:
            sensitive_vars = [
                "AWS_SECRET_ACCESS_KEY", "GITHUB_TOKEN",
                "API_KEY", "DATABASE_URL", "JWT_SECRET"
            ]
            for var in sensitive_vars:
                env.pop(var, None)

        return env
```

### 1.2 Protocol Translator

```python
# File: connectors/mcp/protocol_translator.py

import json
import re
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from forge_orchestrator.schemas.connector import ConnectorRequest, ConnectorResult, Artifact


class ProtocolTranslator:
    """
    Translates between MCP protocol and CLI interfaces.
    Handles prompt construction and response parsing.
    """

    def __init__(self, tool_config: CLIToolConfig):
        self.tool_config = tool_config
        self.artifact_parser = ArtifactParser()

    def translate_request(self, request: ConnectorRequest) -> str:
        """
        Translate MCP request to CLI prompt format.

        Different CLI tools expect different prompt formats.
        This method constructs the appropriate format based on the tool.
        """
        if self.tool_config.name == "claude":
            return self._format_claude_prompt(request)
        elif self.tool_config.name == "codex":
            return self._format_codex_prompt(request)
        elif self.tool_config.name == "gemini":
            return self._format_gemini_prompt(request)
        elif self.tool_config.name == "cursor":
            return self._format_cursor_prompt(request)
        else:
            return self._format_generic_prompt(request)

    def _format_claude_prompt(self, request: ConnectorRequest) -> str:
        """Format prompt for Claude CLI."""
        prompt_parts = []

        # Main instruction
        prompt_parts.append(request.prompt)

        # Add context if available
        if request.context:
            prompt_parts.append("\nContext:")
            for key, value in request.context.items():
                prompt_parts.append(f"  {key}: {value}")

        # Add file references
        if request.files:
            prompt_parts.append("\nRelevant files:")
            for file in request.files:
                prompt_parts.append(f"  - {file}")

        # Add specific instructions for Claude
        if "code_generation" in self.tool_config.capabilities:
            prompt_parts.append("\nPlease provide complete, working code with proper error handling.")

        return "\n".join(prompt_parts)

    def _format_codex_prompt(self, request: ConnectorRequest) -> str:
        """Format prompt for Codex CLI."""
        # Codex prefers more structured prompts
        prompt = {
            "task": request.prompt,
            "context": request.context or {},
            "files": request.files or [],
            "mode": "completion"  # or "edit", "explain"
        }
        return json.dumps(prompt, indent=2)

    def _format_gemini_prompt(self, request: ConnectorRequest) -> str:
        """Format prompt for Gemini CLI."""
        # Gemini supports multimodal inputs
        prompt_parts = [request.prompt]

        if request.context and "images" in request.context:
            prompt_parts.append(f"\nImages: {request.context['images']}")

        if request.files:
            prompt_parts.append(f"\nAnalyze these files: {', '.join(request.files)}")

        return "\n".join(prompt_parts)

    def _format_cursor_prompt(self, request: ConnectorRequest) -> str:
        """Format prompt for Cursor CLI."""
        # Cursor is optimized for UI/frontend tasks
        return f"""
Task: {request.prompt}
Type: {request.context.get('component_type', 'react')}
Files: {', '.join(request.files) if request.files else 'None'}
Framework: {request.context.get('framework', 'Next.js')}
"""

    def _format_generic_prompt(self, request: ConnectorRequest) -> str:
        """Generic prompt format for unknown tools."""
        return f"{request.prompt}\n\nContext: {json.dumps(request.context)}"

    def translate_response(
        self,
        cli_output: Any,
        request: ConnectorRequest
    ) -> ConnectorResult:
        """
        Translate CLI output to MCP result format.

        Parses CLI output to extract:
        - Generated artifacts (files, code blocks)
        - Execution metadata
        - Success/failure status
        """
        try:
            # Parse artifacts from output
            artifacts = self.artifact_parser.parse(
                cli_output.stdout,
                request.task_id
            )

            # Extract metadata
            metadata = self._extract_metadata(cli_output)

            return ConnectorResult(
                success=(cli_output.exit_code == 0),
                output=cli_output.stdout,
                error=cli_output.stderr if cli_output.exit_code != 0 else None,
                artifacts=artifacts,
                metadata=metadata
            )
        except Exception as e:
            return ConnectorResult(
                success=False,
                error=f"Failed to parse CLI output: {e}",
                artifacts=[],
                metadata={"parse_error": str(e)}
            )

    def _extract_metadata(self, cli_output: Any) -> Dict[str, Any]:
        """Extract metadata from CLI output."""
        metadata = {
            "exit_code": cli_output.exit_code,
            "execution_time": getattr(cli_output, "execution_time", None),
            "tool": self.tool_config.name
        }

        # Try to extract token usage if present
        token_pattern = r"Tokens used: (\d+)"
        if match := re.search(token_pattern, cli_output.stdout):
            metadata["tokens_used"] = int(match.group(1))

        return metadata


class ArtifactParser:
    """
    Parses CLI output to extract generated artifacts.
    Supports multiple formats: code blocks, file references, etc.
    """

    def parse(self, output: str, task_id: str) -> List[Artifact]:
        """Parse artifacts from CLI output."""
        artifacts = []

        # Parse code blocks
        artifacts.extend(self._parse_code_blocks(output, task_id))

        # Parse file references
        artifacts.extend(self._parse_file_references(output, task_id))

        # Parse inline JSON artifacts
        artifacts.extend(self._parse_json_artifacts(output, task_id))

        return artifacts

    def _parse_code_blocks(self, output: str, task_id: str) -> List[Artifact]:
        """Extract code blocks from markdown-formatted output."""
        artifacts = []
        pattern = r"```(\w+)?\n(.*?)```"

        for match in re.finditer(pattern, output, re.DOTALL):
            language = match.group(1) or "text"
            content = match.group(2)

            # Try to extract filename from comments
            filename = self._extract_filename(content, language)

            artifacts.append(Artifact(
                type="code",
                path=filename or f"{task_id}_{len(artifacts)}.{language}",
                content=content,
                metadata={"language": language}
            ))

        return artifacts

    def _parse_file_references(self, output: str, task_id: str) -> List[Artifact]:
        """Extract file creation/modification references."""
        artifacts = []
        patterns = [
            r"Created file: (.+)",
            r"Modified file: (.+)",
            r"Generated: (.+)",
            r"Saved to: (.+)"
        ]

        for pattern in patterns:
            for match in re.finditer(pattern, output):
                filepath = match.group(1).strip()

                # Try to read the file content
                content = self._try_read_file(filepath)

                artifacts.append(Artifact(
                    type="file",
                    path=filepath,
                    content=content,
                    metadata={"source": "file_reference"}
                ))

        return artifacts

    def _parse_json_artifacts(self, output: str, task_id: str) -> List[Artifact]:
        """Extract JSON-formatted artifacts."""
        artifacts = []
        pattern = r"<artifact>(.*?)</artifact>"

        for match in re.finditer(pattern, output, re.DOTALL):
            try:
                artifact_data = json.loads(match.group(1))
                artifacts.append(Artifact(**artifact_data))
            except json.JSONDecodeError:
                pass

        return artifacts

    def _extract_filename(self, content: str, language: str) -> Optional[str]:
        """Try to extract filename from code comments."""
        patterns = [
            r"#\s*(?:File|Filename):\s*(.+)",  # Python/Shell style
            r"//\s*(?:File|Filename):\s*(.+)",  # C/JS style
            r"--\s*(?:File|Filename):\s*(.+)",  # SQL style
        ]

        for pattern in patterns:
            if match := re.search(pattern, content):
                return match.group(1).strip()

        return None

    def _try_read_file(self, filepath: str) -> Optional[str]:
        """Attempt to read file content if it exists."""
        try:
            with open(filepath, 'r') as f:
                return f.read()
        except:
            return None
```

## 2. CLI Execution Patterns

### 2.1 Direct Execution Pattern

```python
# File: connectors/patterns/direct_execution.py

import subprocess
import asyncio
from typing import Optional, Dict, Any

class DirectCLIExecutor:
    """Direct execution of CLI commands without session state."""

    def __init__(self, config: CLIConfiguration):
        self.config = config
        self.sandbox = CLISandbox(config.security) if config.security.sandbox_enabled else None

    async def execute(
        self,
        command: List[str],
        working_dir: str,
        env: Dict[str, str],
        timeout: int
    ) -> subprocess.CompletedProcess:
        """Execute CLI command directly."""

        if self.sandbox:
            # Execute in sandbox
            return await self.sandbox.execute_async(
                command=command,
                working_dir=working_dir,
                env=env,
                timeout=timeout
            )
        else:
            # Direct execution
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=working_dir,
                env=env
            )

            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=timeout
                )
                return subprocess.CompletedProcess(
                    args=command,
                    returncode=process.returncode,
                    stdout=stdout.decode('utf-8'),
                    stderr=stderr.decode('utf-8')
                )
            except asyncio.TimeoutError:
                process.kill()
                raise TimeoutError(f"Command exceeded timeout of {timeout}s")
```

### 2.2 Session-Based Execution Pattern

```python
# File: connectors/patterns/session_execution.py

import asyncio
from typing import Dict, Optional, Any
from dataclasses import dataclass
from datetime import datetime, timedelta

@dataclass
class CLISession:
    """Represents a CLI session with state."""

    session_id: str
    cli_name: str
    created_at: datetime
    last_used: datetime
    context: Dict[str, Any]
    history: List[Dict[str, Any]]
    process: Optional[asyncio.subprocess.Process] = None

class SessionCLIExecutor:
    """Manages persistent CLI sessions for stateful interactions."""

    def __init__(self, config: CLIConfiguration):
        self.config = config
        self.sessions: Dict[str, CLISession] = {}
        self.session_timeout = config.execution.session_timeout

    async def execute_in_session(
        self,
        session_id: str,
        cli_name: str,
        prompt: str,
        create_if_missing: bool = True
    ) -> Dict[str, Any]:
        """Execute command in a persistent session."""

        # Get or create session
        session = await self._get_or_create_session(
            session_id, cli_name, create_if_missing
        )

        # Check session validity
        if self._is_session_expired(session):
            await self._close_session(session_id)
            if create_if_missing:
                session = await self._create_session(session_id, cli_name)
            else:
                raise SessionExpiredError(f"Session {session_id} has expired")

        # Execute in session context
        result = await self._execute_in_context(session, prompt)

        # Update session
        session.last_used = datetime.now()
        session.history.append({
            "timestamp": datetime.now().isoformat(),
            "prompt": prompt,
            "result": result
        })

        return result

    async def _create_session(self, session_id: str, cli_name: str) -> CLISession:
        """Create a new CLI session."""

        # Start persistent CLI process
        command = [self.config.get_tool_config(cli_name).command, "--interactive"]

        process = await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )

        session = CLISession(
            session_id=session_id,
            cli_name=cli_name,
            created_at=datetime.now(),
            last_used=datetime.now(),
            context={},
            history=[],
            process=process
        )

        self.sessions[session_id] = session
        return session

    async def _execute_in_context(
        self,
        session: CLISession,
        prompt: str
    ) -> Dict[str, Any]:
        """Execute prompt in session context."""

        if not session.process:
            raise SessionError("Session process not available")

        # Add context from history
        contextualized_prompt = self._add_context(prompt, session.context)

        # Send to process
        session.process.stdin.write(contextualized_prompt.encode() + b'\n')
        await session.process.stdin.drain()

        # Read response
        response = await self._read_until_prompt(session.process)

        return {
            "output": response,
            "session_id": session.session_id,
            "context_used": session.context
        }

    def _is_session_expired(self, session: CLISession) -> bool:
        """Check if session has expired."""
        expiry_time = session.last_used + timedelta(seconds=self.session_timeout)
        return datetime.now() > expiry_time
```

### 2.3 Parallel Execution Pattern

```python
# File: connectors/patterns/parallel_execution.py

import asyncio
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

@dataclass
class ParallelTask:
    """Task for parallel execution."""

    task_id: str
    cli_name: str
    prompt: str
    priority: int = 0
    dependencies: List[str] = None

class ParallelCLIExecutor:
    """Executes multiple CLI tasks in parallel with dependency management."""

    def __init__(self, config: CLIConfiguration):
        self.config = config
        self.max_parallel = config.execution.parallel_execution_limit
        self.executor = ThreadPoolExecutor(max_workers=self.max_parallel)
        self.semaphore = asyncio.Semaphore(self.max_parallel)
        self.results: Dict[str, Any] = {}

    async def execute_parallel(
        self,
        tasks: List[ParallelTask],
        progress_callback=None
    ) -> Dict[str, Any]:
        """Execute multiple tasks in parallel with dependency resolution."""

        # Build dependency graph
        task_graph = self._build_dependency_graph(tasks)

        # Execute in waves based on dependencies
        results = {}
        completed = set()

        while len(completed) < len(tasks):
            # Find tasks ready to execute
            ready_tasks = [
                task for task in tasks
                if task.task_id not in completed
                and self._dependencies_met(task, completed)
            ]

            if not ready_tasks:
                raise DependencyError("Circular dependency detected")

            # Execute ready tasks in parallel
            wave_results = await asyncio.gather(*[
                self._execute_with_limit(task, progress_callback)
                for task in ready_tasks
            ])

            # Store results
            for task, result in zip(ready_tasks, wave_results):
                results[task.task_id] = result
                completed.add(task.task_id)
                self.results[task.task_id] = result

        return results

    async def _execute_with_limit(
        self,
        task: ParallelTask,
        progress_callback=None
    ) -> Any:
        """Execute task with concurrency limit."""

        async with self.semaphore:
            # Notify progress
            if progress_callback:
                await progress_callback("started", task.task_id)

            try:
                # Get CLI connector
                connector = self._get_connector(task.cli_name)

                # Execute
                result = await connector.execute(
                    prompt=self._inject_dependencies(task),
                    timeout=self.config.default_timeout
                )

                # Notify completion
                if progress_callback:
                    await progress_callback("completed", task.task_id)

                return result

            except Exception as e:
                if progress_callback:
                    await progress_callback("failed", task.task_id, str(e))
                raise

    def _inject_dependencies(self, task: ParallelTask) -> str:
        """Inject results from dependencies into prompt."""

        if not task.dependencies:
            return task.prompt

        # Add dependency results to context
        context_parts = [task.prompt, "\n\nContext from dependencies:"]

        for dep_id in task.dependencies:
            if dep_id in self.results:
                result = self.results[dep_id]
                context_parts.append(f"\n[{dep_id}]: {result.get('summary', 'No summary')}")

        return "\n".join(context_parts)

    def _dependencies_met(self, task: ParallelTask, completed: set) -> bool:
        """Check if all dependencies are completed."""
        if not task.dependencies:
            return True
        return all(dep in completed for dep in task.dependencies)

    def _build_dependency_graph(self, tasks: List[ParallelTask]) -> Dict[str, List[str]]:
        """Build dependency graph for task execution."""
        graph = {}
        for task in tasks:
            graph[task.task_id] = task.dependencies or []
        return graph
```

## 3. Security Implementation

### 3.1 Sandbox Implementation

```python
# File: connectors/security/sandbox.py

import os
import resource
import subprocess
from typing import Dict, List, Optional, Any
from pathlib import Path

class CLISandbox:
    """
    Secure sandbox for CLI execution.
    Implements defense-in-depth with multiple security layers.
    """

    def __init__(self, security_config: CLISecurityConfig):
        self.config = security_config
        self.filesystem_guard = FilesystemGuard(security_config)
        self.resource_limiter = ResourceLimiter(security_config)
        self.command_validator = CommandValidator(security_config)

    async def execute_async(
        self,
        command: List[str],
        working_dir: str,
        env: Dict[str, str],
        timeout: int
    ) -> subprocess.CompletedProcess:
        """Execute command in async sandboxed environment."""

        # Validate command
        self.command_validator.validate(command)

        # Validate working directory
        self.filesystem_guard.validate_directory(working_dir)

        # Prepare secure environment
        secure_env = self._prepare_secure_environment(env)

        # Execute based on mode
        if self.config.execution_mode == "docker":
            return await self._execute_docker(command, working_dir, secure_env, timeout)
        else:
            return await self._execute_subprocess(command, working_dir, secure_env, timeout)

    async def _execute_docker(
        self,
        command: List[str],
        working_dir: str,
        env: Dict[str, str],
        timeout: int
    ) -> subprocess.CompletedProcess:
        """Execute in Docker container for maximum isolation."""

        docker_cmd = [
            "docker", "run",
            "--rm",  # Remove container after execution
            "--network", "none" if not self.config.network_access else "bridge",
            "--memory", f"{self.config.resource_limits['memory_mb']}m",
            "--cpus", str(self.config.resource_limits['cpu_cores']),
            "--read-only",  # Read-only root filesystem
            "-v", f"{working_dir}:/workspace:rw",
            "-w", "/workspace",
            "--user", "nobody",  # Run as unprivileged user
        ]

        # Add environment variables
        for key, value in env.items():
            docker_cmd.extend(["-e", f"{key}={value}"])

        # Add the actual command
        docker_cmd.extend(["forge-cli-sandbox:latest"] + command)

        process = await asyncio.create_subprocess_exec(
            *docker_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )

        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout
            )
            return subprocess.CompletedProcess(
                args=command,
                returncode=process.returncode,
                stdout=stdout.decode('utf-8'),
                stderr=stderr.decode('utf-8')
            )
        except asyncio.TimeoutError:
            process.kill()
            raise TimeoutError(f"Docker execution exceeded {timeout}s")

    async def _execute_subprocess(
        self,
        command: List[str],
        working_dir: str,
        env: Dict[str, str],
        timeout: int
    ) -> subprocess.CompletedProcess:
        """Execute in subprocess with resource limits."""

        # Prepare preexec function for resource limits (Unix only)
        preexec_fn = None
        if os.name != 'nt':  # Not Windows
            def set_limits():
                # Set memory limit
                if mem_limit := self.config.resource_limits.get('memory_mb'):
                    resource.setrlimit(
                        resource.RLIMIT_AS,
                        (mem_limit * 1024 * 1024, mem_limit * 1024 * 1024)
                    )

                # Set CPU time limit
                resource.setrlimit(
                    resource.RLIMIT_CPU,
                    (timeout, timeout)
                )

                # Set file size limit
                if file_limit := self.config.resource_limits.get('max_file_size_mb'):
                    resource.setrlimit(
                        resource.RLIMIT_FSIZE,
                        (file_limit * 1024 * 1024, file_limit * 1024 * 1024)
                    )

            preexec_fn = set_limits

        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=working_dir,
            env=env,
            preexec_fn=preexec_fn
        )

        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout
            )
            return subprocess.CompletedProcess(
                args=command,
                returncode=process.returncode,
                stdout=stdout.decode('utf-8'),
                stderr=stderr.decode('utf-8')
            )
        except asyncio.TimeoutError:
            process.kill()
            raise TimeoutError(f"Subprocess execution exceeded {timeout}s")

    def _prepare_secure_environment(self, env: Dict[str, str]) -> Dict[str, str]:
        """Prepare sanitized environment variables."""
        secure_env = env.copy()

        # Remove sensitive variables
        if self.config.environment_sanitization:
            for var in self.config.sensitive_env_vars:
                secure_env.pop(var, None)

        # Add security flags
        secure_env['FORGE_SANDBOX'] = 'true'
        secure_env['FORGE_RESTRICTED'] = 'true'

        return secure_env


class FilesystemGuard:
    """Guards filesystem access for sandboxed execution."""

    def __init__(self, security_config: CLISecurityConfig):
        self.allowed_dirs = [Path(d).resolve() for d in security_config.allowed_directories]
        self.blocked_dirs = [Path(d).resolve() for d in security_config.blocked_directories]

    def validate_directory(self, directory: str) -> None:
        """Validate directory is allowed for access."""
        dir_path = Path(directory).resolve()

        # Check if in blocked directories
        for blocked in self.blocked_dirs:
            try:
                dir_path.relative_to(blocked)
                raise SecurityError(f"Access to {directory} is blocked")
            except ValueError:
                pass

        # Check if in allowed directories
        allowed = False
        for allowed_dir in self.allowed_dirs:
            try:
                dir_path.relative_to(allowed_dir)
                allowed = True
                break
            except ValueError:
                pass

        if not allowed:
            raise SecurityError(f"Access to {directory} is not allowed")

    def validate_file(self, filepath: str) -> None:
        """Validate file access is allowed."""
        file_path = Path(filepath).resolve()
        self.validate_directory(str(file_path.parent))


class CommandValidator:
    """Validates commands for security concerns."""

    def __init__(self, security_config: CLISecurityConfig):
        self.allowed_commands = security_config.allowed_commands
        self.blocked_commands = security_config.blocked_commands

    def validate(self, command: List[str]) -> None:
        """Validate command is safe to execute."""

        if not command:
            raise ValueError("Empty command")

        cmd_str = " ".join(command)

        # Check blocked commands
        for blocked in self.blocked_commands:
            if blocked in cmd_str:
                raise SecurityError(f"Command contains blocked pattern: {blocked}")

        # Check allowed commands if whitelist exists
        if self.allowed_commands:
            base_cmd = command[0]
            if base_cmd not in self.allowed_commands:
                raise SecurityError(f"Command {base_cmd} not in allowed list")

        # Check for dangerous patterns
        dangerous_patterns = [
            r"rm\s+-rf\s+/",  # Recursive deletion from root
            r":(){ :|:& };:",  # Fork bomb
            r">\s*/dev/sd",    # Direct disk write
            r"dd\s+if=.+of=/dev/",  # Disk overwrite
        ]

        import re
        for pattern in dangerous_patterns:
            if re.search(pattern, cmd_str):
                raise SecurityError(f"Dangerous command pattern detected")


class ResourceLimiter:
    """Manages resource limits for CLI execution."""

    def __init__(self, security_config: CLISecurityConfig):
        self.limits = security_config.resource_limits

    def apply_limits(self) -> None:
        """Apply resource limits to current process (Unix only)."""

        if os.name == 'nt':
            return  # Resource limits not available on Windows

        # Memory limit
        if memory_mb := self.limits.get('memory_mb'):
            resource.setrlimit(
                resource.RLIMIT_AS,
                (memory_mb * 1024 * 1024, memory_mb * 1024 * 1024)
            )

        # Process limit
        if max_processes := self.limits.get('max_processes'):
            resource.setrlimit(
                resource.RLIMIT_NPROC,
                (max_processes, max_processes)
            )

        # File descriptor limit
        if max_files := self.limits.get('max_open_files'):
            resource.setrlimit(
                resource.RLIMIT_NOFILE,
                (max_files, max_files)
            )
```

## 4. Integration with ConnectorService

### 4.1 Enhanced ConnectorService

```python
# File: backend/forge_orchestrator/forge_orchestrator/connector_service_enhanced.py

from typing import Dict, Optional, List, Any
import asyncio

from forge_orchestrator.connector_service import ConnectorService
from forge_orchestrator.config import Settings
from forge_orchestrator.config.cli_config import CLIConfiguration, load_cli_config
from connectors.mcp.cli_bridge import MCPCLIBridgeConnector
from connectors.agents.claude_cli_connector import ClaudeCLIConnector
from connectors.agents.codex_cli_connector import CodexCLIConnector
from connectors.agents.gemini_cli_connector import GeminiCLIConnector


class EnhancedConnectorService(ConnectorService):
    """
    Extended ConnectorService with CLI integration support.
    Maintains backward compatibility while adding CLI capabilities.
    """

    def __init__(self, settings: Settings):
        super().__init__(settings)
        self.cli_config = load_cli_config()
        self.cli_health_checker = CLIHealthChecker(self.cli_config)

    def register_defaults(self) -> None:
        """Register default connectors based on configuration."""

        if self.cli_config.enabled:
            # CLI mode enabled
            self._register_cli_connectors()
            self.logger.info("Registered CLI connectors")
        else:
            # Original MCP mode
            super().register_defaults()

    def _register_cli_connectors(self) -> None:
        """Register CLI-based bridge connectors."""

        # Check CLI tool availability
        availability = self.cli_config.validate_installation()

        # Register Claude CLI
        if availability.get('claude'):
            claude_cli = ClaudeCLIConnector(
                command=self.cli_config.claude.command
            )
            claude_bridge = MCPCLIBridgeConnector(
                cli_connector=claude_cli,
                tool_config=self.cli_config.claude,
                sandbox_enabled=self.cli_config.security.sandbox_enabled
            )
            self.register("codex", claude_bridge)
            self.logger.info("Registered Claude CLI connector")
        else:
            self.logger.warning("Claude CLI not available")

        # Register Codex CLI
        if availability.get('codex'):
            codex_cli = CodexCLIConnector(
                command=self.cli_config.codex.command
            )
            codex_bridge = MCPCLIBridgeConnector(
                cli_connector=codex_cli,
                tool_config=self.cli_config.codex,
                sandbox_enabled=self.cli_config.security.sandbox_enabled
            )
            self.register("codex", codex_bridge)
            self.logger.info("Registered Codex CLI connector")
        else:
            self.logger.warning("Codex CLI not available")

        # Register Gemini CLI
        if availability.get('gemini'):
            gemini_cli = GeminiCLIConnector(
                command=self.cli_config.gemini.command
            )
            gemini_bridge = MCPCLIBridgeConnector(
                cli_connector=gemini_cli,
                tool_config=self.cli_config.gemini,
                sandbox_enabled=self.cli_config.security.sandbox_enabled
            )
            self.register("gemini", gemini_bridge)
            self.logger.info("Registered Gemini CLI connector")
        else:
            self.logger.warning("Gemini CLI not available")

    async def health_check(self) -> Dict[str, Any]:
        """Perform health check on all connectors."""

        base_health = await super().health_check()

        if self.cli_config.enabled:
            # Add CLI-specific health checks
            cli_health = await self.cli_health_checker.check_all()
            base_health['cli_tools'] = cli_health

        return base_health

    async def get_connector_for_task(
        self,
        task_type: str,
        capabilities: List[str]
    ) -> Optional[str]:
        """Get best connector for a specific task."""

        if not self.cli_config.enabled:
            return await super().get_connector_for_task(task_type, capabilities)

        # Match capabilities to CLI tools
        for tool_name, tool_config in self.cli_config.get_all_tools().items():
            if any(cap in tool_config.capabilities for cap in capabilities):
                if self.is_connector_available(tool_name):
                    return tool_name

        return None


class CLIHealthChecker:
    """Health checker for CLI tools."""

    def __init__(self, config: CLIConfiguration):
        self.config = config

    async def check_all(self) -> Dict[str, Dict[str, Any]]:
        """Check health of all CLI tools."""
        results = {}

        for tool_name, tool_config in self.config.get_all_tools().items():
            results[tool_name] = await self.check_tool(tool_config)

        return results

    async def check_tool(self, tool_config: CLIToolConfig) -> Dict[str, Any]:
        """Check health of a specific CLI tool."""

        try:
            # Try to run version command
            process = await asyncio.create_subprocess_exec(
                tool_config.command,
                "--version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=5
            )

            if process.returncode == 0:
                return {
                    "status": "healthy",
                    "version": stdout.decode('utf-8').strip(),
                    "available": True
                }
            else:
                return {
                    "status": "unhealthy",
                    "error": stderr.decode('utf-8').strip(),
                    "available": False
                }

        except asyncio.TimeoutError:
            return {
                "status": "timeout",
                "available": False
            }
        except FileNotFoundError:
            return {
                "status": "not_found",
                "available": False
            }
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "available": False
            }
```

## 5. Testing Framework

### 5.1 Unit Tests

```python
# File: tests/test_cli_integration.py

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch

from connectors.mcp.cli_bridge import MCPCLIBridgeConnector
from connectors.mcp.protocol_translator import ProtocolTranslator
from forge_orchestrator.config.cli_config import CLIConfiguration, CLIToolConfig


class TestCLIBridgeConnector:
    """Test suite for CLI bridge connector."""

    @pytest.fixture
    def mock_cli_connector(self):
        """Create mock CLI connector."""
        connector = Mock()
        connector.execute = AsyncMock()
        return connector

    @pytest.fixture
    def tool_config(self):
        """Create test tool configuration."""
        return CLIToolConfig(
            name="test_cli",
            command="test-cli",
            timeout=30,
            max_retries=2
        )

    @pytest.mark.asyncio
    async def test_successful_execution(self, mock_cli_connector, tool_config):
        """Test successful CLI execution through bridge."""

        # Setup
        bridge = MCPCLIBridgeConnector(
            cli_connector=mock_cli_connector,
            tool_config=tool_config
        )

        mock_cli_connector.execute.return_value = Mock(
            stdout="Generated code",
            stderr="",
            exit_code=0
        )

        request = Mock(
            task_id="task-123",
            prompt="Generate Python code",
            context={},
            files=[]
        )

        # Execute
        result = await bridge._execute_mcp(request)

        # Assert
        assert result.success is True
        assert "Generated code" in result.output
        mock_cli_connector.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_retry_on_failure(self, mock_cli_connector, tool_config):
        """Test retry mechanism on CLI failure."""

        # Setup
        bridge = MCPCLIBridgeConnector(
            cli_connector=mock_cli_connector,
            tool_config=tool_config
        )

        # First call fails, second succeeds
        mock_cli_connector.execute.side_effect = [
            Mock(stdout="", stderr="Error", exit_code=1),
            Mock(stdout="Success", stderr="", exit_code=0)
        ]

        request = Mock(
            task_id="task-456",
            prompt="Test prompt",
            context={},
            files=[]
        )

        # Execute
        result = await bridge._execute_mcp(request)

        # Assert
        assert result.success is True
        assert mock_cli_connector.execute.call_count == 2


class TestProtocolTranslator:
    """Test suite for protocol translator."""

    def test_claude_prompt_formatting(self):
        """Test Claude-specific prompt formatting."""

        translator = ProtocolTranslator(
            CLIToolConfig(name="claude", command="claude")
        )

        request = Mock(
            prompt="Generate a function",
            context={"language": "Python"},
            files=["main.py", "utils.py"]
        )

        prompt = translator.translate_request(request)

        assert "Generate a function" in prompt
        assert "language: Python" in prompt
        assert "main.py" in prompt
        assert "utils.py" in prompt

    def test_artifact_parsing(self):
        """Test artifact extraction from CLI output."""

        translator = ProtocolTranslator(
            CLIToolConfig(name="test", command="test")
        )

        cli_output = Mock(
            stdout="""
            Here's the code:
            ```python
            def hello():
                print("Hello, World!")
            ```
            Created file: hello.py
            """,
            stderr="",
            exit_code=0
        )

        request = Mock(task_id="task-789")
        result = translator.translate_response(cli_output, request)

        assert result.success is True
        assert len(result.artifacts) > 0

        # Check code artifact
        code_artifacts = [a for a in result.artifacts if a.type == "code"]
        assert len(code_artifacts) > 0
        assert "def hello():" in code_artifacts[0].content
```

### 5.2 Integration Tests

```python
# File: tests/integration/test_cli_e2e.py

import pytest
import os
from pathlib import Path

from forge_orchestrator.app import create_app
from forge_orchestrator.config import Settings
from forge_orchestrator.config.cli_config import CLIConfiguration


@pytest.mark.integration
class TestCLIIntegration:
    """End-to-end integration tests for CLI execution."""

    @pytest.fixture
    async def app(self):
        """Create test application with CLI mode."""
        settings = Settings()
        settings.use_cli_mode = True
        app = create_app(settings)
        return app

    @pytest.mark.asyncio
    async def test_claude_cli_execution(self, app):
        """Test real Claude CLI execution."""

        # Skip if Claude CLI not available
        config = CLIConfiguration()
        if not config.validate_installation().get('claude'):
            pytest.skip("Claude CLI not installed")

        # Create test request
        request_data = {
            "task_id": "test-claude-001",
            "prompt": "Write a simple Hello World function in Python",
            "connector": "claude"
        }

        # Execute through API
        async with app.test_client() as client:
            response = await client.post("/api/execute", json=request_data)
            assert response.status_code == 200

            result = response.json()
            assert result['success'] is True
            assert 'def' in result['output']
            assert 'print' in result['output']

    @pytest.mark.asyncio
    async def test_parallel_cli_execution(self, app):
        """Test parallel execution of multiple CLI tools."""

        tasks = [
            {
                "task_id": "parallel-1",
                "prompt": "Generate Python code",
                "connector": "claude"
            },
            {
                "task_id": "parallel-2",
                "prompt": "Generate JavaScript code",
                "connector": "codex"
            }
        ]

        async with app.test_client() as client:
            # Submit parallel tasks
            responses = await asyncio.gather(*[
                client.post("/api/execute", json=task)
                for task in tasks
            ])

            # Verify all succeeded
            for response in responses:
                assert response.status_code == 200
                result = response.json()
                assert result['success'] is True
```

## 6. Migration Checklist

### Pre-Migration
- [ ] Install all required CLI tools (claude, codex, gemini, cursor)
- [ ] Verify CLI tools are accessible in PATH
- [ ] Backup current configuration
- [ ] Review security settings

### Configuration
- [ ] Create `.env.cli` with CLI-specific settings
- [ ] Update `config.yaml` with CLI configuration
- [ ] Set `FORGE_USE_CLI_MODE=true`
- [ ] Configure sandbox settings

### Implementation
- [ ] Deploy CLI bridge connectors
- [ ] Update ConnectorService with CLI support
- [ ] Implement security sandbox
- [ ] Add monitoring and logging

### Testing
- [ ] Run unit tests for bridge connectors
- [ ] Execute integration tests
- [ ] Perform security audit
- [ ] Load test parallel execution

### Post-Migration
- [ ] Monitor CLI execution metrics
- [ ] Review error logs
- [ ] Optimize resource limits
- [ ] Document any issues

## 7. Troubleshooting Guide

### Common Issues

#### CLI Tool Not Found
```bash
Error: Command 'claude' not found
Solution:
  - Verify CLI is installed: which claude
  - Add to PATH: export PATH=$PATH:/path/to/cli
  - Update config: FORGE_CLI_CLAUDE_CMD=/full/path/to/claude
```

#### Timeout Errors
```bash
Error: CLI execution exceeded timeout
Solution:
  - Increase timeout: FORGE_CLI_TIMEOUT=600
  - Check resource limits
  - Review task complexity
```

#### Permission Denied
```bash
Error: Permission denied accessing /workspace
Solution:
  - Check directory permissions: chmod 755 /workspace
  - Verify sandbox settings
  - Review allowed_directories configuration
```

#### Memory Limit Exceeded
```bash
Error: Resource limit exceeded
Solution:
  - Increase memory limit: FORGE_CLI_MEMORY_LIMIT=4096
  - Optimize prompt size
  - Enable output streaming
```

## 8. Performance Optimization

### Connection Pooling
```python
# Maintain persistent CLI sessions for frequently used tools
session_pool = {
    "claude": SessionCLIExecutor(config),
    "codex": SessionCLIExecutor(config),
    "gemini": SessionCLIExecutor(config)
}
```

### Output Caching
```python
# Cache frequently requested outputs
from functools import lru_cache

@lru_cache(maxsize=100)
def get_cached_response(prompt_hash: str) -> Optional[ConnectorResult]:
    # Return cached result if available
    pass
```

### Batch Processing
```python
# Process multiple prompts in a single CLI call
def batch_execute(prompts: List[str]) -> List[ConnectorResult]:
    batched_prompt = "\n---\n".join(prompts)
    result = cli_executor.execute(batched_prompt)
    return parse_batch_results(result)
```

## Conclusion

This technical specification provides the complete implementation blueprint for integrating CLI tools into Nova Forge. The architecture supports:

1. **Seamless Integration**: Bridge pattern allows CLI tools to work with existing MCP infrastructure
2. **Security**: Multiple layers of sandboxing and validation
3. **Performance**: Parallel execution, session management, and caching
4. **Flexibility**: Support for different CLI tools with unique requirements
5. **Monitoring**: Comprehensive logging and metrics

The next step is for the CODEX agent to begin implementation starting with the MCPCLIBridgeConnector class.