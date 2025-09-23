# Nova Forge Connectors

Connector adapters translate Nova Forge task assignments into concrete invocations of external AI CLIs (Codex CLI, Claude CLI, Gemini CLI, Cursor, etc.). The package currently includes:
- `protocols.py` - shared request/response contracts
- `base.py` - abstract connector interface
- `registry.py` - helper for indexing connectors by capability
- `mcp/` - Codex and Gemini MCP adapters (simulation or real MCP subprocess via configuration)

The orchestrator bootstraps these adapters via `ConnectorService`, automatically invoking them when tasks set `metadata.connector_triggers` (e.g., `{ "review": ["codex"], "audit": ["gemini"] }`).

Future additions:
- Real MCP adapters with JSON-RPC framing, streaming telemetry, and retry logic
- `wrappers/` for direct CLI subprocess helpers when MCP is unavailable
- Shared protocol models and contract tests in `connectors/tests/`
