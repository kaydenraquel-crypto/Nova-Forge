# Nova Forge UI

The Nova Forge dashboard will surface real-time status for tasks, runs, connector history, telemetry streams, and metrics.

## Quickstart
```bash
cd ui
npm install
npm run dev
```
Set `NEXT_PUBLIC_FORGE_API_URL` (see `.env.local.example`) to point at the backend (default `http://localhost:8100`).

Phase 0 priorities:
1. Scaffolded Next.js + Tailwind app (this directory) that consumes the API contract in `docs/UI_CONTRACT.md`.
2. Implement views for:
   - Task list and latest run summaries (`GET /tasks`, `GET /forge/tasks/{id}/runs/latest`).
   - Connector catalog and history (`GET /connectors`, `GET /connectors/{name}/runs`).
   - Live telemetry feed powered by `nova_forge.telemetry` logs (stream via websocket/log tail or polling).
   - Metrics dashboard backed by `/metrics` (Prometheus format).
3. Provide controls for manual connector execution (`POST /connectors/{name}/execute`) and display results/artifacts (implemented on the dashboard).

Future phases will integrate authentication, approval workflows, and multi-project views.
