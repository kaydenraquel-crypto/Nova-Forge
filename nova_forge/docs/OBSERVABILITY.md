# Observability Notes

## Telemetry
- Structured JSON logs emitted under the logger `nova_forge.telemetry`.
- Events include `task.created`, `task.updated`, `run.completed`, `connector.completed`, and `connector.recommended`.
- Suggested approach: ship logs to ELK/Loki or tail locally:
  ```bash
  uvicorn forge_orchestrator.app:app --reload | jq -r "."  # assuming telemetry logs are JSON
  ```

## Metrics
- If `prometheus_client` is installed, `/metrics` exposes:
  - `forge_runs_total{status="completed|failed"}`
  - `forge_connector_runs_total{connector="codex|gemini",status="success|failed"}`
- Scrape interval recommendation: 15-30 seconds.

## Health Endpoints
- `/health` – basic liveness check.
- `/metrics` – Prometheus counters (see above).

## Suggested Dashboards
1. Run throughput (`forge_runs_total`) and success ratio by status.
2. Connector execution counts grouped by connector/stage/status.
3. Telemetry feed showing latest events with timestamps, run IDs, connectors, and actions.
4. Alerting on `connector.completed` with status `failed`.