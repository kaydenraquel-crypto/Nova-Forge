# Connector Strategy (Phase 1 Overview)

Nova Forge integrates external AI CLIs through standardized adapters. The `connectors/` package now provides:
- `protocols.py` - request/response contracts and error schema
- `base.py` - abstract connector interface
- `registry.py` - runtime registry indexed by capability
- `mcp/` - Codex and Gemini MCP simulations used by Phase 0 automation

The orchestrator bootstraps these adapters via `ConnectorService`, automatically invoking them when tasks include `metadata.connector_triggers` entries (`review`, `audit`, `build`, `document`). Connector executions persist to `forge_connector_runs` and are viewable via `/connectors/{name}/runs`. See `docs/MCP_SETUP.md` for configuring real MCP commands; Phase 1 will extend transports with full streaming telemetry and retries.

## Goals
- Present a consistent request/response contract aligned with the Model Context Protocol (MCP)
- Stream stdout/stderr telemetry back to the orchestrator for observability
- Support checkpointing so runs can resume or be replayed during audits

## Directory Layout
- `connectors/mcp/` - MCP-compliant adapters (Codex/Gemini simulations today)
- `connectors/wrappers/` - Lightweight subprocess wrappers for CLIs that do not yet support MCP (planned)
- `connectors/tests/` - Contract tests and simulators (planned)

## Next Steps
1. Replace the simulated Codex/Gemini connectors with real MCP JSON-RPC transport, including streaming events
2. Add connector contract tests and a loopback harness for deterministic CI runs
3. Extend the scheduler to match tasks to connectors based on capability tags and policy rules
4. Introduce persistence for connector run results and surface them in the operator UI

