# Nova Forge CLI Integration Architecture

## Executive Summary

This document defines the architecture for integrating real AI CLI tools (Claude CLI, Codex CLI, Gemini CLI, Cursor CLI) into Nova Forge, replacing the current simulation mode with actual CLI execution capabilities.

## Current State Analysis

### Existing Components

1. **Dual Architecture System**
   - **MCP Connectors**: Production-ready with simulation/real modes (`connectors/mcp/`)
   - **CLI Connectors**: Basic implementations exist (`connectors/agents/`)
   - **Gap**: These systems operate independently without integration

2. **Configuration System**
   - Environment-based configuration via `Settings` class
   - Supports MCP commands but lacks CLI-specific settings
   - Uses `FORGE_USE_SIMULATED_CONNECTORS` global flag

3. **Connector Service**
   - Manages connector lifecycle and health
   - Implements concurrency control and event streaming
   - Currently MCP-focused, needs CLI extension

## Proposed Architecture

### 1. CLI-MCP Bridge Pattern

```mermaid
graph TD
    A[ConnectorService] --> B[BaseMCPConnector Interface]
    B --> C[MCP-CLI Bridge Connector]
    C --> D[CLI Executor]
    D --> E[Actual CLI Tool]

    F[ConnectorRequest] --> C
    C --> G[Protocol Translator]
    G --> H[CLI Command Builder]
    H --> D
    E --> I[Output Parser]
    I --> J[ConnectorResult]
```

### 2. Implementation Layers

#### Layer 1: Configuration Enhancement

```python
class CLIConfiguration(BaseModel):
    """CLI-specific configuration settings"""

    # Global CLI mode toggle
    use_cli_mode: bool = Field(
        default=False,
        env="FORGE_USE_CLI_MODE"
    )

    # CLI command paths
    claude_cli_command: str = Field(
        default="claude",
        env="FORGE_CLI_CLAUDE_CMD"
    )
    codex_cli_command: str = Field(
        default="codex",
        env="FORGE_CLI_CODEX_CMD"
    )
    gemini_cli_command: str = Field(
        default="gemini",
        env="FORGE_CLI_GEMINI_CMD"
    )
    cursor_cli_command: str = Field(
        default="cursor",
        env="FORGE_CLI_CURSOR_CMD"
    )

    # Execution settings
    cli_working_directory: str = Field(
        default="./workspace",
        env="FORGE_CLI_WORKING_DIR"
    )
    cli_execution_timeout: int = Field(
        default=300,
        env="FORGE_CLI_TIMEOUT"
    )
    cli_max_retries: int = Field(
        default=3,
        env="FORGE_CLI_MAX_RETRIES"
    )

    # Security settings
    cli_sandbox_enabled: bool = Field(
        default=True,
        env="FORGE_CLI_SANDBOX"
    )
    cli_memory_limit_mb: Optional[int] = Field(
        default=2048,
        env="FORGE_CLI_MEMORY_LIMIT"
    )
    cli_allowed_directories: List[str] = Field(
        default_factory=lambda: ["./workspace"],
        env="FORGE_CLI_ALLOWED_DIRS"
    )
```

#### Layer 2: Bridge Connector Implementation

```python
class MCPCLIBridgeConnector(BaseMCPConnector):
    """Bridge between MCP interface and CLI execution"""

    def __init__(self, cli_connector: BaseAgentConnector, config: CLIConfiguration):
        self.cli_connector = cli_connector
        self.config = config
        self.translator = ProtocolTranslator()

    async def _execute_real(self, request: ConnectorRequest) -> ConnectorResult:
        """Execute via real CLI tool"""
        try:
            # Translate MCP request to CLI format
            cli_prompt = self.translator.mcp_to_cli(request)

            # Execute CLI command
            cli_output = await self.cli_connector.execute_prompt(
                prompt=cli_prompt,
                context=request.context,
                working_dir=self.config.cli_working_directory
            )

            # Translate CLI output back to MCP format
            result = self.translator.cli_to_mcp(cli_output)
            return result

        except Exception as e:
            return ConnectorResult(
                success=False,
                error=str(e),
                artifacts=[]
            )
```

#### Layer 3: Protocol Translation

```python
class ProtocolTranslator:
    """Translates between MCP and CLI protocols"""

    def mcp_to_cli(self, request: ConnectorRequest) -> str:
        """Convert MCP request to CLI prompt"""
        prompt_parts = []

        # Add task description
        prompt_parts.append(f"Task: {request.task_id}")
        prompt_parts.append(f"Objective: {request.prompt}")

        # Add context if available
        if request.context:
            prompt_parts.append(f"Context: {json.dumps(request.context)}")

        # Add file references
        if request.files:
            prompt_parts.append("Files to consider:")
            for file in request.files:
                prompt_parts.append(f"  - {file}")

        return "\n".join(prompt_parts)

    def cli_to_mcp(self, cli_output: AgentOutput) -> ConnectorResult:
        """Convert CLI output to MCP result"""
        artifacts = self._parse_artifacts(cli_output.stdout)

        return ConnectorResult(
            success=(cli_output.exit_code == 0),
            output=cli_output.stdout,
            error=cli_output.stderr if cli_output.exit_code != 0 else None,
            artifacts=artifacts,
            metadata={
                "exit_code": cli_output.exit_code,
                "execution_time": cli_output.execution_time
            }
        )

    def _parse_artifacts(self, output: str) -> List[Artifact]:
        """Extract artifacts from CLI output"""
        artifacts = []

        # Parse file creations/modifications
        file_pattern = r"Created file: (.+)|Modified file: (.+)"
        for match in re.finditer(file_pattern, output):
            filepath = match.group(1) or match.group(2)
            artifacts.append(Artifact(
                type="file",
                path=filepath,
                content=self._read_file_content(filepath)
            ))

        return artifacts
```

### 3. Security Architecture

#### Sandbox Execution Environment

```python
class CLISandbox:
    """Secure execution environment for CLI tools"""

    def __init__(self, config: CLIConfiguration):
        self.config = config
        self.resource_limiter = ResourceLimiter()
        self.filesystem_guard = FilesystemGuard()

    def execute_sandboxed(self, command: List[str], working_dir: str) -> subprocess.CompletedProcess:
        """Execute command in sandboxed environment"""

        # Validate working directory
        if not self.filesystem_guard.is_allowed(working_dir):
            raise SecurityError(f"Working directory {working_dir} not allowed")

        # Prepare isolated environment
        env = self._prepare_environment()

        # Apply resource limits
        preexec_fn = self.resource_limiter.apply_limits if os.name != 'nt' else None

        # Execute with timeout and restrictions
        try:
            result = subprocess.run(
                command,
                cwd=working_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=self.config.cli_execution_timeout,
                preexec_fn=preexec_fn
            )
            return result
        except subprocess.TimeoutExpired:
            raise TimeoutError(f"CLI execution exceeded {self.config.cli_execution_timeout}s")

    def _prepare_environment(self) -> Dict[str, str]:
        """Prepare sanitized environment variables"""
        env = os.environ.copy()

        # Remove sensitive variables
        sensitive_vars = ['AWS_SECRET_KEY', 'GITHUB_TOKEN', 'API_KEY']
        for var in sensitive_vars:
            env.pop(var, None)

        # Add CLI-specific variables
        env['FORGE_CLI_MODE'] = 'true'
        env['FORGE_WORKSPACE'] = self.config.cli_working_directory

        return env
```

### 4. Integration Patterns

#### Pattern 1: Direct CLI Execution

```python
class DirectCLIPattern:
    """Direct execution of CLI commands"""

    async def execute(self, cli_name: str, prompt: str) -> AgentOutput:
        command = [cli_name, prompt]

        if self.config.cli_sandbox_enabled:
            result = self.sandbox.execute_sandboxed(command, self.config.cli_working_directory)
        else:
            result = subprocess.run(command, capture_output=True, text=True)

        return AgentOutput(
            stdout=result.stdout,
            stderr=result.stderr,
            exit_code=result.returncode
        )
```

#### Pattern 2: Session-Based Execution

```python
class SessionCLIPattern:
    """Maintains CLI session state across multiple commands"""

    def __init__(self):
        self.sessions: Dict[str, CLISession] = {}

    async def execute_in_session(self, session_id: str, cli_name: str, prompt: str) -> AgentOutput:
        if session_id not in self.sessions:
            self.sessions[session_id] = CLISession(cli_name)

        return await self.sessions[session_id].execute(prompt)
```

#### Pattern 3: Parallel Multi-Agent Execution

```python
class ParallelCLIPattern:
    """Execute multiple CLI tools in parallel for collaborative tasks"""

    async def execute_parallel(self, tasks: List[CLITask]) -> List[AgentOutput]:
        async def execute_task(task: CLITask) -> AgentOutput:
            connector = self.get_connector(task.cli_name)
            return await connector.execute(task.prompt)

        results = await asyncio.gather(*[execute_task(task) for task in tasks])
        return results
```

### 5. Service Integration

#### Updated ConnectorService

```python
class EnhancedConnectorService:
    """Extended ConnectorService with CLI support"""

    def __init__(self, config: Settings):
        self.config = config
        self.cli_config = CLIConfiguration()
        self.connectors: Dict[str, BaseConnector] = {}

    def register_defaults(self):
        """Register default connectors based on configuration"""

        if self.cli_config.use_cli_mode:
            # Register CLI-based connectors
            self._register_cli_connectors()
        elif self.config.use_simulated_connectors:
            # Register simulated connectors
            self._register_simulated_connectors()
        else:
            # Register real MCP connectors
            self._register_mcp_connectors()

    def _register_cli_connectors(self):
        """Register CLI bridge connectors"""

        # Claude CLI
        claude_cli = ClaudeCLIConnector(command=self.cli_config.claude_cli_command)
        claude_bridge = MCPCLIBridgeConnector(claude_cli, self.cli_config)
        self.register("claude", claude_bridge)

        # Codex CLI
        codex_cli = CodexCLIConnector(command=self.cli_config.codex_cli_command)
        codex_bridge = MCPCLIBridgeConnector(codex_cli, self.cli_config)
        self.register("codex", codex_bridge)

        # Similar for Gemini and Cursor...
```

## Implementation Roadmap

### Phase 1: Foundation (Week 1)
1. **Configuration Enhancement** ✅
   - Add CLI configuration schema
   - Update Settings class with CLI options
   - Create environment variable documentation

2. **Bridge Connector Implementation**
   - Create MCPCLIBridgeConnector class
   - Implement protocol translation layer
   - Add artifact parsing logic

### Phase 2: Security (Week 1-2)
1. **Sandbox Implementation**
   - Create CLISandbox class
   - Implement resource limiting
   - Add filesystem guards

2. **Security Validation**
   - Security audit of CLI execution paths
   - Penetration testing of sandbox
   - Documentation of security measures

### Phase 3: Integration (Week 2)
1. **Service Integration**
   - Update ConnectorService for CLI mode
   - Add health checks for CLI tools
   - Implement CLI-specific error handling

2. **Testing Framework**
   - Unit tests for bridge connectors
   - Integration tests for CLI execution
   - End-to-end workflow tests

### Phase 4: Multi-Agent Support (Week 3)
1. **Parallel Execution**
   - Implement parallel CLI pattern
   - Add session management
   - Create coordination protocols

2. **Performance Optimization**
   - Connection pooling for CLI tools
   - Output caching mechanisms
   - Resource usage monitoring

## Configuration Schema

### Environment Variables

```bash
# Global CLI Mode
FORGE_USE_CLI_MODE=true  # Enable CLI mode instead of MCP

# CLI Commands
FORGE_CLI_CLAUDE_CMD="claude"  # or full path: /usr/local/bin/claude
FORGE_CLI_CODEX_CMD="codex"
FORGE_CLI_GEMINI_CMD="gemini"
FORGE_CLI_CURSOR_CMD="cursor"

# Execution Settings
FORGE_CLI_WORKING_DIR="./workspace"
FORGE_CLI_TIMEOUT=300  # seconds
FORGE_CLI_MAX_RETRIES=3

# Security Settings
FORGE_CLI_SANDBOX=true
FORGE_CLI_MEMORY_LIMIT=2048  # MB
FORGE_CLI_ALLOWED_DIRS="./workspace,/tmp/forge"  # comma-separated

# Logging
FORGE_CLI_LOG_LEVEL="INFO"
FORGE_CLI_LOG_DIR="./logs/cli"
```

### Configuration File (config.yaml)

```yaml
cli:
  mode: enabled
  commands:
    claude: "claude"
    codex: "codex"
    gemini: "gemini"
    cursor: "cursor"

  execution:
    working_directory: "./workspace"
    timeout_seconds: 300
    max_retries: 3
    parallel_limit: 4

  security:
    sandbox_enabled: true
    memory_limit_mb: 2048
    cpu_limit_percent: 50
    allowed_directories:
      - "./workspace"
      - "/tmp/forge"

  logging:
    level: "INFO"
    directory: "./logs/cli"
    rotation: "daily"
```

## Testing Strategy

### Unit Tests
- Bridge connector translation logic
- Protocol converter accuracy
- Configuration loading and validation

### Integration Tests
- CLI tool availability checks
- Command execution verification
- Error handling scenarios

### End-to-End Tests
- Complete workflow from UI to CLI execution
- Multi-agent collaboration scenarios
- Performance under load

### Security Tests
- Sandbox escape attempts
- Resource limit enforcement
- Filesystem access restrictions

## Migration Guide

### Step 1: Environment Preparation
```bash
# Install CLI tools
pip install anthropic-cli  # Claude
pip install openai-codex   # Codex
pip install google-gemini  # Gemini
npm install -g cursor-cli   # Cursor

# Verify installations
claude --version
codex --version
gemini --version
cursor --version
```

### Step 2: Configuration Update
```bash
# Update .env file
echo "FORGE_USE_CLI_MODE=true" >> .env
echo "FORGE_CLI_CLAUDE_CMD=claude" >> .env
echo "FORGE_CLI_CODEX_CMD=codex" >> .env
echo "FORGE_CLI_GEMINI_CMD=gemini" >> .env
echo "FORGE_CLI_CURSOR_CMD=cursor" >> .env
```

### Step 3: Service Restart
```bash
# Restart services
docker-compose down
docker-compose up -d

# Verify CLI mode
curl http://localhost:8000/api/status | jq '.cli_mode'
```

## Monitoring and Observability

### Metrics to Track
- CLI execution times
- Success/failure rates by CLI tool
- Resource usage (CPU, memory)
- Artifact generation rates

### Logging Structure
```json
{
  "timestamp": "2024-01-15T10:30:00Z",
  "level": "INFO",
  "cli_tool": "claude",
  "task_id": "task-123",
  "execution_time_ms": 2500,
  "exit_code": 0,
  "artifacts_generated": 3,
  "resource_usage": {
    "cpu_percent": 45,
    "memory_mb": 512
  }
}
```

## Success Criteria

### Phase 1 Success
- [ ] CLI configuration schema implemented
- [ ] Bridge connectors created for all CLI tools
- [ ] Basic CLI execution working

### Phase 2 Success
- [ ] Sandbox security implemented
- [ ] Resource limits enforced
- [ ] Security audit passed

### Phase 3 Success
- [ ] Full integration with ConnectorService
- [ ] Health monitoring active
- [ ] Error handling robust

### Phase 4 Success
- [ ] Multi-agent workflows functional
- [ ] Performance benchmarks met
- [ ] Production deployment ready

## Next Steps

1. **For CODEX Agent**: Implement the MCPCLIBridgeConnector class following this architecture
2. **For GEMINI Agent**: Create security sandbox implementation
3. **For CURSOR Agent**: Build UI updates for CLI status monitoring
4. **For All Agents**: Collaborate on testing and validation

---

*This architecture document serves as the blueprint for Nova Forge's transition from simulation to real CLI execution. It will be updated as implementation progresses.*