# Open Policy Agent (OPA) Architecture Documentation

## Overview

Nova Forge integrates Open Policy Agent (OPA) to provide a flexible, declarative policy engine for authorization, compliance, and governance. This document describes the architecture, implementation, and usage patterns for policy-driven control across the platform.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Nova Forge Application                     │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                     Policy Engine Layer                   │    │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐              │    │
│  │  │   RBAC   │  │  Policy  │  │  Policy  │              │    │
│  │  │  Manager │  │  Engine  │  │  Cache   │              │    │
│  │  └──────────┘  └──────────┘  └──────────┘              │    │
│  └─────────────────────────────────────────────────────────┘    │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                  OPA Integration Layer                    │    │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐              │    │
│  │  │   OPA    │  │  Policy  │  │ Decision │              │    │
│  │  │  Client  │  │  Loader  │  │  Logger  │              │    │
│  │  └──────────┘  └──────────┘  └──────────┘              │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Open Policy Agent                            │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                     Rego Policy Engine                    │    │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐              │    │
│  │  │ Policies │  │   Data   │  │ Decision │              │    │
│  │  │  (.rego) │  │   Store  │  │  Logger  │              │    │
│  │  └──────────┘  └──────────┘  └──────────┘              │    │
│  └─────────────────────────────────────────────────────────┘    │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                    Management APIs                        │    │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐              │    │
│  │  │ Policy   │  │   Data   │  │  Health  │              │    │
│  │  │   API    │  │   API    │  │   API    │              │    │
│  │  └──────────┘  └──────────┘  └──────────┘              │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

## Core Components

### 1. OPA Client (`opa_integration.py`)

The OPA client provides the interface for policy evaluation:

```python
from backend.forge_orchestrator.policies.opa_integration import (
    OPAClient,
    PolicyDecision,
    PolicyInput
)

# Initialize client
client = OPAClient(
    opa_url="http://localhost:8181",
    cache_ttl=300,
    redis_url="redis://localhost:6379"
)

# Evaluate policy
decision = await client.evaluate_policy(
    "nova_forge/authz/allow",
    PolicyInput(
        resource="tasks/create",
        action="create",
        subject={"id": user_id, "role": "operator"}
    )
)
```

**Key Features:**
- Async/await support for non-blocking operations
- Decision caching with Redis
- Retry logic with exponential backoff
- Health checking and circuit breaking
- Batch evaluation support

### 2. Policy Engine (`policy_engine.py`)

The policy engine manages policy evaluation and local rules:

```python
from backend.forge_orchestrator.policies.policy_engine import (
    PolicyEngine,
    PolicyRule,
    PolicySet,
    PolicyEffect
)

# Create engine
engine = PolicyEngine()

# Add policy set
policy_set = PolicySet(
    id="security_policies",
    name="Security Policies",
    version="1.0.0"
)

policy_set.add_rule(PolicyRule(
    id="deny_prod_delete",
    name="Deny Production Deletes",
    effect=PolicyEffect.DENY,
    resource_pattern="production/*",
    actions=["delete"],
    conditions={"environment": "production"}
))

await engine.add_policy_set(policy_set)

# Evaluate
decision = await engine.evaluate(
    resource="production/database",
    action="delete",
    subject={"id": user_id, "role": "admin"},
    context=PolicyContext(environment="production")
)
```

**Features:**
- Local rule evaluation for performance
- Policy sets for organization
- Custom evaluators
- Decision caching
- Audit logging

### 3. RBAC Manager (`rbac.py`)

Role-Based Access Control implementation:

```python
from backend.forge_orchestrator.policies.rbac import (
    RBACManager,
    Role,
    Permission,
    User
)

# Initialize RBAC
rbac = RBACManager()

# Create user
user = User(
    id="user123",
    username="john_doe",
    email="john@example.com",
    roles={Role.DEVELOPER}
)

# Check permission
can_create = await rbac.check_permission(
    user,
    Permission.TASK_CREATE,
    resource="tasks/new-task"
)

# Decorators for FastAPI
@require_role(Role.ADMIN, Role.OPERATOR)
async def admin_endpoint(request):
    # Only admins and operators can access
    pass

@require_permission(Permission.TASK_CREATE)
async def create_task(request):
    # Requires task creation permission
    pass
```

**Features:**
- Hierarchical roles with inheritance
- Fine-grained permissions
- Resource-based policies
- Custom permission grants
- Role and permission decorators

### 4. Rego Policies (`policies.rego`)

The Rego policy file defines authorization rules:

```rego
package nova_forge.authz

# Default deny
default allow := false

# Allow super admins everything
allow if {
    input.subject.role == "super_admin"
}

# Role-based permissions
allow if {
    role_has_permission[input.subject.role][input.action]
    resource_matches
}

# Resource-specific rules
allow if {
    input.resource == "tasks/create"
    input.subject.role in ["operator", "admin"]
    valid_task_creation
}
```

## Policy Evaluation Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Policy Engine
    participant O as OPA Client
    participant S as OPA Server
    participant R as Redis Cache

    C->>P: evaluate(resource, action, subject)
    P->>P: Check local rules
    alt Local rule found
        P-->>C: PolicyDecision
    else No local rule
        P->>O: evaluate_policy()
        O->>R: Check cache
        alt Cache hit
            R-->>O: Cached decision
            O-->>P: PolicyDecision
        else Cache miss
            O->>S: POST /v1/data/nova_forge/authz/allow
            S->>S: Evaluate Rego
            S-->>O: Decision
            O->>R: Cache decision
            O-->>P: PolicyDecision
        end
        P-->>C: PolicyDecision
    end
```

## Usage Patterns

### 1. API Endpoint Protection

```python
from fastapi import FastAPI, Request, Depends
from backend.forge_orchestrator.policies.opa_integration import OPADecorator

app = FastAPI()
opa_decorator = OPADecorator(opa_client)

@app.post("/tasks")
@opa_decorator.require_permission(
    resource="tasks",
    action="create"
)
async def create_task(request: Request):
    # Automatically checks permission before execution
    return {"status": "created"}
```

### 2. Conditional Policy Evaluation

```python
# Time-based access
decision = await engine.evaluate(
    resource="sensitive/data",
    action="read",
    subject=user_dict,
    context=PolicyContext(
        valid_from="2024-01-01T00:00:00Z",
        valid_until="2024-12-31T23:59:59Z"
    )
)

# Environment-specific
decision = await engine.evaluate(
    resource="deployment/trigger",
    action="execute",
    subject=user_dict,
    context=PolicyContext(environment="production"),
    attributes={"require_approval": True}
)
```

### 3. Batch Authorization

```python
# Check multiple permissions at once
requests = [
    {"resource": "tasks/1", "action": "read", "subject": user_dict},
    {"resource": "tasks/2", "action": "update", "subject": user_dict},
    {"resource": "tasks/3", "action": "delete", "subject": user_dict}
]

decisions = await engine.evaluate_batch(requests)

allowed_tasks = [
    req["resource"] for req, dec in zip(requests, decisions)
    if dec.allow
]
```

### 4. Dynamic Policy Loading

```python
# Load policy from file
with open("custom_policy.rego", "r") as f:
    policy_content = f.read()

await opa_client.load_policy("custom_policy", policy_content)

# Load data for policy evaluation
user_data = {
    "users": {
        "user123": {"role": "admin", "department": "engineering"}
    }
}

await opa_client.load_data("users", user_data)
```

## Role Hierarchy

```
super_admin (all permissions)
    │
    ├── admin (all except system config)
    │   │
    │   ├── operator (create, update, execute)
    │   │   │
    │   │   ├── developer (read, execute)
    │   │   │   │
    │   │   │   └── viewer (read only)
    │   │   │       │
    │   │   │       └── user (basic access)
```

## Permission Matrix

| Resource | Action | User | Viewer | Developer | Operator | Admin | Super Admin |
|----------|--------|------|--------|-----------|----------|-------|-------------|
| Tasks | Create | ❌ | ❌ | ❌ | ✅ | ✅ | ✅ |
| Tasks | Read | ✅* | ✅ | ✅ | ✅ | ✅ | ✅ |
| Tasks | Update | ❌ | ❌ | ❌ | ✅ | ✅ | ✅ |
| Tasks | Delete | ❌ | ❌ | ❌ | ❌ | ✅ | ✅ |
| Tasks | Execute | ❌ | ❌ | ✅ | ✅ | ✅ | ✅ |
| Agents | Create | ❌ | ❌ | ❌ | ❌ | ✅ | ✅ |
| Agents | Execute | ❌ | ❌ | ✅ | ✅ | ✅ | ✅ |
| System | Config | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ |

*Own resources only

## Security Features

### 1. Decision Caching

```python
# Configure caching
client = OPAClient(
    cache_ttl=300,  # 5 minutes
    redis_url="redis://localhost:6379"
)

# Decisions are automatically cached
decision1 = await client.evaluate_policy(...)  # Cache miss
decision2 = await client.evaluate_policy(...)  # Cache hit
```

### 2. Audit Logging

```python
# Enable audit logging
engine = PolicyEngine(audit_log=True)

# All decisions are logged with:
# - Decision ID
# - Request context
# - Allow/Deny result
# - Reasons and violations
# - Timestamp
```

### 3. Rate Limiting

```rego
# Define rate limits per role
rate_limit := 60 if { input.subject.role == "user" }
rate_limit := 300 if { input.subject.role == "developer" }
rate_limit := 1000 if { input.subject.role == "operator" }
```

### 4. MFA Requirements

```rego
# Require MFA for sensitive operations
mfa_required if {
    input.context.environment == "production"
    input.action in ["delete", "modify"]
    input.resource in critical_resources
}
```

## Integration with Nova Forge

### 1. FastAPI Middleware

```python
from backend.forge_orchestrator.policies.middleware import PolicyMiddleware

app = FastAPI()
app.add_middleware(
    PolicyMiddleware,
    policy_engine=engine,
    exclude_paths=["/health", "/docs"]
)
```

### 2. Task Orchestration

```python
# Check before task execution
async def execute_task(task_id: str, user: User):
    decision = await engine.evaluate(
        resource=f"tasks/{task_id}",
        action="execute",
        subject=user.__dict__
    )

    if not decision.allow:
        raise PermissionError(decision.reasons)

    # Execute task...
```

### 3. Agent Connectors

```python
# Validate agent execution permissions
async def execute_agent(agent_type: str, user: User):
    decision = await engine.evaluate(
        resource=f"agents/{agent_type}",
        action="execute",
        subject=user.__dict__,
        attributes={"agent_type": agent_type}
    )

    if decision.allow:
        # Start agent execution...
        pass
```

## Deployment

### 1. OPA Server Setup

```yaml
# docker-compose.yml
services:
  opa:
    image: openpolicyagent/opa:latest
    ports:
      - "8181:8181"
    command:
      - "run"
      - "--server"
      - "--log-level=info"
      - "--config-file=/config/config.yaml"
    volumes:
      - ./policies:/policies
      - ./config:/config
```

### 2. Configuration

```yaml
# config/config.yaml
services:
  nova_forge:
    url: http://nova-forge:8000

bundles:
  nova_forge:
    resource: "/policies"
    persist: true
    polling:
      min_delay_seconds: 10
      max_delay_seconds: 20

decision_logs:
  console: true
  reporting:
    min_delay_seconds: 5
    max_delay_seconds: 10
```

### 3. Environment Variables

```env
# OPA Configuration
OPA_URL=http://localhost:8181
OPA_CACHE_TTL=300
OPA_REDIS_URL=redis://localhost:6379

# Policy Engine
POLICY_CACHE_ENABLED=true
POLICY_AUDIT_LOG=true
POLICY_DEFAULT_DENY=true
```

## Monitoring

### 1. Metrics

- **Decision Latency**: Time to evaluate policies
- **Cache Hit Rate**: Percentage of cached decisions
- **Policy Violations**: Count of denied requests
- **Error Rate**: Failed policy evaluations

### 2. Health Checks

```python
# Check OPA health
@app.get("/health/opa")
async def check_opa_health():
    healthy = await opa_client.health_check()
    return {"status": "healthy" if healthy else "unhealthy"}
```

### 3. Decision Logs

```json
{
  "decision_id": "123e4567-e89b-12d3-a456-426614174000",
  "timestamp": "2024-01-01T00:00:00Z",
  "request": {
    "resource": "tasks/create",
    "action": "create",
    "subject": {"id": "user123", "role": "developer"}
  },
  "decision": {
    "allow": false,
    "reasons": ["Insufficient permissions"],
    "violations": ["Role developer cannot create tasks"]
  }
}
```

## Best Practices

### 1. Policy Design

- **Default Deny**: Start with deny-all, explicitly allow
- **Least Privilege**: Grant minimum required permissions
- **Separation of Concerns**: Separate business logic from authorization
- **Versioning**: Version your policies for rollback capability

### 2. Performance

- **Cache Decisions**: Use Redis caching for frequently evaluated policies
- **Local Rules**: Use local policy engine for simple rules
- **Batch Evaluation**: Evaluate multiple resources together
- **Async Operations**: Use async/await for non-blocking evaluation

### 3. Security

- **Audit Everything**: Log all policy decisions
- **Regular Reviews**: Periodically review and update policies
- **Test Policies**: Unit test your Rego policies
- **Monitor Violations**: Alert on unusual violation patterns

### 4. Development

```bash
# Test policies locally
opa test policies/

# Run OPA in development
opa run --server --watch policies/

# Debug policy evaluation
opa eval -d policies/ -i input.json "data.nova_forge.authz.allow"
```

## Troubleshooting

### Common Issues

1. **Policy Not Found**
   ```python
   # Check loaded policies
   policies = await opa_client.list_policies()
   ```

2. **Unexpected Deny**
   ```python
   # Get detailed decision with reasons
   decision = await engine.evaluate(...)
   print(decision.reasons)
   print(decision.violations)
   ```

3. **Performance Issues**
   ```python
   # Enable caching
   engine = PolicyEngine(cache_decisions=True)

   # Use local rules for simple checks
   engine.add_policy_set(local_rules)
   ```

4. **Cache Invalidation**
   ```python
   # Clear cache on policy update
   await opa_client.redis_client.flushdb()
   ```

## Migration Guide

### From Static Permissions

```python
# Before: Hard-coded checks
if user.role == "admin":
    allow_delete()

# After: Policy-driven
decision = await engine.evaluate(
    resource="resource",
    action="delete",
    subject=user.__dict__
)
if decision.allow:
    allow_delete()
```

### From Database RBAC

```python
# Before: Database queries
perms = db.query(UserPermissions).filter_by(user_id=user.id)

# After: RBAC Manager
perms = rbac.get_user_permissions(user)
```

## Conclusion

The OPA integration provides Nova Forge with a powerful, flexible authorization system that:

- **Decouples** authorization logic from application code
- **Centralizes** policy management
- **Enables** fine-grained access control
- **Supports** complex authorization scenarios
- **Provides** comprehensive audit trails
- **Scales** with caching and optimization

Use this system to enforce security policies, ensure compliance, and manage access control across the Nova Forge platform.