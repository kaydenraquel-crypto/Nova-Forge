# Nova Forge Phase 0 Setup Guide

Phase 0 delivers a FastAPI control plane with SQLModel persistence, Alembic migrations, an optional LangGraph runtime, and connector scaffolding. These steps exercise the bootstrap loop locally.

## 1. Create a Python Environment
Use Python 3.11 or newer.

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
```

## 2. Install Backend Dependencies
Install the orchestrator package requirements and editable tooling.

```bash
cd backend/forge_orchestrator
pip install -r requirements.txt
pip install -e .[dev]
```

### Optional: Enable LangGraph

```bash
pip install -e .[langgraph]
FORGE_LANGGRAPH_ENABLED=true
```

## 3. Apply Database Migrations

```bash
alembic upgrade head
```

By default Nova Forge uses `sqlite:///./nova_forge.db`. Override with environment variables as needed:

- `FORGE_DATABASE_URL` - SQLModel connection string (e.g., `postgresql+psycopg://user:pass@localhost:5432/nova_forge`)
- `FORGE_SQL_ECHO` - Set to `true` to enable SQL logging
- `FORGE_REDIS_URL` - Redis endpoint for event streaming (optional)
- `FORGE_LANGGRAPH_CHECKPOINT_PATH` - File path for storing checkpoint snapshots
- `FORGE_USE_SIMULATED_CONNECTORS` - Default `true`; disable to run real MCP subprocess connectors
- `FORGE_CONNECTOR_CODEX_CMD` / `FORGE_CONNECTOR_GEMINI_CMD` - Optional command strings for Codex/Gemini CLIs when simulations are disabled
- `FORGE_CONNECTOR_TIMEOUT_SECONDS` - Timeout for MCP subprocess interactions (seconds)

## 4. Run the Smoke Tests

```bash
pytest tests
```

The tests cover the `/health`, `/tasks`, and `/forge/runs` endpoints using the SQLModel-backed runtime.

## 5. Launch the Orchestrator API

```bash
uvicorn forge_orchestrator.app:app --reload --port 8100
```

The service boots with the Forge runtime and persistence layer. The app exposes:
- `POST /tasks` to register tasks
- `GET /tasks` to list tasks
- `POST /forge/runs` to trigger planner->builder loops
- `GET /forge/tasks/{task_id}/runs/latest` to inspect the newest run
- `GET /connectors` to review available connector adapters
- `POST /connectors/{name}/execute` to manually invoke Codex/Gemini connectors (simulated or MCP subprocess)
- `GET /connectors/{name}/runs` to inspect stored connector executions

### Connector Automation & MCP Setup
- LangGraph now recommends connectors automatically; connector triggers are persisted in the task metadata.
- Include `connector_triggers` when creating tasks (or rely on LangGraph overrides after the first run).
- To enable real MCP commands, follow `docs/MCP_SETUP.md`.

Example payload:
```json
{
  "task_id": "demo-task-connector",
  "description": "Simulate audit",
  "metadata": {
    "connector_triggers": {
      "review": ["codex"],
      "audit": ["gemini"]
    }
  }
}
```

## 6. Trigger a Demo Run

```bash
curl -X POST http://localhost:8100/forge/runs \
  -H "Content-Type: application/json" \
  -d '{
        "task_id": "demo-task-001",
        "description": "Evaluate Phase 0 scaffolding for Nova Forge."
      }'
```

Example response:

```json
{
  "run_id": "run-<uuid>",
  "task_id": "demo-task-001",
  "plan": "- Review existing workspace context...",
  "build_summary": "Generated scaffold code and documentation...\nAudit Summary: Audit pass for task demo-task-001; no blocking issues detected.",
  "log": ["Planner received task demo-task-001 with description 'Evaluate Phase 0 scaffolding for Nova Forge.'", "Planner produced execution plan.", "Builder consuming plan steps.", "Auditor evaluating builder output.", "Auditor approved builder output.", "Final status recorded as completed."],
  "status": "completed"
}
```

## 7. Next Steps
- Flesh out LangGraph graph definitions with real planner/builder/auditor logic and integrate checkpoint replay
- Introduce PostgreSQL + Redis deployments, connection pooling, and migrations per environment
- Implement connector adapters in `connectors/` (Codex, Gemini) using the shared protocol
- Begin wiring the UI dashboard under `ui/`

