# Troubleshooting

This document lists common issues you might encounter and their solutions.

## Backend

### `alembic command not found`

**Issue:** You are trying to run a database migration, but the `alembic` command is not found.

**Solution:** Make sure you have activated the poetry shell. The dependencies, including alembic, are installed in a virtual environment managed by poetry.

```bash
cd backend/forge_orchestrator
poetry shell
alembic upgrade head
```

### `Cannot connect to database`

**Issue:** The backend server is unable to connect to the PostgreSQL database.

**Solution:**
1. Make sure the PostgreSQL database is running. You can start it with `docker-compose up -d postgres`.
2. Check the database connection settings in your `.env` file or environment variables. The default settings are in `backend/forge_orchestrator/config.py`.

## Frontend

### `npm command not found`

**Issue:** You are trying to install frontend dependencies, but the `npm` command is not found.

**Solution:** Make sure you have Node.js and npm installed. You can download them from the official website: https://nodejs.org/

### `Cannot connect to backend API`

**Issue:** The frontend is unable to connect to the backend API.

**Solution:**
1. Make sure the backend server is running. You can start it with `uvicorn forge_orchestrator.app:app --reload`.
2. Check the API URL in the frontend code. The default URL is `http://localhost:8000`.
