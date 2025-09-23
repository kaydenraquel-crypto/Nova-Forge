# MCP Connector Setup

Nova Forge can delegate implementation and audit work to external AI CLIs over the Model Context Protocol (MCP). By default the backend expects **real subprocess connectors** unless you explicitly opt into simulation.

## Prerequisites
- Install the Codex CLI and Gemini CLI (or any MCP-compatible binaries) on the orchestrator host.
- Ensure the commands run successfully from the shell account used by the FastAPI service.

## Configuration Flags
Set the following environment variables before launching `forge_orchestrator.app`:

```
FORGE_USE_SIMULATED_CONNECTORS=false
FORGE_CONNECTOR_CODEX_CMD="codex mcp --stdio"
FORGE_CONNECTOR_GEMINI_CMD="gemini mcp --stdio"
FORGE_CONNECTOR_TIMEOUT_SECONDS=600  # optional override
```

- `FORGE_USE_SIMULATED_CONNECTORS=false` signals Nova Forge to require real subprocess commands.
- `FORGE_CONNECTOR_CODEX_CMD` / `FORGE_CONNECTOR_GEMINI_CMD` should be the full command line (string) or array passed through the environment. Quotes are only needed when exporting as a single string.
- Increase `FORGE_CONNECTOR_TIMEOUT_SECONDS` if your CLI routinely runs longer than five minutes.

If either command is missing while simulation is disabled, the application will fail fast with a configuration error so the operator can correct the environment.

## Development Mode (Simulation)
During local development you can fall back to the built-in simulators:

```
FORGE_USE_SIMULATED_CONNECTORS=true
```

When simulation is enabled the Codex and Gemini adapters will emit deterministic artifacts (`codex_patch.diff`, `gemini_audit.json`) without launching external processes.

## Runtime Verification Checklist
1. Export the environment variables above or add them to `.env`.
2. Run the backend (e.g., `uvicorn forge_orchestrator.app:app --reload`).
3. Trigger a task via `POST /forge/runs`.
4. Inspect `/connectors/{name}/runs` to confirm the subprocess output is persisted and review the log field for streamed MCP messages.
5. Monitor the service logs for `nova_forge.telemetry` events (`connector.completed`) to ensure success statuses are reported.

## Troubleshooting
- **Command not found**: Verify the CLI is installed and on the `PATH`, or supply an absolute path in the `FORGE_CONNECTOR_*_CMD` variable.
- **Timeouts**: Increase `FORGE_CONNECTOR_TIMEOUT_SECONDS` or investigate the CLI logs to ensure it streams progress.
- **Non-zero exit**: The MCP adapter surfaces stderr output and wraps the failure as `ConnectorStatus.FAILED`; review the `log` array for details.

