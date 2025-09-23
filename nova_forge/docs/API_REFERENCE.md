# Nova Forge API Reference

## Table of Contents
1. [Introduction](#introduction)
2. [Authentication](#authentication)
3. [Core Endpoints](#core-endpoints)
4. [Data Models](#data-models)
5. [Error Handling](#error-handling)
6. [WebSocket API](#websocket-api)
7. [Webhook Integration](#webhook-integration)
8. [Examples](#examples)

## Introduction

The Nova Forge API provides programmatic access to all platform capabilities including task management, agent orchestration, workflow execution, and monitoring. The API follows REST principles and uses JSON for data exchange.

### Base URL
```
http://localhost:8000
```

### API Version
```
v1 (current)
```

### Content Type
All requests and responses use `application/json` unless otherwise specified.

## Authentication

Nova Forge uses JWT (JSON Web Tokens) for API authentication.

### Getting an Access Token

#### Endpoint
```
POST /auth/token
```

#### Request
```bash
curl -X POST "http://localhost:8000/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=your_username&password=your_password"
```

#### Response
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

### Using the Token

Include the token in the Authorization header for all authenticated requests:

```bash
curl -H "Authorization: Bearer YOUR_TOKEN" \
  "http://localhost:8000/api/endpoint"
```

### Token Refresh

Tokens expire after 1 hour by default. Obtain a new token using the same `/auth/token` endpoint.

### User Management

#### Create User
```
POST /auth/users
```

```json
{
  "username": "john.doe",
  "email": "john@example.com",
  "password": "secure_password",
  "roles": ["developer"]
}
```

#### Get Current User
```
GET /auth/me
```

## Core Endpoints

### Health Check

#### Get System Health
```
GET /api/health
```

**Description**: Returns the health status of all system components.

**Authentication**: Not required

**Response**:
```json
{
  "connectors": true,
  "market_data": true,
  "strategies": true,
  "orders": true,
  "risk_manager": true,
  "overall": true
}
```

### Task Management

#### Create Task
```
POST /tasks
```

**Description**: Create a new task for agent execution.

**Authentication**: Required

**Request Body**:
```json
{
  "task_id": "unique-task-identifier",
  "description": "Detailed description of the work to be done",
  "priority": 5,
  "metadata": {
    "connector_triggers": {
      "plan": ["claude"],
      "implement": ["codex"],
      "review": ["claude"],
      "audit": ["gemini"]
    },
    "requirements": ["requirement1", "requirement2"],
    "tags": ["authentication", "security"]
  }
}
```

**Response**:
```json
{
  "task_id": "unique-task-identifier",
  "description": "Detailed description of the work to be done",
  "status": "pending",
  "priority": 5,
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:30:00Z",
  "metadata": {
    "connector_triggers": {
      "plan": ["claude"],
      "implement": ["codex"],
      "review": ["claude"],
      "audit": ["gemini"]
    },
    "requirements": ["requirement1", "requirement2"],
    "tags": ["authentication", "security"]
  }
}
```

#### List Tasks
```
GET /tasks
```

**Description**: Retrieve all tasks with optional filtering.

**Authentication**: Required

**Query Parameters**:
- `status` (optional): Filter by task status (`pending`, `running`, `completed`, `failed`)
- `priority` (optional): Filter by priority level (1-10)
- `limit` (optional): Maximum number of results (default: 100)
- `offset` (optional): Number of results to skip (default: 0)

**Example**:
```bash
GET /tasks?status=running&priority=5&limit=10
```

**Response**:
```json
[
  {
    "task_id": "task-1",
    "description": "Task description",
    "status": "running",
    "priority": 5,
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-01-15T10:35:00Z",
    "metadata": {...}
  }
]
```

#### Get Task Details
```
GET /tasks/{task_id}
```

**Description**: Retrieve detailed information about a specific task.

**Authentication**: Required

**Path Parameters**:
- `task_id`: Unique task identifier

**Response**: Same as Create Task response

#### Update Task
```
PUT /tasks/{task_id}
```

**Description**: Update an existing task.

**Authentication**: Required

**Request Body**: Same as Create Task

**Response**: Updated task object

#### Delete Task
```
DELETE /tasks/{task_id}
```

**Description**: Delete a task (only if not running).

**Authentication**: Required

**Response**:
```json
{
  "message": "Task deleted successfully"
}
```

### Workflow Execution

#### Trigger Workflow Run
```
POST /forge/runs
```

**Description**: Start a workflow execution for a task.

**Authentication**: Required

**Request Body**:
```json
{
  "task_id": "unique-task-identifier",
  "run_mode": "full",
  "checkpoint_id": null,
  "config": {
    "timeout_minutes": 60,
    "max_retries": 3,
    "parallel_execution": true
  }
}
```

**Response**:
```json
{
  "run_id": "run-12345",
  "task_id": "unique-task-identifier",
  "status": "running",
  "started_at": "2024-01-15T10:30:00Z",
  "config": {
    "timeout_minutes": 60,
    "max_retries": 3,
    "parallel_execution": true
  }
}
```

#### Get Latest Run
```
GET /forge/tasks/{task_id}/runs/latest
```

**Description**: Get the most recent workflow run for a task.

**Authentication**: Required

**Response**:
```json
{
  "run_id": "run-12345",
  "task_id": "unique-task-identifier",
  "status": "completed",
  "started_at": "2024-01-15T10:30:00Z",
  "completed_at": "2024-01-15T11:45:00Z",
  "checkpoints": [
    {
      "checkpoint_id": "cp-1",
      "step": "planner",
      "status": "completed",
      "timestamp": "2024-01-15T10:35:00Z"
    },
    {
      "checkpoint_id": "cp-2",
      "step": "builder",
      "status": "completed",
      "timestamp": "2024-01-15T11:20:00Z"
    }
  ],
  "results": {
    "artifacts": ["auth.py", "tests.py"],
    "metrics": {
      "execution_time": 4500,
      "lines_of_code": 234,
      "test_coverage": 85
    }
  }
}
```

#### List All Runs
```
GET /forge/runs
```

**Description**: List all workflow runs with filtering options.

**Authentication**: Required

**Query Parameters**:
- `task_id` (optional): Filter by task
- `status` (optional): Filter by run status
- `start_date` (optional): Filter runs after date (ISO 8601)
- `end_date` (optional): Filter runs before date (ISO 8601)

#### Resume from Checkpoint
```
POST /forge/runs/{run_id}/resume
```

**Description**: Resume a failed workflow from a specific checkpoint.

**Authentication**: Required

**Request Body**:
```json
{
  "checkpoint_id": "cp-2",
  "config_overrides": {
    "timeout_minutes": 120
  }
}
```

### Agent Management

#### List Connectors
```
GET /connectors
```

**Description**: Get all available AI agent connectors and their status.

**Authentication**: Required

**Response**:
```json
[
  {
    "name": "codex",
    "display_name": "Codex CLI",
    "description": "Fast coding and algorithmic tasks",
    "status": "online",
    "capabilities": ["code_generation", "debugging", "optimization"],
    "current_load": 3,
    "max_capacity": 10,
    "last_heartbeat": "2024-01-15T10:45:00Z",
    "metrics": {
      "tasks_completed": 1234,
      "average_response_time": 2.3,
      "success_rate": 0.95
    }
  },
  {
    "name": "claude",
    "display_name": "Claude CLI",
    "description": "Planning and complex reasoning",
    "status": "online",
    "capabilities": ["planning", "review", "integration"],
    "current_load": 2,
    "max_capacity": 5,
    "last_heartbeat": "2024-01-15T10:45:00Z",
    "metrics": {
      "tasks_completed": 567,
      "average_response_time": 8.7,
      "success_rate": 0.98
    }
  }
]
```

#### Execute Connector Manually
```
POST /connectors/{name}/execute
```

**Description**: Execute a specific connector with custom input.

**Authentication**: Required

**Path Parameters**:
- `name`: Connector name (e.g., "codex", "claude", "gemini")

**Request Body**:
```json
{
  "action": "generate_code",
  "payload": {
    "description": "Create a password hashing function",
    "language": "python",
    "requirements": ["use bcrypt", "include salt"]
  },
  "config": {
    "timeout": 30,
    "model": "gpt-4"
  }
}
```

**Response**:
```json
{
  "execution_id": "exec-789",
  "connector": "codex",
  "status": "completed",
  "started_at": "2024-01-15T10:30:00Z",
  "completed_at": "2024-01-15T10:32:15Z",
  "result": {
    "code": "import bcrypt\n\ndef hash_password(password: str) -> str:\n    salt = bcrypt.gensalt()\n    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')",
    "explanation": "This function uses bcrypt to hash passwords with a generated salt.",
    "files_created": ["auth_utils.py"],
    "tests": ["test_auth_utils.py"]
  },
  "metadata": {
    "model_used": "gpt-4",
    "tokens_consumed": 150,
    "execution_time": 2.15
  }
}
```

#### Get Connector Run History
```
GET /connectors/{name}/runs
```

**Description**: Get execution history for a specific connector.

**Authentication**: Required

**Query Parameters**:
- `limit` (optional): Maximum results (default: 50)
- `offset` (optional): Results to skip (default: 0)
- `start_date` (optional): Filter from date
- `end_date` (optional): Filter to date

**Response**:
```json
[
  {
    "execution_id": "exec-789",
    "connector": "codex",
    "action": "generate_code",
    "status": "completed",
    "started_at": "2024-01-15T10:30:00Z",
    "completed_at": "2024-01-15T10:32:15Z",
    "execution_time": 2.15,
    "success": true
  }
]
```

### Monitoring and Metrics

#### Get System Metrics
```
GET /metrics
```

**Description**: Get Prometheus-compatible metrics.

**Authentication**: Required

**Response**: Prometheus format metrics

#### Stream Telemetry
```
GET /telemetry/stream
```

**Description**: Server-sent events stream of real-time telemetry data.

**Authentication**: Required

**Response**: SSE stream with JSON events

#### Get Performance Analytics
```
GET /analytics/performance
```

**Description**: Get detailed performance analytics.

**Authentication**: Required

**Query Parameters**:
- `period`: Time period (`hour`, `day`, `week`, `month`)
- `metric`: Specific metric (`response_time`, `success_rate`, `throughput`)

**Response**:
```json
{
  "period": "day",
  "start_time": "2024-01-15T00:00:00Z",
  "end_time": "2024-01-15T23:59:59Z",
  "metrics": {
    "total_tasks": 45,
    "successful_tasks": 42,
    "failed_tasks": 3,
    "average_execution_time": 320.5,
    "agent_utilization": {
      "codex": 0.75,
      "claude": 0.60,
      "gemini": 0.40
    }
  }
}
```

## Data Models

### Task Model
```typescript
interface Task {
  task_id: string;
  description: string;
  status: "pending" | "running" | "completed" | "failed" | "paused";
  priority: number; // 1-10
  created_at: string; // ISO 8601
  updated_at: string; // ISO 8601
  metadata: {
    connector_triggers?: Record<string, string[]>;
    requirements?: string[];
    tags?: string[];
    estimated_duration?: string;
    complexity?: "low" | "medium" | "high";
    [key: string]: any;
  };
}
```

### ForgeRun Model
```typescript
interface ForgeRun {
  run_id: string;
  task_id: string;
  status: "pending" | "running" | "completed" | "failed" | "paused";
  started_at: string;
  completed_at?: string;
  checkpoints: Checkpoint[];
  config: RunConfig;
  results?: RunResults;
  error?: string;
}

interface Checkpoint {
  checkpoint_id: string;
  step: string;
  status: "pending" | "running" | "completed" | "failed";
  timestamp: string;
  agent?: string;
  input?: any;
  output?: any;
}

interface RunConfig {
  timeout_minutes: number;
  max_retries: number;
  parallel_execution: boolean;
  [key: string]: any;
}

interface RunResults {
  artifacts: string[];
  metrics: Record<string, any>;
  quality_gates: QualityGateResult[];
}
```

### Connector Model
```typescript
interface Connector {
  name: string;
  display_name: string;
  description: string;
  status: "online" | "offline" | "error";
  capabilities: string[];
  current_load: number;
  max_capacity: number;
  last_heartbeat: string;
  metrics: ConnectorMetrics;
}

interface ConnectorMetrics {
  tasks_completed: number;
  average_response_time: number;
  success_rate: number;
  last_24h_requests: number;
}
```

### ConnectorResult Model
```typescript
interface ConnectorResult {
  execution_id: string;
  connector: string;
  status: "pending" | "running" | "completed" | "failed";
  started_at: string;
  completed_at?: string;
  result?: {
    code?: string;
    explanation?: string;
    files_created?: string[];
    tests?: string[];
    [key: string]: any;
  };
  metadata: {
    model_used?: string;
    tokens_consumed?: number;
    execution_time?: number;
    [key: string]: any;
  };
  error?: string;
}
```

## Error Handling

### HTTP Status Codes

| Code | Description |
|------|-------------|
| 200  | Success |
| 201  | Created |
| 400  | Bad Request |
| 401  | Unauthorized |
| 403  | Forbidden |
| 404  | Not Found |
| 422  | Validation Error |
| 429  | Rate Limited |
| 500  | Internal Server Error |

### Error Response Format

```json
{
  "error": {
    "code": "TASK_NOT_FOUND",
    "message": "Task with ID 'invalid-id' not found",
    "details": {
      "task_id": "invalid-id",
      "suggestion": "Check the task ID and try again"
    }
  }
}
```

### Validation Errors

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [
      {
        "loc": ["body", "priority"],
        "msg": "Priority must be between 1 and 10",
        "type": "value_error"
      }
    ]
  }
}
```

### Common Error Codes

| Code | Description |
|------|-------------|
| `AUTHENTICATION_FAILED` | Invalid credentials |
| `TOKEN_EXPIRED` | JWT token has expired |
| `TASK_NOT_FOUND` | Task does not exist |
| `CONNECTOR_OFFLINE` | Required agent is unavailable |
| `WORKFLOW_FAILED` | Workflow execution failed |
| `VALIDATION_ERROR` | Request validation failed |
| `RATE_LIMITED` | Too many requests |
| `QUOTA_EXCEEDED` | Usage quota exceeded |

## WebSocket API

### Connect to WebSocket
```
ws://localhost:8000/ws/events
```

### Authentication
Send JWT token as query parameter:
```
ws://localhost:8000/ws/events?token=YOUR_TOKEN
```

### Event Types

#### Task Status Updates
```json
{
  "type": "task_status_changed",
  "timestamp": "2024-01-15T10:30:00Z",
  "data": {
    "task_id": "auth-system-setup",
    "old_status": "running",
    "new_status": "completed"
  }
}
```

#### Agent Status Updates
```json
{
  "type": "agent_status_changed",
  "timestamp": "2024-01-15T10:30:00Z",
  "data": {
    "agent": "codex",
    "status": "online",
    "load": 3
  }
}
```

#### Workflow Progress
```json
{
  "type": "workflow_progress",
  "timestamp": "2024-01-15T10:30:00Z",
  "data": {
    "run_id": "run-12345",
    "task_id": "auth-system-setup",
    "step": "builder",
    "progress": 0.65,
    "estimated_remaining": 300
  }
}
```

## Webhook Integration

### GitHub Webhooks

#### Setup
Configure your GitHub repository to send webhooks to:
```
POST http://localhost:8000/webhooks/github
```

#### Supported Events
- `pull_request.opened`
- `pull_request.synchronize`
- `push`
- `release.published`

#### Example Payload
```json
{
  "action": "opened",
  "pull_request": {
    "id": 123,
    "number": 45,
    "title": "Add user authentication",
    "html_url": "https://github.com/org/repo/pull/45",
    "head": {
      "sha": "abc123def456"
    },
    "base": {
      "ref": "main"
    }
  },
  "repository": {
    "name": "my-project",
    "full_name": "org/my-project"
  }
}
```

### Slack Webhooks

#### Setup
Configure Slack webhooks for notifications:
```
POST http://localhost:8000/webhooks/slack
```

#### Event Types
- Task completion
- Workflow failures
- Quality gate violations
- Agent status changes

### Custom Webhooks

#### Register Custom Webhook
```
POST /webhooks/custom
```

```json
{
  "name": "custom-integration",
  "url": "https://your-service.com/webhook",
  "events": ["task_completed", "workflow_failed"],
  "secret": "webhook-secret",
  "active": true
}
```

## Examples

### Complete Task Workflow Example

#### 1. Create Authentication Task
```bash
curl -X POST "http://localhost:8000/tasks" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "auth-system-v2",
    "description": "Implement OAuth2 authentication with JWT tokens",
    "priority": 8,
    "metadata": {
      "connector_triggers": {
        "plan": ["claude"],
        "implement": ["codex"],
        "test": ["codex"],
        "review": ["claude"],
        "audit": ["gemini"]
      },
      "requirements": [
        "OAuth2 authorization code flow",
        "JWT token generation",
        "Refresh token support",
        "PKCE for security"
      ],
      "deliverables": [
        "Authentication service",
        "Token validation middleware",
        "Comprehensive tests",
        "API documentation"
      ]
    }
  }'
```

#### 2. Start Workflow
```bash
curl -X POST "http://localhost:8000/forge/runs" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "auth-system-v2",
    "run_mode": "full",
    "config": {
      "timeout_minutes": 90,
      "max_retries": 2,
      "parallel_execution": true
    }
  }'
```

#### 3. Monitor Progress
```bash
# Get latest run status
curl -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/forge/tasks/auth-system-v2/runs/latest"

# Stream real-time updates
curl -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/telemetry/stream"
```

### Bulk Operations Example

#### Create Multiple Related Tasks
```bash
# Create parent task
curl -X POST "http://localhost:8000/tasks" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "auth-database",
    "description": "Design authentication database schema",
    "priority": 9,
    "metadata": {
      "connector_triggers": {
        "plan": ["claude"],
        "implement": ["codex"]
      },
      "parent_task": null,
      "dependencies": []
    }
  }'

# Create dependent task
curl -X POST "http://localhost:8000/tasks" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "auth-api",
    "description": "Implement authentication API endpoints",
    "priority": 8,
    "metadata": {
      "connector_triggers": {
        "implement": ["codex"],
        "review": ["claude"]
      },
      "parent_task": "auth-system-v2",
      "dependencies": ["auth-database"]
    }
  }'
```

### Error Handling Example

```bash
# Handle validation errors
response=$(curl -s -X POST "http://localhost:8000/tasks" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "",
    "description": "",
    "priority": 15
  }')

if echo "$response" | grep -q "error"; then
  echo "Task creation failed:"
  echo "$response" | jq '.error'
else
  echo "Task created successfully"
fi
```

### Monitoring and Alerting Example

```bash
# Check system health
health=$(curl -s "http://localhost:8000/api/health")
overall_health=$(echo "$health" | jq -r '.overall')

if [ "$overall_health" != "true" ]; then
  echo "System health check failed"
  echo "$health" | jq '.'
  # Send alert to monitoring system
  curl -X POST "https://monitoring.example.com/alert" \
    -H "Content-Type: application/json" \
    -d "{\"message\": \"Nova Forge health check failed\", \"details\": $health}"
fi

# Monitor agent performance
agents=$(curl -s -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/connectors")

echo "$agents" | jq -r '.[] | select(.status != "online") | "Agent \(.name) is \(.status)"'
```

---

## Rate Limiting

### Default Limits
- **API Requests**: 120 per minute, 2000 per hour
- **WebSocket Connections**: 10 per user
- **Concurrent Tasks**: 50 per organization

### Headers
Rate limit information is included in response headers:
```
X-RateLimit-Limit: 120
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1642684800
```

### Rate Limit Exceeded Response
```json
{
  "error": {
    "code": "RATE_LIMITED",
    "message": "Rate limit exceeded",
    "details": {
      "limit": 120,
      "window": "1 minute",
      "reset_at": "2024-01-15T10:31:00Z"
    }
  }
}
```

---

## SDK and Client Libraries

### Python SDK
```python
from nova_forge import NovaForgeClient

client = NovaForgeClient(
    base_url="http://localhost:8000",
    token="your-jwt-token"
)

# Create task
task = client.tasks.create(
    task_id="example-task",
    description="Example task description",
    priority=5
)

# Start workflow
run = client.forge.start_run(task.task_id)

# Monitor progress
for update in client.websocket.stream_events():
    if update.type == "workflow_progress":
        print(f"Progress: {update.data.progress * 100}%")
```

### JavaScript/TypeScript SDK
```typescript
import { NovaForgeClient } from '@nova-forge/client';

const client = new NovaForgeClient({
  baseUrl: 'http://localhost:8000',
  token: 'your-jwt-token'
});

// Create task
const task = await client.tasks.create({
  taskId: 'example-task',
  description: 'Example task description',
  priority: 5
});

// Start workflow
const run = await client.forge.startRun(task.taskId);

// Monitor with WebSocket
client.websocket.onEvent('workflow_progress', (event) => {
  console.log(`Progress: ${event.data.progress * 100}%`);
});
```

---

*API Reference Version: 1.0.0*
*Last Updated: January 2024*