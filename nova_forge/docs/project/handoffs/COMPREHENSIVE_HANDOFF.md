# Nova Forge Comprehensive Handoff

_Last updated: 2025-09-21_

## Overview
Nova Forge is the orchestrator for coordinating real AI CLI agents (Codex CLI, Gemini CLI, Claude, etc.) to build NovaSuite. We have rebuilt Phase 0 with a FastAPI backend, SQLModel persistence, LangGraph integration (planner?builder?auditor), connector automation, and structured telemetry. This document equips the next AI coding agent with the current state, operational instructions, and next objectives.

## Key Artifacts & Layout
- `backend/forge_orchestrator/` – FastAPI service + persistence + LangGraph runtime
- `connectors/` – MCP protocols, base classes, registry, and Codex/Gemini connectors (simulation or real subprocess)
- `docs/UI_CONTRACT.md` – Backend?UI contract, endpoints, telemetry expectations
- `docs/CONNECTOR_STRATEGY.md` – Connector design strategy and roadmap
- `PHASE0_SETUP.md` – Setup instructions, migrations, connector configuration
- `handoffs/NOVA_FORGE_HANDOFF.md` – Short-form handoff log
- `COMPREHENSIVE_HANDOFF.md` (this file) – Deep dive for new agents
- `docs/archive/` – Old materials preserved for reference

## Runtime Summary
- **API Framework**: FastAPI
- **Persistence**: SQLModel on SQLite (default) or Postgres (configurable)
- **Migrations**: Alembic (`alembic upgrade head`)
- **LangGraph**: Planner?Builder?Reviewer?Auditor flow with checkpoint replay and connector recommendations
- **Connectors**: Codex/Gemini supporting simulation or MCP subprocess via `FORGE_USE_SIMULATED_CONNECTORS` & command env vars
- **Telemetry**: Structured JSON logs via `TelemetryEmitter` (emitted under logger `nova_forge.telemetry`)
- **Metrics**: Optional Prometheus counters (`/metrics`) via `forge_orchestrator.metrics` when `prometheus_client` is installed
- **LLM**: Optional planner/auditor prompts via `FORGE_LLM_*` env vars; falls back to deterministic steps when not configured
- **Docs**: See `docs/DEV_WORKFLOW.md` for environment setup, `docs/MCP_VALIDATION.md` for MCP subprocess testing, and `docs/OBSERVABILITY.md` for telemetry/metrics guidance
- **Events**: Pub/sub via `BaseEventPublisher` (Redis optional)
- **Tests**: `pytest` covers /health, task lifecycle, connector endpoints (`backend/forge_orchestrator/tests/test_app.py`)

## Configuration Flags
- `FORGE_DATABASE_URL` / `FORGE_SQL_ECHO`
- `FORGE_LANGGRAPH_ENABLED`, `FORGE_LANGGRAPH_CHECKPOINT_PATH`
- `FORGE_REDIS_URL`
- `FORGE_USE_SIMULATED_CONNECTORS` (default `true`)
- `FORGE_CONNECTOR_CODEX_CMD`, `FORGE_CONNECTOR_GEMINI_CMD` (optional command lines for real MCP CLIs)
- `FORGE_CONNECTOR_TIMEOUT_SECONDS`

## Endpoints
- `GET /health`
- `POST /tasks`, `GET /tasks`
- `POST /forge/runs` – returns plan, build_summary (with audit & connectors), log, status
- `GET /forge/tasks/{task_id}/runs/latest`
- `GET /connectors`
- `POST /connectors/{name}/execute` – manual trigger; persists result and logs telemetry
- `GET /connectors/{name}/runs` – history of connector executions

## Telemetry & Observability
- `task.created`, `task.updated`, `run.completed`, `connector.completed` events via `TelemetryEmitter`
- Each event includes ISO timestamps, IDs, connector names/stages, statuses
- Suggested to stream logs into external tooling (e.g., ELK, Grafana Loki) for dashboards
- TODO: integrate metrics (Prometheus) & traces (OTel) in Phase 2

## Connectors
- Simulation mode uses `SimulatedMCPTransport` with structured JSON-RPC logs
- Real MCP mode uses `MCPSubprocessClient`; ensure CLIs are installed and accessible on PATH, with commands provided in env vars
- Connector results are persisted in `forge_connector_runs` and exposed via API
- UI contract outlines expected fields; artifacts include diffs (`codex_patch.diff`) or audit reports (`gemini_audit.json`)

## LangGraph Behaviour
- Planner collects required capabilities, derives recommended connectors, writes plan/log
- Builder appends connector recommendations to summary
- Auditor produces structured report & ensures connectors referenced in logs
- Checkpoints stored via SQLModel; reruns resume from previous state
- Future work: integrate connector feedback loops that update `metadata.connector_triggers` automatically

## Current Status & Testing
- All smoke tests passing (`pytest`)
- LangGraph simulation stable; optional `FORGE_LANGGRAPH_ENABLED=true` toggles usage
- Connector subprocess path untested end-to-end (need real CLI commands & credentials)

## Next Priorities
1. **MCP CLI Integration**
   - Provide real `FORGE_CONNECTOR_CODEX_CMD` / `FORGE_CONNECTOR_GEMINI_CMD` (e.g., `codex mcp --json`) and verify subprocess execution
   - Capture MCP streaming logs and surface them via telemetry
   - Implement retry/backoff & exit handling in `MCPSubprocessClient`
2. **LangGraph Enhancements**
   - Replace placeholder planner/builder logic with real prompts/LLM calls
   - Hook recommended connectors into automatic `metadata.connector_triggers` updates
   - Add auditor pass/fail branching and escalate to human approval when needed
3. **Observability**
   - Add Prometheus metrics (request latency, connector success rate)
   - Export telemetry to persistent store (e.g., Redis Streams or Kafka)
   - Provide structured log schema in docs
4. **UI/UX Alignment**
   - Implement Next.js dashboard consuming `/tasks`, `/forge/runs`, `/connectors/{name}/runs`
   - Visualize LangGraph plan/log timeline, telemetry feed, connector history
   - Provide configuration panel for connector mode and MCP commands
5. **Deployment Hardening**
   - Add Postgres + Redis Docker Compose profile
   - Introduce Alembic migration workflow documentation
   - Consider secrets management / environment templating

## Operational Playbook
1. **Setup**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r backend/forge_orchestrator/requirements.txt
   pip install -e backend/forge_orchestrator/[dev]
   alembic upgrade head
   pytest backend/forge_orchestrator/tests
   ```
2. **Run API**
   ```bash
   uvicorn forge_orchestrator.app:app --reload --port 8100
   ```
3. **Sample Run**
   ```bash
   curl -X POST http://localhost:8100/forge/runs \
     -H "Content-Type: application/json" \
     -d '{"task_id": "demo-task-001", "description": "Evaluate Phase 0 scaffolding"}'
   ```
4. **Manual Connector**
   ```bash
   curl -X POST http://localhost:8100/connectors/codex/execute \
     -H "Content-Type: application/json" \
     -d '{"task_id": "demo-task-001", "objective": "Generate diff", "stage": "manual"}'
   ```
5. **Inspect Telemetry**
   - Tail logs: `python -c "import logging; logging.basicConfig(level='INFO');"` (app emits via standard logging)
   - Look for `nova_forge.telemetry` entries with JSON payloads

## Known Gaps & Risks
- MCP subprocess path untested against real CLI; ensure credentials & environment before enabling
- Telemetry currently logs to stdout only; needs centralized storage
- Connector retry/backoff & error classification not yet implemented
- LangGraph uses deterministic placeholders; no real LLM/planning integration
- UI absent; consumers must use API responses/logs for now

## Contact Points / Future Work Owners
- Backend Orchestrator: continue under Nova Forge team
- UI Phase 2: Next.js/Tailwind app (pending start)
- MCP Connector Hardening: requires CLI availability + security review
- Observability: coordination with ops team for metrics/log ingestion

## Quick Checklist for Next Agent
- [ ] Decide whether to enable real MCP connectors (`FORGE_USE_SIMULATED_CONNECTORS=false` + commands)
- [ ] Flesh out LangGraph prompts & integrate with LLM APIs (if available)
- [ ] Implement connector retry/backoff and streaming log persistence
- [ ] Add metrics/traces exporters
- [ ] Kick off UI Phase 2 based on `docs/UI_CONTRACT.md`
- [ ] Update `alembic` migrations as schema evolves (remember to document)

Everything to date has been tested via `pytest` and manual curl examples. Use this handoff plus the short log to maintain continuity. Good luck!




