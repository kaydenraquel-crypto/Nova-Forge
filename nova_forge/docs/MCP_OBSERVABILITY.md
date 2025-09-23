# MCP Observability Checklist

1. Start the orchestrator with logging directed to a file, e.g.,
   ```bash
   uvicorn forge_orchestrator.app:app --reload --port 8100 | tee nova_forge_run.log
   ```

2. Tail telemetry and scrape metrics:
   ```bash
   scripts/collect_observability.sh
   ```
   or on Windows:
   ```powershell
   scripts\collect_observability.ps1 -LogFile nova_forge_run.log
   ```

3. Run sample jobs and connectors. Validate:
   - Telemetry events (`connector.completed`, `run.completed`, `connector.recommended`).
   - `forge_runs_total` and `forge_connector_runs_total` counters.
   - MCP CLI logs (if running real subprocess).

4. Use `scripts/validate_mcp.(bat|sh)` to fetch connector run history via the API.

5. Reset environment variables to return to simulation mode when finished.