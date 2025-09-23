# MCP Validation Playbook

Use this playbook to validate Codex and Gemini connectors in MCP subprocess mode.

## 1. Environment Setup
- Copy `.env.example` to `.env` and set:
  ```
  FORGE_USE_SIMULATED_CONNECTORS=false
  FORGE_CONNECTOR_CODEX_CMD="codex mcp --output json"
  FORGE_CONNECTOR_GEMINI_CMD="gemini mcp --output json"
  FORGE_CONNECTOR_TIMEOUT_SECONDS=300
  ```
- Ensure the CLIs (`codex`, `gemini`) are installed and authenticated.

## 2. Run the backend
```bash
uvicorn forge_orchestrator.app:app --reload --port 8100
```
Monitor logs (`nova_forge.connectors.*`) for subprocess output.

## 3. Trigger Sample Runs
```bash
curl -X POST http://localhost:8100/forge/runs \
  -H "Content-Type: application/json" \
  -d '{"task_id":"mcp-demo","description":"Test MCP execution"}'
```

## 4. Verify Results
- Connector history: `curl http://localhost:8100/connectors/codex/runs`
- Metrics: `curl http://localhost:8100/metrics`
- Telemetry logs: tail the server output (look for `connector.completed` events).

## 5. Validation Scripts
- Windows: `scripts\validate_mcp.bat`
- Unix: `scripts/validate_mcp.sh`
- These call `ui/src/scripts/validate_mcp.mjs` for quick API checks.

## 6. Rollback to Simulation
When the CLI is unavailable, set `FORGE_USE_SIMULATED_CONNECTORS=true` to return to the default behaviour.\n## Simulation Helper\nWhen actual CLIs are unavailable, use the scripts to simulate JSON-RPC output:\n`ash\n# Unix\nscripts/simulate_mcp_output.sh codex\n# Windows\nscripts\\simulate_mcp_output.ps1 -Connector codex\n`\nFeed the output into tooling/tests to mimic MCP responses.\n
