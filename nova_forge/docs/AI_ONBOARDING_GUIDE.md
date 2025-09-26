# Nova Forge AI Assistant Onboarding Guide

> **For AI Assistants**: This document provides comprehensive context about Nova Forge for any AI working on this project. Read this completely before making any code changes.

## 🎯 Project Mission & Context

### What Nova Forge Is
Nova Forge is a **production-grade AI orchestration platform** that coordinates multiple AI CLI tools (Claude CLI, Codex CLI, Gemini CLI, Cursor CLI) to automate complex software development workflows. This is **NOT a demo, simulation, or proof-of-concept** - it's an enterprise system designed for real-world deployment.

### Core Value Proposition
Instead of manually managing different AI tools, Nova Forge orchestrates them as a coordinated team:
- **Planner Agent** (Claude): Analyzes requirements and creates execution plans
- **Builder Agent** (Claude/Codex): Implements code based on plans
- **Reviewer Agent** (Gemini): Reviews code quality and functionality
- **Auditor Agent** (Gemini): Performs security and compliance auditing

## 🏗️ Architecture Overview

### Technology Stack
```
Frontend: Next.js 14 + React 18 + Radix UI + TanStack Query
Backend: FastAPI + Python 3.11+ + SQLModel + Redis
Database: PostgreSQL/SQLite + Redis for caching/sessions
AI Integration: Real CLI execution via ProductionAgentOrchestrator
Observability: OpenTelemetry + Jaeger + Prometheus
Authentication: JWT with FastAPI-Users
Security: Sandboxed execution, rate limiting, SOC2-aligned
```

### Key Components & Files

#### **Backend Core (`backend/forge_orchestrator/forge_orchestrator/`)**
- `app.py` - Main FastAPI application (⚠️ currently being refactored)
- `app_unified.py` - New unified application implementation
- `app_production.py` - Production-specific application variant
- `config.py` - Environment-based configuration system
- `config_yaml.py` - YAML-based configuration system (newer)

#### **AI Integration (`backend/forge_orchestrator/forge_orchestrator/services/`)**
- `production_agent_orchestrator.py` - **CORE** Real CLI execution system
- `connector_migration.py` - Migration layer for connector compatibility
- `simple_workflow_engine.py` - Simplified workflow engine

#### **Authentication System (`backend/forge_orchestrator/forge_orchestrator/auth/`)**
- `fastapi_users_implementation.py` - Modern FastAPI-Users integration
- `middleware.py` - Authentication middleware (complex, being simplified)
- `jwt_handler.py` - JWT token management

#### **API Layer (`backend/forge_orchestrator/forge_orchestrator/api/`)**
- `routes.py` - Core API endpoints
- `direct_cli_routes.py` - **IMPORTANT** Direct CLI execution endpoints
- `monitoring_router.py` - Monitoring and observability endpoints
- `langgraph_routes.py` - LangGraph workflow status endpoints

#### **Observability (`backend/forge_orchestrator/observability/`)**
- `instrumentation.py` - OpenTelemetry setup
- `observability_integration.py` - Nova Forge specific observability

#### **Frontend (`ui/src/`)**
- `app/` - Next.js 14 app router pages
- `components/` - React components with Radix UI
- `lib/` - Utilities and API clients

### **Connector Architecture**

**Current State**: Nova Forge has **two connector systems** (this is intentional during transition):

1. **Legacy MCP Connectors** (`connectors/mcp/`):
   - Complex Model Context Protocol implementation
   - Being phased out in favor of simpler approach

2. **Production Agent Orchestrator** (`backend/forge_orchestrator/forge_orchestrator/services/production_agent_orchestrator.py`):
   - **PREFERRED** Direct CLI execution system
   - Real subprocess execution with security controls
   - OpenTelemetry instrumentation
   - Production-ready with proper error handling

## 🔧 Development Patterns & Standards

### **CRITICAL RULES - NEVER VIOLATE**

1. **NO SIMULATION CODE**: All implementations must be production-ready with real CLI execution
2. **NO MOCKS/PLACEHOLDERS**: Use real data sources and functional integrations
3. **NO TODO COMMENTS**: Complete implementations only
4. **SECURITY FIRST**: All CLI execution must be sandboxed and validated
5. **ENTERPRISE PATTERNS**: Follow production software patterns, not prototype code

### **Code Quality Standards**

#### **Python Backend**
```python
# GOOD - Production pattern
async def execute_ai_agent(agent_name: str, task: str) -> AgentResult:
    """Execute AI agent with proper error handling and observability."""
    with trace.get_tracer(__name__).start_as_current_span("agent_execution") as span:
        span.set_attribute("agent.name", agent_name)

        try:
            orchestrator = ProductionAgentOrchestrator()
            result = await orchestrator.execute_agent(agent_name, task)
            span.set_attribute("execution.status", "success")
            return result
        except Exception as e:
            span.set_attribute("execution.status", "failed")
            span.record_exception(e)
            logger.error(f"Agent execution failed: {e}", exc_info=True)
            raise

# BAD - Simulation pattern (DO NOT USE)
def execute_ai_agent_mock(agent_name: str, task: str) -> str:
    # TODO: Replace with real implementation
    return f"Simulated response from {agent_name}"
```

#### **TypeScript Frontend**
```typescript
// GOOD - Production pattern with proper typing
interface AgentExecutionRequest {
  agent_name: string;
  task_description: string;
  working_directory: string;
}

const executeAgent = async (request: AgentExecutionRequest): Promise<AgentResult> => {
  const response = await apiClient.post('/api/direct-cli/execute', request);
  return response.data;
};

// BAD - Loose typing and mock data
const executeAgentMock = (task: any) => {
  return { status: "success", data: "mock response" };
};
```

### **Error Handling Patterns**

```python
# REQUIRED pattern for all CLI operations
async def safe_cli_execution(command: List[str], working_dir: str) -> CLIResult:
    """Execute CLI command with comprehensive error handling."""
    try:
        # Input validation
        if not command or not working_dir:
            raise ValueError("Command and working directory are required")

        # Security validation
        validate_command_safety(command)
        validate_directory_access(working_dir)

        # Execute with timeout and resource limits
        result = await asyncio.wait_for(
            asyncio.create_subprocess_exec(
                *command,
                cwd=working_dir,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            ),
            timeout=300  # 5 minute timeout
        )

        stdout, stderr = await result.communicate()

        return CLIResult(
            success=result.returncode == 0,
            stdout=stdout.decode(),
            stderr=stderr.decode(),
            return_code=result.returncode
        )

    except asyncio.TimeoutError:
        logger.error(f"CLI command timed out: {command}")
        raise CLITimeoutError("Command execution timed out")
    except Exception as e:
        logger.error(f"CLI execution failed: {e}", exc_info=True)
        raise CLIExecutionError(f"Command failed: {e}")
```

## 🔄 Current Architecture Transition

### **What's Happening Now**
Nova Forge is transitioning from a complex, over-engineered system to a simplified, production-ready platform:

**FROM (Legacy)**:
- Dual connector systems (MCP + Interactive)
- Complex authentication middleware
- LangGraph dependency complexity
- 50+ environment variables
- Simulation/mock code

**TO (Target)**:
- Single ProductionAgentOrchestrator
- Simplified FastAPI-Users authentication
- Optional LangGraph with fallbacks
- YAML-based configuration
- Real CLI execution only

### **Files Being Migrated**

#### **Main Application**
- `app.py` - Legacy application (being replaced)
- `app_unified.py` - **NEW** unified application (use this for new features)
- `app_production.py` - Production variant

#### **Configuration**
- `config.py` - Legacy environment variable system
- `config_yaml.py` - **NEW** YAML-based configuration (preferred)

#### **Connectors**
- `connector_service.py` - Legacy dual connector system
- `production_agent_orchestrator.py` - **NEW** production system (use this)

### **Current Working Systems**
These systems are production-ready and should be used:

1. ✅ **ProductionAgentOrchestrator** - Real CLI execution
2. ✅ **OpenTelemetry Integration** - Enterprise observability
3. ✅ **Direct CLI Routes** - `/api/direct-cli/execute` endpoint
4. ✅ **YAML Configuration** - `config_yaml.py`
5. ✅ **FastAPI-Users Auth** - Modern authentication
6. ✅ **Next.js Dashboard** - Production UI

### **Systems Being Phased Out**
Avoid using these unless specifically maintaining legacy code:

1. ❌ **MCP Connectors** - Being replaced by ProductionAgentOrchestrator
2. ❌ **Complex Auth Middleware** - Being replaced by FastAPI-Users
3. ❌ **Environment Variable Config** - Being replaced by YAML
4. ❌ **Simulation Code** - Being eliminated entirely

## 📋 Common Development Tasks

### **Adding New AI CLI Integration**

```python
# 1. Add to ProductionAgentOrchestrator
class ProductionAgentOrchestrator:
    def __init__(self):
        self.agents = {
            "claude": CLIAgent("claude", ["claude", "--dangerously-skip-permissions"]),
            "gemini": CLIAgent("gemini", ["gemini", "--stream"]),
            "your_new_agent": CLIAgent("your_new_agent", ["your-cli", "args"])  # Add here
        }

# 2. Add to YAML configuration
# nova_forge_config.yml
connectors:
  your_new_agent:
    command: "your-cli --args"
    enabled: true
    timeout: 300
    capabilities: ["build", "review"]

# 3. Add API endpoint in direct_cli_routes.py
@router.post("/execute")
async def execute_cli(request: DirectCLIRequest):
    # Validate agent_name includes your new agent
    valid_agents = ["claude", "gemini", "your_new_agent"]
    if request.cli_tool not in valid_agents:
        raise HTTPException(status_code=400, detail="Invalid CLI tool")
```

### **Adding New API Endpoints**

```python
# Follow this pattern in api/routes.py or create new router
from fastapi import APIRouter, Depends, HTTPException
from ..auth.middleware import get_current_active_user

router = APIRouter(prefix="/api/your-feature", tags=["your-feature"])

@router.post("/action")
async def perform_action(
    request: YourRequest,
    current_user = Depends(get_current_active_user)  # Always require auth
):
    """Perform action with proper authentication and error handling."""
    try:
        # Validate input
        if not request.is_valid():
            raise HTTPException(status_code=400, detail="Invalid request")

        # Execute with observability
        with trace.get_tracer(__name__).start_as_current_span("your_action"):
            result = await your_service.perform_action(request)

        return YourResponse(
            status="success",
            data=result,
            timestamp=datetime.utcnow()
        )

    except Exception as e:
        logger.error(f"Action failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
```

### **Adding Frontend Components**

```typescript
// Follow this pattern in ui/src/components/
import { useQuery } from '@tanstack/react-query';
import { apiClient } from '@/lib/api';

interface YourComponentProps {
  // Always type your props
}

export function YourComponent({ }: YourComponentProps) {
  // Use TanStack Query for server state
  const { data, isLoading, error } = useQuery({
    queryKey: ['your-data'],
    queryFn: () => apiClient.get('/api/your-endpoint'),
  });

  if (isLoading) return <LoadingSpinner />;
  if (error) return <ErrorDisplay error={error} />;

  return (
    <div className="space-y-4">
      {/* Use Radix UI components */}
      {/* Follow existing design patterns */}
    </div>
  );
}
```

## 🚨 Common Pitfalls & How to Avoid Them

### **1. Using Legacy Systems**
❌ **DON'T**: Import from `connector_service.py` or use MCP connectors
✅ **DO**: Use `ProductionAgentOrchestrator` for all AI CLI operations

### **2. Adding Simulation Code**
❌ **DON'T**: Create mock responses or placeholder implementations
✅ **DO**: Implement real functionality with proper error handling

### **3. Complex Configuration**
❌ **DON'T**: Add more environment variables to `config.py`
✅ **DO**: Use YAML configuration in `config_yaml.py`

### **4. Ignoring Security**
❌ **DON'T**: Execute CLI commands without validation
✅ **DO**: Use sandboxed execution with input validation

### **5. Missing Observability**
❌ **DON'T**: Skip tracing and metrics for new features
✅ **DO**: Add OpenTelemetry spans and metrics

## 🔍 Testing Patterns

### **Backend Testing**
```python
# pytest tests should test real functionality
async def test_agent_execution():
    orchestrator = ProductionAgentOrchestrator()

    # Test with real CLI if available, skip if not
    try:
        result = await orchestrator.execute_agent("claude", "Hello world")
        assert result.success
        assert result.output is not None
    except CLINotAvailableError:
        pytest.skip("Claude CLI not available in test environment")

# Integration tests should use real services
async def test_api_endpoint_integration():
    async with TestClient(app) as client:
        # Test with real authentication
        token = await authenticate_test_user(client)

        response = await client.post(
            "/api/direct-cli/execute",
            headers={"Authorization": f"Bearer {token}"},
            json={"cli_tool": "claude", "task_description": "test"}
        )

        assert response.status_code in [200, 202]  # Success or accepted
```

### **Frontend Testing**
```typescript
// Use React Testing Library with real API integration
import { render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';

test('component handles real API responses', async () => {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } }
  });

  render(
    <QueryClientProvider client={queryClient}>
      <YourComponent />
    </QueryClientProvider>
  );

  // Wait for real API call to complete
  await waitFor(() => {
    expect(screen.getByText('Expected Content')).toBeInTheDocument();
  });
});
```

## 📊 Monitoring & Debugging

### **Observability Access**
- **Jaeger UI**: http://localhost:16686 (distributed tracing)
- **API Docs**: http://localhost:8000/docs (FastAPI Swagger)
- **Frontend**: http://localhost:3000 (Next.js dashboard)

### **Key Metrics to Monitor**
```python
# These metrics are automatically collected:
- agent_execution_duration_seconds
- agent_execution_status (success/failed)
- cli_command_execution_count
- authentication_attempts
- api_request_duration
- websocket_connections

# Add custom metrics like this:
from opentelemetry import metrics

meter = metrics.get_meter(__name__)
your_counter = meter.create_counter("your_metric_total")

def your_function():
    your_counter.add(1, {"status": "success"})
```

### **Debugging Commands**
```bash
# Backend debugging
cd backend/forge_orchestrator
uvicorn forge_orchestrator.app:app --reload --log-level debug

# Check health
curl http://localhost:8000/health

# Test authentication
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123"}'

# Test CLI execution
curl -X POST http://localhost:8000/api/direct-cli/execute \
  -H "Content-Type: application/json" \
  -d '{"cli_tool": "claude", "task_description": "Hello world"}'
```

## 🎯 Current Focus Areas

### **Immediate Priorities**
1. **Complete Migration**: Finish transitioning from legacy to unified systems
2. **Authentication Stability**: Resolve middleware issues and complete FastAPI-Users integration
3. **Real CLI Integration**: Ensure all AI CLI tools work without simulation
4. **Production Readiness**: Complete security, monitoring, and deployment preparations

### **Areas Needing Attention**
1. **LangGraph Simplification**: Reduce dependency complexity
2. **Configuration Consolidation**: Complete migration to YAML-based config
3. **Performance Optimization**: Improve response times and resource usage
4. **Documentation**: Keep technical documentation current with rapid changes

### **What's Working Well**
1. **ProductionAgentOrchestrator**: Stable, production-ready CLI execution
2. **OpenTelemetry Integration**: Comprehensive observability
3. **Next.js Dashboard**: Modern, responsive UI
4. **Direct CLI Routes**: Real-time AI CLI execution

## 💡 When Working on Nova Forge

### **Before Making Changes**
1. Understand which system you're working with (legacy vs. new)
2. Check if similar functionality already exists
3. Follow established patterns and don't introduce new ones without discussion
4. Ensure changes work with both development and production configurations

### **During Development**
1. Test with real AI CLI tools when possible
2. Add comprehensive error handling and logging
3. Include OpenTelemetry instrumentation
4. Follow security-first principles
5. Update relevant documentation

### **After Implementation**
1. Test with both in-memory and Redis backends
2. Verify authentication works correctly
3. Check observability data in Jaeger
4. Ensure changes work in production configuration
5. Run integration tests

Remember: Nova Forge is a production system designed for real-world deployment. Every change should reflect enterprise software quality and production readiness.