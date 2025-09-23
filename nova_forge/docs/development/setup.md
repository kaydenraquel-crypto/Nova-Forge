# Nova Forge Development Setup

## Introduction

This document provides instructions for setting up the development environment for Nova Forge. Nova Forge is a production-grade orchestration platform that coordinates real AI CLI developers (Codex CLI, Claude CLI, Gemini CLI, Cursor, etc.) to build and maintain NovaSuite and future Nova projects.

## Prerequisites

- Python 3.11+
- Poetry
- Docker and Docker Compose
- Node.js 20+ and npm

## Backend Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/your-repo/nova-forge.git
   cd nova-forge
   ```

2. **Install Python dependencies:**
   The backend is a Python project using FastAPI and Poetry for dependency management. Navigate to the `backend/forge_orchestrator` directory and install the dependencies:
   ```bash
   cd backend/forge_orchestrator
   poetry install
   ```

3. **Set up the database:**
   Nova Forge uses PostgreSQL for the database. A Docker Compose file is provided for convenience.
   ```bash
   docker-compose up -d postgres
   ```

4. **Run database migrations:**
   Alembic is used for database migrations.
   ```bash
   cd backend/forge_orchestrator
   alembic upgrade head
   ```

5. **Run the backend server:**
   ```bash
   cd backend/forge_orchestrator
   uvicorn forge_orchestrator.app:app --reload
   ```

## Frontend Setup

1. **Install Node.js dependencies:**
   The frontend is a Next.js application. Navigate to the `ui` directory and install the dependencies:
   ```bash
   cd ui
   npm install
   ```

2. **Run the frontend server:**
   ```bash
   npm run dev
   ```

## Running the full stack

A Docker Compose file is provided to run the entire stack.

```bash
docker-compose up --build
```
