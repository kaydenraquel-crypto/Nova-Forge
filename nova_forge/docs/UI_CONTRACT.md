# Nova Forge UI Contract (Phase 0)

This document captures the data contracts and endpoints that the Phase 2 dashboard can rely on after the latest backend updates.

## Endpoints
- `GET /tasks` – returns the current task list. Each task includes `task_id`, `description`, `required_capabilities`, `status`, and `last_run_id`.
- `POST /forge/runs` – triggers a planner?builder?auditor execution. Response now includes:
  - `plan` – structured plan (newline separated)
  - `build_summary` – summary plus embedded audit details and recommended connectors
  - `log` – execution log with LangGraph replay notes
  - `status` – final outcome
- `GET /forge/tasks/{task_id}/runs/latest` – retrieves the latest run summary; same payload as `POST` response.
- `GET /connectors` – lists registered connectors: `name` and `capabilities`.
- `POST /connectors/{name}/execute` – manual invocation for Codex/Gemini. On success the backend persists the run and returns the connector result payload.
- `GET /connectors/{name}/runs` – returns stored connector executions (`ConnectorRunRecord`), including `stage`, `action`, `summary`, `status`, `objective`, `artifacts`, and `log`.

## Telemetry
`TaskService` now emits structured JSON logs with `event` (`task.created`, `task.updated`, `run.completed`, `connector.completed`) through `nova_forge.telemetry`. Each event includes timestamps, IDs, connector names, stages, and statuses. The UI or observability stack can stream these logs to render live activity feeds.

## Connector Metadata
- LangGraph exposes `recommended_connectors` in run summaries and audit reports.
- The backend stores connector executions in `forge_connector_runs` with `stage` and `action` fields; UI can display run history filtered by connector or task.
- Configuration flags (`FORGE_USE_SIMULATED_CONNECTORS`, `FORGE_CONNECTOR_CODEX_CMD`, `FORGE_CONNECTOR_GEMINI_CMD`) determine whether connectors run in simulation or via real MCP subprocesses.

## Suggested UI Features
1. **Run Timeline** – combine `/forge/tasks/{task_id}/runs/latest` with telemetry events to show dynamic execution timelines and connector actions.
2. **Connector Control Panel** – use `/connectors` and `/connectors/{name}/runs` to surface available connectors, manual trigger buttons, and historical artifacts.
3. **Configuration Panel** – reflect current connector mode (simulated vs MCP) by reading backend settings and provide guidance on environment variables.
4. **Telemetry Stream** – stream `nova_forge.telemetry` logs to power live dashboards and audit trails.

\n## Implementation Notes\n- Phase 2 UI should provide toggles for connector mode, surfacing the values of FORGE_USE_SIMULATED_CONNECTORS and command strings.\n- For telemetry, consider a websocket/log tail service that streams 
ova_forge.telemetry JSON lines to the client.\n- Metrics endpoint can be polled every 15-30 seconds and rendered using charts (e.g., Tremor or Recharts).\n- Manual connector execution should display artifacts (diffs/audit JSON) inline with download options.\n
