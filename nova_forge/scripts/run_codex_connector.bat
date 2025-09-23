@echo off
REM Launch Codex MCP connector command if provided
IF "%FORGE_CONNECTOR_CODEX_CMD%"=="" (
  echo FORGE_CONNECTOR_CODEX_CMD is not set.
  exit /b 1
)
%FORGE_CONNECTOR_CODEX_CMD%