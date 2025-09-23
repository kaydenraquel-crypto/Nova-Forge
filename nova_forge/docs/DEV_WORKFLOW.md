# Developer Workflow Guide

This guide helps engineers validate real MCP connectors and optional LLM support while working on Nova Forge.

## 1. Base Setup
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r backend/forge_orchestrator/requirements.txt
pip install -e backend/forge_orchestrator/[dev]
alembic upgrade head
pytest backend/forge_orchestrator/tests
```

## 2. Configure Environment
Copy `.env.example` to `.env` (or export variables) and adjust as needed.

### Connector Flags
- `FORGE_USE_SIMULATED_CONNECTORS=true` (default) keeps connectors in simulation mode.
- Set `FORGE_USE_SIMULATED_CONNECTORS=false` and provide CLI commands to enable real MCP execution:
  ```bash
  set FORGE_USE_SIMULATED_CONNECTORS=false
  set FORGE_CONNECTOR_CODEX_CMD="codex mcp --json"
  set FORGE_CONNECTOR_GEMINI_CMD="gemini mcp --json"
  set FORGE_CONNECTOR_TIMEOUT_SECONDS=300
  ```
- Run `uvicorn forge_orchestrator.app:app --reload --port 8100` and trigger a run. Watch logs (`nova_forge.connectors.*`) and `/connectors/{name}/runs` for results.

### LLM Flags
- Optional: configure `FORGE_LLM_PROVIDER`, `FORGE_LLM_MODEL`, and `FORGE_LLM_API_KEY` to let LangGraph requests external prompts for planning/auditing.
- Without these variables, the runtime falls back to deterministic steps.

## 3. Telemetry & Metrics
- Telemetry logs appear under `nova_forge.telemetry` (JSON events). Tail logs or stream into a collector for real-time dashboards.
- If `prometheus_client` is installed, `/metrics` exposes `forge_runs_total` and `forge_connector_runs_total` counters.

## 4. Suggested Validation Checklist
1. Start with simulation mode and confirm `/forge/runs` / `/connectors` flows.
2. Enable real MCP commands and verify subprocess execution, telemetry, and metrics.
3. Enable LLM flags and inspect planner/auditor output for LLM-driven text.
4. Reset to simulation if CLI or API credentials are unavailable.

## 5. Helpful Commands
```bash
# Trigger a sample run
echo {"task_id":"demo","description":"Evaluate workflow"} | \
  curl -X POST http://localhost:8100/forge/runs -H "Content-Type: application/json" -d @-

# Execute Codex connector manually
echo {"task_id":"demo","objective":"Generate diff","stage":"manual"} | \
  curl -X POST http://localhost:8100/connectors/codex/execute -H "Content-Type: application/json" -d @-

# Inspect connector history
curl http://localhost:8100/connectors/codex/runs

# View metrics (Prometheus format)
curl http://localhost:8100/metrics
```\n## 6. UI Quickstart\n`ash\ncd ui\nnpm install\nnpm run dev -- --port 3000\n`\nSet NEXT_PUBLIC_FORGE_API_URL (see .env.local.example) to point at the orchestrator.\n\n## 7. MCP Validation Scripts\n- Windows: scripts\\validate_mcp.bat\n- Unix: scripts/validate_mcp.sh\n- Config example: FORGE_USE_SIMULATED_CONNECTORS=false, FORGE_CONNECTOR_CODEX_CMD=codex mcp --json\n

