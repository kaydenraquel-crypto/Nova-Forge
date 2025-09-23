# WARP.md

This file provides guidance to WARP (warp.dev) when working with code in this repository.

## Project Overview

Nova Forge is a production-grade orchestration platform that coordinates real AI CLI developers (Codex CLI, Claude CLI, Gemini CLI, Cursor, etc.) to build and maintain NovaSuite and future Nova projects. It's designed as a multi-agent workflow system with a check-in/check-out token mechanism to coordinate access and edits to files, preventing simultaneous conflicting changes.

**Key Context**: This is NOT primarily a trading app. While the Supernova app (built by Nova Forge) is designed as a trading assistant with technical indicators and charting (preferably using OxyPlot), the multi-agent orchestration system is the core focus of this repository.

## Architecture

Nova Forge follows a **Human-on-the-loop** approach with these key components:

- **Backend**: FastAPI + SQLModel + LangGraph execution lattice (`backend/forge_orchestrator/`)
- **Frontend**: Next.js + Tailwind dashboard (`ui/`)
- **Connectors**: MCP-compatible connectors for various AI CLIs (`connectors/`)
- **Runtime**: Planner → Builder → Reviewer → Auditor workflows with checkpoint persistence

## Development Commands

### Backend Development

```powershell
# Setup virtual environment (Windows PowerShell)
python -m venv .venv
.venv\Scripts\activate

# Install dependencies
cd backend/forge_orchestrator
pip install -r requirements.txt
pip install -e .[dev]

# Database setup
alembic upgrade head

# Run API server
uvicorn forge_orchestrator.app:app --reload --port 8100

# Run tests
pytest tests/

# With LangGraph support
pip install -e .[langgraph]
$env:FORGE_LANGGRAPH_ENABLED="true"; uvicorn forge_orchestrator.app:app --port 8100
```

### Frontend Development

```powershell
cd ui
npm install
npm run dev      # Development server
npm run build    # Production build
npm run lint     # Linting
```

### Code Quality

```powershell
# Python linting and type checking
cd backend/forge_orchestrator
ruff check .
mypy .

# Frontend linting
cd ui
npm run lint
```

## Key API Endpoints

- `POST /tasks` - Register or update tasks
- `GET /tasks` - List tasks  
- `POST /forge/runs` - Trigger planner→builder loops
- `GET /forge/tasks/{task_id}/runs/latest` - Inspect latest run
- `GET /connectors` - Inspect available connector adapters
- `POST /connectors/{name}/execute` - Manually invoke connectors

## Environment Configuration

Key environment variables:
- `FORGE_DATABASE_URL` - SQLModel connection (default: `sqlite:///./nova_forge.db`)
- `FORGE_REDIS_URL` - Optional Redis for event streaming
- `FORGE_LANGGRAPH_ENABLED` - Toggle LangGraph execution (default: false)
- `FORGE_LANGGRAPH_CHECKPOINT_PATH` - Checkpoint persistence file

## Multi-Agent Connector System

Tasks can trigger connector automation via `metadata.connector_triggers`:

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

## Code Standards

- **Python**: Follow PEP 8, use `ruff` for linting, include type hints checked with `mypy`
- **TypeScript**: Follow Airbnb JavaScript Style Guide, use ESLint + Prettier
- **Commits**: Follow Conventional Commits specification
- **Branches**: Format as `feature/[AGENT]-[TASK_ID]-brief-description`
- **PRs**: Title format `[AGENT]-[TASK_ID]: Description`

## Important Files & Directories

- `docs/architecture/NOVA_FORGE_FOUNDATION.md` - Definitive project blueprint
- `backend/forge_orchestrator/forge_orchestrator/app.py` - Main FastAPI application
- `backend/forge_orchestrator/alembic/` - Database migrations
- `connectors/` - MCP connector protocols and registry
- `docs/development/` - Development guides and architecture docs
- `docs/MCP_SETUP.md` - MCP connector configuration
- `ui/src/` - Next.js frontend source
- `infrastructure/k8s/` - Kubernetes manifests
- `infrastructure/helm/` - Helm charts
- `docs/project/tracking/` - Project tracking and work journals

## Database & Persistence

- **Primary DB**: SQLModel (SQLite by default, PostgreSQL for production)
- **Migrations**: Alembic-managed in `backend/forge_orchestrator/alembic/`
- **Optional**: Redis for event streaming and caching
- **LangGraph**: Optional checkpoint-based workflow execution

## Testing Strategy

- Backend tests: `pytest` with async support (`pytest-asyncio`)
- Test data: Located in `tests/data/` with anonymization support
- Integration tests: `tests/integration/` for API and orchestration flows
- Quality gates: Automated via `qa/quality_gates.py`

## Supervisor & Sub-agent Workflow

The system includes:
- **Supervisors**: Coordinate high-level workflows
- **Sub-agents**: Execute specific tasks (Codex, Claude, Gemini, etc.)
- **Register Sub-agent**: Manages token check-in/check-out
- **Community Folder**: Logs all changes with detailed tracking (`monitoring/`, `task_log.md`)

## Development Principles

- **Composable Services**: Prefer replaceable modules over monoliths
- **Security First**: Credential isolation, audit trails, workspace sandboxing
- **Observable Everything**: Structured events, metrics, and traces
- **Quality Enforcement**: 98% quality bar through automated audits and gates