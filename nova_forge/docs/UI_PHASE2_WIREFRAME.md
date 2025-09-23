# Nova Forge UI Phase 2 Wireframe Outline

## Overview
The Phase 2 web dashboard should expose the orchestration signals surfaced by the FastAPI backend. The layout below groups the existing endpoints into operator workflows so design and implementation can proceed without additional backend work.

## Global Concepts
- **Source of Truth** - All reads use the public API (`/tasks`, `/forge/runs`, `/connectors`, `/connectors/{name}/runs`).
- **Live State** - Telemetry messages emitted on the `nova_forge.telemetry` logger provide live updates. A websocket/log tail service can stream these JSON payloads to the UI.
- **Connector Mode Awareness** - Surface `FORGE_USE_SIMULATED_CONNECTORS`, `FORGE_CONNECTOR_CODEX_CMD`, and `FORGE_CONNECTOR_GEMINI_CMD` so operators know whether MCP subprocesses are active.

## Primary Views
1. **Task Board**
   - Endpoint dependencies: `GET /tasks`, `GET /forge/tasks/{task_id}/runs/latest`.
   - Cards show `task_id`, `description`, `status`, `last_run_id`, and badges for `required_capabilities`.
   - Clicking a card opens the Task Detail view.
2. **Task Detail / Run Timeline**
   - Load latest run via `GET /forge/tasks/{task_id}/runs/latest` and historical runs via `GET /forge/runs?task_id=` (future enhancement).
   - Show plan (newline separated list), build summary, audit report snippet, and recommended connectors.
   - Timeline sidebar streams telemetry events filtered by `task_id`.
3. **Connector Console**
   - Overview panel uses `GET /connectors` to list all registered connectors with capabilities and health status (if available).
   - History table uses `GET /connectors/{name}/runs` to display prior executions with links to artifacts (diffs/audit reports).
   - Manual trigger form POSTs to `/connectors/{name}/execute` with fields for `task_id`, `objective`, and optional metadata.
4. **Operations Dashboard**
   - Real-time telemetry feed (websocket/log tail) highlighting `task.created`, `run.completed`, and `connector.completed` events.
   - Metric cards sourced from `/metrics` (when Prometheus exposed) for run throughput, connector success %, etc.
   - Configuration widgets mirroring current environment flags (read via `/health` extension or separate config endpoint).

## Wireframe Notes
- Use a persistent header with environment indicator (local/test/prod) and connector mode toggle (read-only unless operator has permission).
- Detail panes should reserve space for artifact previews: diff viewer for Codex (`codex_patch.diff`) and JSON viewer for Gemini (`gemini_audit.json`).
- Provide action buttons for "Trigger LangGraph Run" (POST `/forge/runs`) and manual connector execution with optimistic UI updates using telemetry events.

## Implementation Checklist
- [ ] Define component data contracts in the Next.js app mirroring backend schemas (`Task`, `ForgeRun`, `ConnectorRunRecord`).
- [ ] Implement log streaming client that filters telemetry messages by `task_id` and `connector`.
- [ ] Create shared status badges for `TaskStatus` and `ConnectorStatus` enums to keep visuals consistent.
- [ ] Add error toasts for MCP failures (payloads include `ConnectorError.code` and `message`).
- [ ] Ensure all forms validate required fields before sending requests to the backend (task IDs, objectives, connector stage).
