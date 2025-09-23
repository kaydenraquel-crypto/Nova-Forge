#!/usr/bin/env bash
set -euo pipefail
API_BASE=${API_BASE:-http://localhost:8100}
LOG_FILE=${LOG_FILE:-nova_forge_run.log}

echo "Tailing telemetry log: $LOG_FILE" >&2
if [[ ! -f $LOG_FILE ]]; then
  touch "$LOG_FILE"
fi

tail -f "$LOG_FILE" &
TAIL_PID=$!

echo "Scraping metrics from $API_BASE/metrics" >&2
curl -fsSL "$API_BASE/metrics"

echo "Press Ctrl+C to stop tail" >&2
wait $TAIL_PID
