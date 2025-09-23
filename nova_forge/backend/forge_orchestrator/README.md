# Nova Forge Backend

This package hosts the Nova Forge orchestration control plane. Phase 0 delivers a FastAPI service with:
- SQLModel persistence for tasks, runs, and LangGraph checkpoints
- Optional LangGraph execution lattice with database-backed checkpoint storage
- Redis scaffold for future event streaming
- ConnectorService bootstrap that wires Codex/Gemini adapters into task workflows (see docs/MCP_SETUP.md for configuring real MCP subprocesses)

Later phases will extend the scheduler, policy engine, and connector integrations.
