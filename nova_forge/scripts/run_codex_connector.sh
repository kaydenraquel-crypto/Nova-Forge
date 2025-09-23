#!/usr/bin/env bash
set -euo pipefail

if [[ -z "" ]]; then
  echo "FORGE_CONNECTOR_CODEX_CMD is not set" >&2
  exit 1
fi

exec 