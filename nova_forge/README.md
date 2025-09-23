# Nova Forge

Nova Forge is the multi-agent orchestrator that coordinates real AI CLI developers (Codex, Claude, Gemini, Cursor, etc.) to build NovaSuite and future Nova projects. Phase 0 now includes a FastAPI control plane backed by SQLModel persistence, Alembic migrations, optional LangGraph execution with checkpoint replay, Redis event hooks, and simulated connector automation.

## Repository Layout
- `backend/forge_orchestrator` - FastAPI + SQLModel + LangGraph-ready control plane.
- `connectors/` - Connector protocols, registry, and MCP adapter simulations.
- `ui/` - Nova Forge operator dashboard (Phase 2).
- `docs/` - Project documentation and archives.

## Getting Started
```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Install backend dependencies and dev tooling
pip install -r backend/forge_orchestrator/requirements.txt
pip install -e backend/forge_orchestrator/[dev]
# Apply database migrations
cd backend/forge_orchestrator
alembic upgrade head
# Run smoke tests
pytest tests
```

## Running the API
```bash
uvicorn forge_orchestrator.app:app --reload --port 8100
```

Environment flags:
- `FORGE_DATABASE_URL` - SQLModel connection string (default `sqlite:///./nova_forge.db`).
- `FORGE_REDIS_URL` - Optional Redis connection for event streaming (`forge:*` channels).
- `FORGE_LANGGRAPH_ENABLED` - Toggle LangGraph execution (`false` by default).
- `FORGE_LANGGRAPH_CHECKPOINT_PATH` - File used to persist checkpoint snapshots.

The service exposes:
- `POST /tasks` - register or update tasks
- `GET /tasks` - list tasks
- `POST /forge/runs` - trigger planner->builder loops
- `GET /forge/tasks/{task_id}/runs/latest` - inspect the latest run
- `GET /connectors` - inspect available connector adapters
- `POST /connectors/{name}/execute` - manually invoke a connector (Codex, Gemini simulations)

Tasks can include connector automation by setting `metadata.connector_triggers`:
```json
{
  "task_id": "demo",
  "description": "Simulate audit",
  "metadata": {
    "connector_triggers": {
      "review": ["codex"],
      "audit": ["gemini"]
    }
  }
}
```
After `POST /forge/runs`, the orchestrator routes to the configured connectors and emits `connector.completed` events.

## Optional LangGraph Support
```bash
pip install -e backend/forge_orchestrator/[langgraph]
FORGE_LANGGRAPH_ENABLED=true uvicorn forge_orchestrator.app:app --port 8100
```
LangGraph runs now support checkpoint replay via the SQLModel-backed repository; rerunning the same `task_id` rehydrates prior state before executing planner, builder, reviewer, and auditor nodes.

## Connector Protocols
The `connectors/` package defines the shared contract (`protocols.py`), an abstract `BaseConnector`, a registry helper, and Codex/Gemini MCP simulations used by the orchestrator. These stubs will be replaced with real MCP bridges in Phase 1.

## 📚 Documentation

### Quick Start
- **[Quick Start Guide](docs/QUICK_START.md)** - Get up and running in 10 minutes
- **[User Guide](docs/NOVA_FORGE_USER_GUIDE.md)** - Comprehensive platform documentation
- **[Tutorial](docs/NOVA_FORGE_TUTORIAL.md)** - Step-by-step hands-on exercises
- **[API Reference](docs/API_REFERENCE.md)** - Complete API documentation

### Architecture & Setup
- **[Foundation Blueprint](docs/architecture/NOVA_FORGE_FOUNDATION.md)** - Core architecture and principles
- **[MCP Setup](docs/MCP_SETUP.md)** - Configure real MCP connectors
- **[Development Setup](docs/development/setup.md)** - Development environment setup

### Access Points
- **Frontend Dashboard**: http://localhost:3001
- **API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/api/health

## 🚀 Quick Start

1. **Install Dependencies**
   ```bash
   python -m venv .venv && .venv\Scripts\activate
   pip install -r backend/forge_orchestrator/requirements.txt
   pip install passlib[bcrypt] pydantic[email] PyJWT
   ```

2. **Start Services**
   ```bash
   # Terminal 1: Backend API
   cd backend/forge_orchestrator && uvicorn forge_orchestrator.app:app --host 0.0.0.0 --port 8000 --reload

   # Terminal 2: Frontend UI
   cd ui && npm install && npm run dev
   ```

3. **Create Your First Task**
   ```bash
   curl -X POST "http://localhost:8000/tasks" \
     -H "Content-Type: application/json" \
     -d '{"task_id": "hello-world", "description": "Create a Hello World script", "priority": 5}'
   ```

## ✨ Key Features

- 🤖 **Multi-Agent Orchestration** - Coordinate Codex, Claude, Gemini, and Cursor
- 🔄 **Visual Workflows** - LangGraph-powered workflow designer with checkpoints
- 🛡️ **Quality Gates** - Automated testing, security, and compliance enforcement
- 📊 **Real-time Monitoring** - Live dashboards and performance analytics
- 🔐 **Enterprise Security** - JWT auth, RBAC, audit trails, and policy engine
- 🌐 **Modern UI** - Next.js dashboard with real-time updates
- 🔗 **Integrations** - GitHub, Slack, CI/CD webhooks and APIs

