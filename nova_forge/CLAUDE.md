# Nova Forge AI Orchestration Platform

## Project Overview
Nova Forge is a production-grade AI orchestration platform that coordinates multiple AI CLI tools (Claude CLI, Codex CLI, Gemini CLI, Cursor CLI) to build real applications. This is NOT a demo or simulation - it's an enterprise system deployed in production environments.

## CRITICAL DEVELOPMENT RULES

### NO SIMULATION CODE EVER
- Write only real, deployable, production-ready code
- No mocks, no placeholders, no "// TODO" comments
- No console.log - use proper logging systems
- No hardcoded sample data - use real data sources
- All integrations must be functional (database, CLI tools, authentication)

### Architecture Stack
- **Backend**: FastAPI with Python 3.13
- **Database**: PostgreSQL + Redis
- **Authentication**: JWT with refresh tokens, session management
- **CLI Integration**: Real subprocess execution of AI CLI tools
- **Monitoring**: Real-time WebSocket events, telemetry
- **Security**: SOC2-aligned, proper sandboxing, rate limiting

## Current System State

### Working Components
- FastAPI backend with JWT authentication (admin/admin123)
- Next.js operator dashboard
- ConnectorService for AI agent management
- Redis event streaming, SQLModel persistence
- LangGraph execution engine
- CI/CD pipeline with testing

### Current Challenge
- Authentication middleware issue preventing connector testing
- Need to complete real CLI integration (simulation mode disabled)
- Multi-agent coordination system needs completion

## Code Standards

### Required Patterns
- Complete error handling with proper exception types
- Structured logging with correlation IDs
- Input validation and sanitization
- Resource cleanup (connections, processes, files)
- Security-first approach (never trust input)
- Performance considerations (connection pooling, caching)

### File Organization
```
backend/forge_orchestrator/
+-- forge_orchestrator/
¦   +-- app.py                 # FastAPI application
¦   +-- config.py              # Environment configuration
¦   +-- connector_service.py   # AI CLI management
¦   +-- auth/                  # Authentication system
¦   +-- api/                   # Route handlers
¦   +-- security/              # Sandboxing, rate limiting
connectors/mcp/                # AI CLI integration
+-- base.py                    # Core connector logic
+-- claude.py                  # Claude CLI integration
+-- secure_client.py           # Sandboxed execution
```

### Environment Variables (Real Implementation)
```bash
# JWT Configuration
JWT_SECRET_KEY=<32+ char secret>
JWT_REFRESH_SECRET_KEY=<32+ char secret>

# AI CLI Integration
FORGE_CONNECTOR_CLAUDE_CMD=claude --dangerously-skip-permissions
FORGE_CONNECTOR_WORKDIR=.

# Database (Real connections)
DATABASE_URL=postgresql://user:pass@localhost/nova_forge
REDIS_URL=redis://localhost:6379
```

## AI CLI Integration Details

### Current Implementation Status
- Claude CLI: In progress (authentication issues blocking testing)
- Codex CLI: Planned (follows Claude CLI pattern)
- Gemini CLI: Planned
- Cursor CLI: Planned

### CLI Execution Pattern
Real subprocess execution in secure sandbox:
```python
async def execute_cli_command(self, command: str, args: List[str]) -> str:
    # Real implementation - no simulation
    process = await asyncio.create_subprocess_exec(
        command, *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=self.working_dir
    )
    stdout, stderr = await process.communicate()
    return stdout.decode()
```

## Testing Requirements
s- All code must have unit tests
- Integration tests for CLI execution
- End-to-end workflow testing
- No mocked external dependencies in integration tests

## Security Requirements
- All CLI execution in sandboxed environment
- JWT token validation with session backing
- Rate limiting on all endpoints
- Input sanitization before CLI execution
- Resource limits (memory, CPU, execution time)

## Current Priorities
1. Fix authentication middleware logging/validation
2. Complete Claude CLI integration testing
3. Implement remaining CLI integrations (Codex, Gemini, Cursor)
4. Multi-agent workflow coordination
5. Production deployment preparation

## Common Commands
```bash
# Start backend with debug logging
cd backend/forge_orchestrator
python -m uvicorn forge_orchestrator.app:app --reload --log-level debug

# Test authentication
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123"}'

# Test connector (replace TOKEN)
curl http://localhost:8000/connectors/status \
  -H "Authorization: Bearer TOKEN"
```

## Development Warnings
- Never commit API keys or secrets
- Always restart backend after configuration changes
- Check backend logs for authentication issues
- Ensure Claude CLI is installed and accessible
- Working directory must be project root for CLI execution