#!/usr/bin/env bash
set -euo pipefail
node ./src/scripts/validate_mcp.mjs codex
node ./src/scripts/validate_mcp.mjs gemini