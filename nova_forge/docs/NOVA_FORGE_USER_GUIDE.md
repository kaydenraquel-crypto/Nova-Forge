# Nova Forge: Complete User Guide

## Table of Contents
1. [Overview](#overview)
2. [Getting Started](#getting-started)
3. [Core Concepts](#core-concepts)
4. [User Interface Guide](#user-interface-guide)
5. [API Reference](#api-reference)
6. [Workflows & Use Cases](#workflows--use-cases)
7. [Administration](#administration)
8. [Troubleshooting](#troubleshooting)
9. [Advanced Features](#advanced-features)

## Overview

### What is Nova Forge?
Nova Forge is a production-grade AI orchestration platform that coordinates multiple AI CLI developers (Codex, Claude, Gemini, Cursor, etc.) to build and maintain software projects. It provides a centralized control plane for managing AI agents, tasks, workflows, and quality gates.

### Key Features
- **Multi-Agent Orchestration**: Coordinate different AI CLIs through standardized connectors
- **LangGraph Workflows**: Visual workflow designer with checkpoint persistence
- **Quality Gates**: Automated testing, auditing, and compliance enforcement
- **Real-time Monitoring**: Live dashboards, metrics, and performance tracking
- **Secure Execution**: Sandboxed environments with audit trails and policy enforcement
- **Enterprise Ready**: Authentication, RBAC, and production deployment capabilities

### Architecture Overview
```
┌─────────────────────────────────────────────────────────────┐
│                    Nova Forge UI (Port 3001)               │
│              Next.js Dashboard & Controls                   │
└─────────────────────────┬───────────────────────────────────┘
                          │ REST/WebSocket
┌─────────────────────────▼───────────────────────────────────┐
│              Backend API Server (Port 8000)                │
│         FastAPI + SQLModel + LangGraph Engine              │
├─────────────────┬───────────────┬───────────────────────────┤
│   Task Service  │ Auth Service  │   Connector Service       │
│   Workflows     │ RBAC/Policy   │   Agent Management        │
└─────────────────┴───────────────┴───────────────────────────┘
```

## Getting Started

### Prerequisites
- Python 3.11+
- Node.js 18+
- Git
- Docker (optional, for production deployment)

### Installation

#### 1. Clone the Repository
```bash
git clone https://github.com/kaydenraquel-crypto/Nova-Forge.git
cd Nova-Forge
```

#### 2. Backend Setup
```bash
# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# Install dependencies
pip install -r backend/forge_orchestrator/requirements.txt
pip install -e backend/forge_orchestrator/[dev]

# Install authentication dependencies
pip install passlib[bcrypt] pydantic[email] PyJWT

# Apply database migrations
cd backend/forge_orchestrator
alembic upgrade head

# Run tests to verify installation
pytest tests
```

#### 3. Frontend Setup
```bash
cd ui
npm install
```

### Running Nova Forge

#### 1. Start the Backend API
```bash
cd backend/forge_orchestrator
uvicorn forge_orchestrator.app:app --host 0.0.0.0 --port 8000 --reload
```

#### 2. Start the Frontend UI
```bash
cd ui
npm run dev
```

#### 3. Access the Application
- **Frontend UI**: http://localhost:3001
- **API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/api/health

### Environment Configuration
Create a `.env` file in the backend directory:

```bash
# Database
FORGE_DATABASE_URL=sqlite:///./nova_forge.db

# Redis (optional)
FORGE_REDIS_URL=redis://localhost:6379

# LangGraph
FORGE_LANGGRAPH_ENABLED=true
FORGE_LANGGRAPH_CHECKPOINT_PATH=./checkpoints

# Authentication
JWT_SECRET_KEY=your-secret-key-here
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30

# Security
CORS_ORIGINS=["http://localhost:3000", "http://localhost:3001"]
```

## Core Concepts

### Tasks
Tasks are the fundamental units of work in Nova Forge. Each task represents a specific objective that needs to be accomplished by one or more AI agents.

**Task Properties:**
- `task_id`: Unique identifier
- `description`: Human-readable description of the work
- `status`: Current state (pending, running, completed, failed)
- `priority`: Execution priority (1-10)
- `metadata`: Additional configuration and connector triggers

### Agents
Agents are AI CLI tools that can execute tasks. Nova Forge supports various agent types:

- **Codex CLI**: Rapid coding and algorithmic tasks
- **Claude CLI**: Planning and complex feature integration
- **Gemini CLI**: Auditing, documentation, and QA
- **Cursor**: Frontend/UI specialization
- **Aider**: Git-native implementation assistance

### Connectors
Connectors provide standardized interfaces for communicating with different AI CLIs through the MCP (Model Context Protocol) specification.

### Workflows
Workflows define the sequence of steps needed to complete complex tasks. Nova Forge uses LangGraph for visual workflow design and execution.

### Quality Gates
Quality gates are checkpoints that ensure work meets defined standards before proceeding. They include:
- Automated testing
- Security scanning
- Code review
- Compliance verification
- Performance benchmarks

## User Interface Guide

### Dashboard Overview
The main dashboard provides a high-level view of system status and activity.

**Key Components:**
- **System Health**: Overall platform status and service availability
- **Active Tasks**: Currently running and queued tasks
- **Agent Status**: Connected agents and their current state
- **Recent Activity**: Timeline of recent actions and events

### Navigation Structure

#### Main Sections
1. **Dashboard**: System overview and key metrics
2. **Tasks**: Task management and tracking
3. **Agents**: Agent registry and management
4. **Artifacts**: Generated files and outputs
5. **Approvals**: Human approval workflows
6. **LangGraph**: Visual workflow designer

#### Workflow Sections
1. **Quality Gates**: Quality enforcement dashboard
2. **Testing**: Test execution and results
3. **AI Test Gen**: AI-powered test generation

#### Policy & Governance
1. **Policy Editor**: Create and manage policies
2. **Policy Approval**: Review policy changes
3. **Governance**: Resource tracking and compliance

#### System Monitoring
1. **Monitoring**: System health and metrics
2. **Performance**: Performance analytics
3. **Chaos Engineering**: Resilience testing
4. **Analytics**: Usage and performance insights
5. **Activity**: System activity logs

### Task Management

#### Creating Tasks
1. Click the "Create Task" button in the sidebar
2. Fill in the task details:
   - **Description**: Clear description of the work needed
   - **Priority**: Set priority level (1-10)
   - **Connector Triggers**: Specify which agents should handle different phases
3. Click "Create" to submit the task

#### Monitoring Task Progress
- View task status in the Tasks section
- Click on a task to see detailed execution logs
- Monitor real-time progress through the activity feed

### Agent Management

#### Viewing Agent Status
- Navigate to the Agents section
- See which agents are online/offline
- Monitor agent workload and performance

#### Configuring Agents
- Set agent capabilities and specializations
- Configure resource limits and timeouts
- Manage agent authentication and permissions

### Workflow Design

#### Using LangGraph
1. Navigate to the LangGraph section
2. Create a new workflow or edit existing ones
3. Drag and drop nodes to design your workflow:
   - **Planner**: Breaks down tasks into steps
   - **Builder**: Executes implementation work
   - **Reviewer**: Performs code review and validation
   - **Auditor**: Conducts final quality checks

#### Checkpoint Management
- Workflows automatically save checkpoints at each step
- Resume failed workflows from the last checkpoint
- Review execution history and debug issues

## API Reference

### Authentication
All API endpoints (except health checks) require authentication using JWT tokens.

```bash
# Get access token
curl -X POST "http://localhost:8000/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=your_username&password=your_password"

# Use token in requests
curl -H "Authorization: Bearer YOUR_TOKEN" \
  "http://localhost:8000/api/tasks"
```

### Core Endpoints

#### Health Check
```bash
GET /api/health
```
Returns system health status for all services.

#### Task Management
```bash
# Create a task
POST /tasks
Content-Type: application/json
{
  "task_id": "example-task",
  "description": "Implement user authentication",
  "priority": 5,
  "metadata": {
    "connector_triggers": {
      "review": ["codex"],
      "audit": ["gemini"]
    }
  }
}

# List all tasks
GET /tasks

# Get specific task
GET /tasks/{task_id}
```

#### Forge Runs
```bash
# Trigger a workflow run
POST /forge/runs
Content-Type: application/json
{
  "task_id": "example-task",
  "run_mode": "full"
}

# Get latest run for a task
GET /forge/tasks/{task_id}/runs/latest
```

#### Connector Management
```bash
# List available connectors
GET /connectors

# Execute a connector manually
POST /connectors/{name}/execute
Content-Type: application/json
{
  "action": "code_review",
  "payload": {
    "file_path": "src/main.py",
    "changes": "..."
  }
}

# Get connector run history
GET /connectors/{name}/runs
```

#### Monitoring
```bash
# Get system metrics
GET /metrics

# Stream telemetry data
GET /telemetry/stream
```

### Response Formats

#### Task Response
```json
{
  "task_id": "example-task",
  "description": "Implement user authentication",
  "status": "completed",
  "priority": 5,
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T11:45:00Z",
  "metadata": {
    "connector_triggers": {
      "review": ["codex"],
      "audit": ["gemini"]
    }
  }
}
```

#### Health Response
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

## Workflows & Use Cases

### Use Case 1: Automated Feature Development

**Scenario**: Implement a new user registration feature

**Steps**:
1. Create a task with description "Implement user registration with email validation"
2. Configure connector triggers:
   - `plan`: ["claude"] - Use Claude for planning
   - `implement`: ["codex"] - Use Codex for implementation
   - `review`: ["claude"] - Use Claude for code review
   - `audit`: ["gemini"] - Use Gemini for security audit
3. Trigger the workflow run
4. Monitor progress through the dashboard
5. Review and approve at quality gates
6. Deploy completed feature

### Use Case 2: Code Review and Quality Assurance

**Scenario**: Automated code review for pull requests

**Workflow**:
1. Git webhook triggers Nova Forge when PR is created
2. Codex performs initial code analysis
3. Claude conducts comprehensive review
4. Gemini runs security and compliance audits
5. Generate review report with suggestions
6. Auto-approve or flag for human review

### Use Case 3: Documentation Generation

**Scenario**: Automatically generate and maintain project documentation

**Process**:
1. Scan codebase for changes
2. Gemini analyzes new/modified code
3. Generate updated documentation
4. Claude reviews for clarity and completeness
5. Commit documentation updates to repository

### Use Case 4: Automated Testing

**Scenario**: Generate and run comprehensive test suites

**Steps**:
1. Analyze codebase and identify coverage gaps
2. Codex generates unit tests
3. Claude creates integration tests
4. Gemini develops security test cases
5. Execute test suite and generate reports
6. Update CI/CD pipelines with new tests

## Administration

### User Management

#### Creating Users
```bash
# Through API
POST /auth/users
Content-Type: application/json
{
  "username": "john.doe",
  "email": "john@example.com",
  "password": "secure_password",
  "roles": ["developer"]
}
```

#### Role-Based Access Control (RBAC)
Nova Forge supports multiple roles:
- **Admin**: Full system access
- **Operator**: Task and workflow management
- **Developer**: Create and monitor tasks
- **Viewer**: Read-only access

### Configuration Management

#### Environment Variables
```bash
# Database configuration
FORGE_DATABASE_URL=postgresql://user:pass@localhost/nova_forge

# Redis configuration
FORGE_REDIS_URL=redis://localhost:6379/0

# Authentication
JWT_SECRET_KEY=your-production-secret
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60

# CORS
CORS_ORIGINS=["https://nova-forge.example.com"]

# Rate limiting
RATE_LIMIT_REQUESTS_PER_MINUTE=120
RATE_LIMIT_REQUESTS_PER_HOUR=2000
```

#### Security Settings
- Configure HTTPS in production
- Set up proper CORS origins
- Enable rate limiting
- Configure audit logging
- Set up secret management

### Backup and Recovery

#### Database Backup
```bash
# PostgreSQL backup
pg_dump nova_forge > backup_$(date +%Y%m%d_%H%M%S).sql

# SQLite backup
cp nova_forge.db backup_$(date +%Y%m%d_%H%M%S).db
```

#### LangGraph Checkpoints
```bash
# Backup checkpoint directory
tar -czf checkpoints_backup_$(date +%Y%m%d_%H%M%S).tar.gz checkpoints/
```

### Monitoring and Alerting

#### Health Monitoring
Set up monitoring for:
- API response times
- Database connection health
- Agent connectivity
- Workflow execution rates
- Error rates and patterns

#### Metrics Collection
Nova Forge exposes Prometheus-compatible metrics:
```bash
# Access metrics endpoint
curl http://localhost:8000/metrics
```

## Troubleshooting

### Common Issues

#### Backend Won't Start
**Symptoms**: API server fails to start or crashes immediately

**Solutions**:
1. Check database connectivity
2. Verify all dependencies are installed
3. Check environment variable configuration
4. Review application logs
5. Ensure ports are available

#### Agent Connection Issues
**Symptoms**: Agents appear offline or fail to execute tasks

**Solutions**:
1. Verify agent credentials and configuration
2. Check network connectivity
3. Review agent logs for errors
4. Restart agent services
5. Verify MCP connector configuration

#### UI Loading Problems
**Symptoms**: Frontend fails to load or displays errors

**Solutions**:
1. Check if backend API is running
2. Verify CORS configuration
3. Clear browser cache
4. Check browser console for JavaScript errors
5. Verify Node.js dependencies

#### Task Execution Failures
**Symptoms**: Tasks fail or get stuck in pending state

**Solutions**:
1. Check agent availability
2. Review task configuration
3. Verify connector triggers
4. Check workflow checkpoints
5. Review audit logs

### Debugging Tools

#### API Debugging
```bash
# Check API health
curl http://localhost:8000/api/health

# View detailed task information
curl -H "Authorization: Bearer TOKEN" \
  http://localhost:8000/tasks/TASK_ID

# Stream telemetry data
curl http://localhost:8000/telemetry/stream
```

#### Log Analysis
```bash
# Backend logs
tail -f backend/forge_orchestrator/logs/app.log

# Task execution logs
grep "task_id:TASK_ID" backend/forge_orchestrator/logs/app.log

# Connector logs
grep "connector:" backend/forge_orchestrator/logs/app.log
```

### Performance Optimization

#### Database Optimization
- Add indexes for frequently queried fields
- Implement connection pooling
- Monitor query performance
- Regular maintenance and vacuuming

#### API Performance
- Enable caching for static data
- Implement proper pagination
- Use background tasks for long-running operations
- Monitor response times

#### Agent Performance
- Configure appropriate timeouts
- Implement retry mechanisms
- Monitor agent resource usage
- Load balance across multiple agents

## Advanced Features

### Custom Connector Development

#### Creating a New Connector
1. Implement the `BaseConnector` interface
2. Define connector capabilities and metadata
3. Implement the `execute` method
4. Register the connector with the service
5. Test with sample tasks

```python
from connectors.base import BaseConnector
from connectors.protocols import ConnectorResult

class CustomConnector(BaseConnector):
    def __init__(self):
        super().__init__(
            name="custom-agent",
            capabilities=["code_generation", "review"],
            description="Custom AI agent connector"
        )

    async def execute(self, request: ConnectorRequest) -> ConnectorResult:
        # Implement your agent communication logic
        pass
```

### Policy Engine Integration

#### Defining Custom Policies
Create OPA (Open Policy Agent) policies for governance:

```rego
package nova_forge.approval

default allow = false

allow {
    input.action == "deploy"
    input.user.role == "admin"
}

allow {
    input.action == "create_task"
    input.user.role in ["admin", "developer"]
}
```

### Workflow Customization

#### Custom LangGraph Nodes
```python
from langgraph import Node

class CustomReviewNode(Node):
    def execute(self, context):
        # Custom review logic
        return {"approved": True, "comments": "LGTM"}
```

### Event-Driven Architecture

#### Custom Event Handlers
```python
from forge_orchestrator.events import EventHandler

class CustomEventHandler(EventHandler):
    def handle_task_completed(self, event):
        # Custom logic when tasks complete
        self.send_notification(event.task_id)

    def handle_agent_offline(self, event):
        # Handle agent disconnections
        self.reassign_tasks(event.agent_id)
```

### Integration Patterns

#### CI/CD Integration
```yaml
# GitHub Actions example
name: Nova Forge Integration
on:
  pull_request:
    branches: [main]

jobs:
  nova-forge-review:
    runs-on: ubuntu-latest
    steps:
      - name: Trigger Code Review
        run: |
          curl -X POST "$NOVA_FORGE_URL/tasks" \
            -H "Authorization: Bearer $NOVA_FORGE_TOKEN" \
            -H "Content-Type: application/json" \
            -d '{
              "task_id": "pr-${{ github.event.number }}",
              "description": "Review PR #${{ github.event.number }}",
              "metadata": {
                "pr_url": "${{ github.event.pull_request.html_url }}",
                "connector_triggers": {
                  "review": ["claude", "gemini"]
                }
              }
            }'
```

#### Webhook Integration
```python
@app.post("/webhooks/github")
async def github_webhook(request: Request):
    payload = await request.json()

    if payload["action"] == "opened":
        # Create review task for new PR
        task = create_review_task(payload["pull_request"])
        return {"status": "task_created", "task_id": task.task_id}
```

---

## Support and Resources

### Documentation
- [Architecture Guide](./architecture/NOVA_FORGE_FOUNDATION.md)
- [API Documentation](http://localhost:8000/docs)
- [Development Setup](./development/setup.md)
- [Deployment Guide](./operations/deployment.md)

### Community
- GitHub Issues: https://github.com/kaydenraquel-crypto/Nova-Forge/issues
- Discussions: Ask questions and share ideas
- Contributing: See [CONTRIBUTING.md](../CONTRIBUTING.md)

### Commercial Support
For enterprise support, training, and custom development:
- Email: support@nova-forge.com
- Slack: #nova-forge-support

---

*Last Updated: January 2024*
*Version: 1.0.0*