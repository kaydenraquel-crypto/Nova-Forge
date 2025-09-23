# Nova Forge API Documentation

Nova Forge is a comprehensive orchestration platform that manages tasks, connectors, and automated workflows. This documentation provides complete API coverage for all endpoints.

## Table of Contents

- [Getting Started](#getting-started)
- [Authentication](#authentication)
- [Base URL](#base-url)
- [API Endpoints](#api-endpoints)
  - [System Endpoints](#system-endpoints)
  - [Task Management](#task-management)
  - [Forge Runs](#forge-runs)
  - [Connectors](#connectors)
  - [Telemetry](#telemetry)
- [Error Handling](#error-handling)
- [Rate Limiting](#rate-limiting)
- [Testing](#testing)

## Getting Started

The Nova Forge API is a REST API with WebSocket support for real-time features. All API access is over HTTP/HTTPS, and all data is sent and received as JSON.

### Requirements

- Python 3.9+
- FastAPI application running on port 8000 (development)
- Optional: Redis for enhanced caching and pub/sub functionality

### Development Setup

1. Start the Nova Forge backend server:
   ```bash
   cd backend/forge_orchestrator
   python -m uvicorn forge_orchestrator.app:app --host 0.0.0.0 --port 8000 --reload
   ```

2. The API will be available at `http://localhost:8000`

3. Interactive API documentation is available at:
   - Swagger UI: `http://localhost:8000/docs`
   - ReDoc: `http://localhost:8000/redoc`

## Authentication

**Current Status:** No authentication required for development environments.

**Production Note:** Production deployments should implement appropriate authentication mechanisms such as API keys, OAuth2, or JWT tokens.

## Base URL

- **Development:** `http://localhost:8000`
- **Production:** Contact your system administrator for the production URL

## API Endpoints

### System Endpoints

#### Health Check

Check the health and status of the Nova Forge service.

**Endpoint:** `GET /health`

**Response Example:**
```json
{
  "status": "ok",
  "version": "0.1.0"
}
```

**cURL Example:**
```bash
curl -X GET "http://localhost:8000/health" \
  -H "Content-Type: application/json"
```

#### Get Metrics

Retrieve system metrics in Prometheus format.

**Endpoint:** `GET /metrics`

**Response:** Prometheus-formatted metrics data

**cURL Example:**
```bash
curl -X GET "http://localhost:8000/metrics"
```

### Task Management

#### List Tasks

Retrieve all tasks in the system.

**Endpoint:** `GET /tasks`

**Response Example:**
```json
[
  {
    "task_id": "example-task-001",
    "description": "Example task for testing API",
    "required_capabilities": ["build", "test"],
    "metadata": {
      "priority": "high",
      "environment": "development"
    },
    "status": "pending",
    "last_run_id": null
  }
]
```

**cURL Example:**
```bash
curl -X GET "http://localhost:8000/tasks" \
  -H "Content-Type: application/json"
```

#### Create Task

Create a new task or update an existing one.

**Endpoint:** `POST /tasks`

**Request Body:**
```json
{
  "task_id": "example-task-001",
  "description": "Example task for testing API",
  "required_capabilities": ["build", "test"],
  "metadata": {
    "priority": "high",
    "environment": "development"
  }
}
```

**Response Example:**
```json
{
  "task_id": "example-task-001",
  "description": "Example task for testing API",
  "required_capabilities": ["build", "test"],
  "metadata": {
    "priority": "high",
    "environment": "development"
  },
  "status": "pending",
  "last_run_id": null
}
```

**cURL Example:**
```bash
curl -X POST "http://localhost:8000/tasks" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "example-task-001",
    "description": "Example task for testing API",
    "required_capabilities": ["build", "test"],
    "metadata": {
      "priority": "high",
      "environment": "development"
    }
  }'
```

### Forge Runs

#### Trigger Run

Trigger a new Forge run for a task.

**Endpoint:** `POST /forge/runs`

**Request Body:**
```json
{
  "task_id": "example-task-001",
  "description": "Trigger run for example task"
}
```

**Response Example:**
```json
{
  "run_id": "run-12345",
  "task_id": "example-task-001",
  "plan": "Execution plan details...",
  "build_summary": "Build summary...",
  "log": ["Log entry 1", "Log entry 2"],
  "status": "in_progress"
}
```

**cURL Example:**
```bash
curl -X POST "http://localhost:8000/forge/runs" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "example-task-001",
    "description": "Trigger run for example task"
  }'
```

#### Get Latest Run

Retrieve the most recent run for a specific task.

**Endpoint:** `GET /forge/tasks/{task_id}/runs/latest`

**Response Example:**
```json
{
  "run_id": "run-12345",
  "task_id": "example-task-001",
  "plan": "Execution plan details...",
  "build_summary": "Build summary...",
  "log": ["Log entry 1", "Log entry 2"],
  "status": "completed"
}
```

**cURL Example:**
```bash
curl -X GET "http://localhost:8000/forge/tasks/example-task-001/runs/latest" \
  -H "Content-Type: application/json"
```

### Connectors

#### List Connectors

Retrieve a list of all available connectors in the system.

**Endpoint:** `GET /connectors`

**Response Example:**
```json
[
  {
    "name": "codex",
    "status": "active",
    "capabilities": ["build", "analyze", "document"]
  },
  {
    "name": "gemini",
    "status": "active",
    "capabilities": ["audit", "analyze", "document"]
  }
]
```

**cURL Example:**
```bash
curl -X GET "http://localhost:8000/connectors" \
  -H "Content-Type: application/json"
```

#### Execute Connector

Execute a specific connector with the provided parameters.

**Endpoint:** `POST /connectors/{name}/execute`

**Request Body:**
```json
{
  "task_id": "connector-test-task",
  "action": "build",
  "objective": "Test connector execution",
  "stage": "development",
  "metadata": {
    "test_mode": true
  },
  "context": {
    "environment": "test"
  }
}
```

**Response Example:**
```json
{
  "request_id": "req-67890",
  "task_id": "connector-test-task",
  "status": "success",
  "summary": "Connector execution completed successfully",
  "artifacts": [
    {
      "name": "output.txt",
      "type": "file",
      "content": "Execution output...",
      "uri": null
    }
  ],
  "log": ["Starting execution...", "Execution completed"],
  "error": null
}
```

**cURL Example:**
```bash
curl -X POST "http://localhost:8000/connectors/codex/execute" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "connector-test-task",
    "action": "build",
    "objective": "Test connector execution",
    "stage": "development",
    "metadata": {
      "test_mode": true
    },
    "context": {
      "environment": "test"
    }
  }'
```

#### List Connector Runs

Retrieve execution history for a specific connector.

**Endpoint:** `GET /connectors/{name}/runs`

**Response Example:**
```json
[
  {
    "id": 1,
    "task_id": "connector-test-task",
    "connector_name": "codex",
    "stage": "development",
    "action": "build",
    "request_id": "req-67890",
    "status": "success",
    "summary": "Connector execution completed successfully",
    "objective": "Test connector execution",
    "artifacts": [],
    "log": ["Starting execution...", "Execution completed"],
    "created_at": "2023-10-15T10:30:00Z"
  }
]
```

**cURL Example:**
```bash
curl -X GET "http://localhost:8000/connectors/codex/runs" \
  -H "Content-Type: application/json"
```

### Telemetry

#### Telemetry Stream (Server-Sent Events)

Establish a server-sent events stream for real-time telemetry data.

**Endpoint:** `GET /telemetry/stream`

**Response:** Event stream with telemetry data

**cURL Example:**
```bash
curl -X GET "http://localhost:8000/telemetry/stream" \
  -H "Accept: text/event-stream"
```

**JavaScript Example:**
```javascript
const eventSource = new EventSource('http://localhost:8000/telemetry/stream');

eventSource.onmessage = function(event) {
  const data = JSON.parse(event.data);
  console.log('Telemetry data:', data);
};

eventSource.onerror = function(event) {
  console.error('EventSource failed:', event);
};
```

#### Telemetry WebSocket

Establish a WebSocket connection for real-time telemetry data streaming.

**Endpoint:** `WebSocket /telemetry/ws`

**WebSocket URL:** `ws://localhost:8000/telemetry/ws`

**JavaScript Example:**
```javascript
const ws = new WebSocket('ws://localhost:8000/telemetry/ws');

ws.onopen = function(event) {
  console.log('WebSocket connected');
};

ws.onmessage = function(event) {
  const data = JSON.parse(event.data);
  console.log('Telemetry data:', data);
};

ws.onclose = function(event) {
  console.log('WebSocket disconnected');
};

ws.onerror = function(error) {
  console.error('WebSocket error:', error);
};
```

## Error Handling

The API uses conventional HTTP response codes to indicate the success or failure of an API request.

### HTTP Status Codes

- `200` - OK: The request was successful
- `201` - Created: The resource was created successfully
- `400` - Bad Request: The request was invalid or cannot be served
- `404` - Not Found: The requested resource could not be found
- `422` - Unprocessable Entity: The request was well-formed but was unable to be followed due to semantic errors
- `500` - Internal Server Error: Something went wrong on the server

### Error Response Format

```json
{
  "detail": "Error description here"
}
```

### Validation Error Response Format

```json
{
  "detail": [
    {
      "loc": ["field_name"],
      "msg": "Field is required",
      "type": "value_error.missing"
    }
  ]
}
```

## Rate Limiting

**Current Status:** No rate limiting is currently implemented.

**Future Implementation:** Rate limiting may be added in future versions to prevent abuse and ensure fair usage.

## Testing

### API Test Suite

A comprehensive test suite is available at `docs/api/api_test_suite.py`. To run the tests:

```bash
cd nova_forge
python docs/api/api_test_suite.py
```

### Postman Collection

A complete Postman collection is available at `docs/api/postman_collection.json`. Import this collection into Postman to test all API endpoints interactively.

### Manual Testing

You can test individual endpoints using curl commands provided in this documentation or use tools like:

- **Postman**: Import the provided collection
- **HTTPie**: `http GET localhost:8000/health`
- **Insomnia**: Create requests based on the provided examples
- **Browser**: For GET endpoints, you can test directly in your browser

## Additional Resources

- **OpenAPI Specification**: `docs/api/openapi.yaml`
- **Interactive Documentation**: `http://localhost:8000/docs` (when server is running)
- **ReDoc Documentation**: `http://localhost:8000/redoc` (when server is running)
- **Source Code**: `backend/forge_orchestrator/`

## Support

For issues, questions, or contributions, please contact the Nova Forge Development Team.