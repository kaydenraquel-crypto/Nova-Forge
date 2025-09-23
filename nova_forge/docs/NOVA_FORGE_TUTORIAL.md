# Nova Forge: Step-by-Step Tutorial

Welcome to Nova Forge! This tutorial will guide you through using the AI orchestration platform with practical examples and hands-on exercises.

## Table of Contents
1. [Tutorial Setup](#tutorial-setup)
2. [Your First Task](#your-first-task)
3. [Working with Agents](#working-with-agents)
4. [Creating Workflows](#creating-workflows)
5. [Quality Gates Tutorial](#quality-gates-tutorial)
6. [Advanced Scenarios](#advanced-scenarios)

## Tutorial Setup

### Prerequisites Check
Before we begin, ensure you have Nova Forge running:

1. **Backend Status Check**
   ```bash
   curl http://localhost:8000/api/health
   ```
   Expected response:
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

2. **Frontend Access**
   - Open your browser to http://localhost:3001
   - You should see the Nova Forge dashboard

3. **Authentication Setup**
   For API access, you'll need an authentication token. For this tutorial, we'll use the UI primarily, but here's how to get a token for API calls:

   ```bash
   # Login to get token (replace with actual credentials)
   curl -X POST "http://localhost:8000/auth/token" \
     -H "Content-Type: application/x-www-form-urlencoded" \
     -d "username=admin&password=admin123"
   ```

### Tutorial Environment
We'll create a sample project scenario: **Building a User Authentication System**

This tutorial assumes you want to:
- Implement user registration and login
- Add password security features
- Create comprehensive tests
- Generate documentation
- Ensure security compliance

## Your First Task

### Exercise 1: Creating a Simple Task

Let's start by creating your first task through the Nova Forge UI.

#### Step 1: Access the Task Creation Interface
1. Open Nova Forge UI at http://localhost:3001
2. Click the **"Create Task"** button in the sidebar
3. You'll see the task creation form

#### Step 2: Define Your First Task
Fill in the following details:

- **Task ID**: `auth-system-setup`
- **Description**: `Set up basic user authentication system with registration and login`
- **Priority**: `7` (high priority)
- **Metadata**:
  ```json
  {
    "connector_triggers": {
      "plan": ["claude"],
      "implement": ["codex"],
      "review": ["claude"],
      "audit": ["gemini"]
    },
    "requirements": [
      "JWT token authentication",
      "Password hashing",
      "Email validation",
      "Rate limiting"
    ]
  }
  ```

#### Step 3: Submit the Task
1. Click **"Create Task"**
2. You should see a confirmation message
3. Navigate to the **Tasks** section to see your new task

#### Step 4: Monitor Task Creation
1. In the Tasks view, find your `auth-system-setup` task
2. Click on it to see details
3. Note the status should be `pending` initially

### Exercise 2: Creating Tasks via API

Now let's create a task using the API to understand the programmatic interface.

#### Step 1: Prepare the API Call
```bash
# First, get an authentication token (if you haven't already)
TOKEN=$(curl -s -X POST "http://localhost:8000/auth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin&password=admin123" | jq -r '.access_token')
```

#### Step 2: Create a Database Schema Task
```bash
curl -X POST "http://localhost:8000/tasks" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "auth-database-schema",
    "description": "Design and implement database schema for user authentication",
    "priority": 6,
    "metadata": {
      "connector_triggers": {
        "plan": ["claude"],
        "implement": ["codex"],
        "review": ["gemini"]
      },
      "database_type": "postgresql",
      "tables_needed": ["users", "sessions", "roles"],
      "security_requirements": ["encrypted_passwords", "audit_logs"]
    }
  }'
```

#### Step 3: Verify Task Creation
```bash
# List all tasks to see both tasks
curl -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/tasks"
```

You should see both tasks in the response.

## Working with Agents

### Exercise 3: Understanding Agent Capabilities

#### Step 1: Explore Available Agents
1. Navigate to the **Agents** section in the UI
2. You'll see the list of available AI agents and their status
3. Each agent has specific capabilities:
   - **Codex**: Fast coding, algorithms, quick implementations
   - **Claude**: Planning, integration, complex reasoning
   - **Gemini**: Auditing, documentation, quality assurance

#### Step 2: View Agent Details
1. Click on an agent to see its detailed information
2. Check the agent's current workload and performance metrics
3. Review the agent's specialization and capabilities

#### Step 3: Agent Assignment Strategy
Based on the task type, Nova Forge automatically assigns appropriate agents:

- **Planning Phase**: Claude (best for breaking down complex requirements)
- **Implementation Phase**: Codex (fastest for code generation)
- **Review Phase**: Claude (thorough code review capabilities)
- **Audit Phase**: Gemini (security and compliance expertise)

### Exercise 4: Manual Agent Execution

Sometimes you want to test an agent directly. Let's try manual execution.

#### Step 1: Execute a Connector Manually
```bash
# Test Codex connector with a simple task
curl -X POST "http://localhost:8000/connectors/codex/execute" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "action": "generate_code",
    "payload": {
      "description": "Create a simple password hashing function in Python",
      "language": "python",
      "requirements": ["use bcrypt", "include salt"]
    }
  }'
```

#### Step 2: Check Execution Results
The response will show the connector's output, including generated code and any recommendations.

#### Step 3: View Connector Run History
```bash
# Check recent runs for the codex connector
curl -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/connectors/codex/runs"
```

## Creating Workflows

### Exercise 5: Your First Workflow

Now let's create a complete workflow that orchestrates multiple agents.

#### Step 1: Navigate to LangGraph
1. Go to the **LangGraph** section in the UI
2. Click **"Create New Workflow"**
3. You'll see the visual workflow designer

#### Step 2: Design the Authentication Workflow
Create a workflow with these steps:

1. **Planner Node** (Claude)
   - Input: Task requirements
   - Output: Detailed implementation plan
   - Next: Builder Node

2. **Builder Node** (Codex)
   - Input: Implementation plan
   - Output: Code implementation
   - Next: Reviewer Node

3. **Reviewer Node** (Claude)
   - Input: Generated code
   - Output: Review feedback and improvements
   - Next: Auditor Node or Build Node (if changes needed)

4. **Auditor Node** (Gemini)
   - Input: Reviewed code
   - Output: Security and compliance report
   - Next: Completion or Quality Gate

#### Step 3: Configure Workflow Triggers
Set up the workflow to trigger automatically when tasks with specific metadata are created:

```json
{
  "workflow_triggers": {
    "task_types": ["authentication", "security"],
    "priority_threshold": 5
  }
}
```

#### Step 4: Test the Workflow
1. Save your workflow
2. Create a new task that matches the trigger criteria
3. Watch the workflow execute in real-time

### Exercise 6: Workflow with Checkpoints

Learn how Nova Forge's checkpoint system works for workflow recovery.

#### Step 1: Create a Long-Running Task
```bash
curl -X POST "http://localhost:8000/tasks" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "auth-complete-implementation",
    "description": "Complete authentication system with frontend, backend, and tests",
    "priority": 8,
    "metadata": {
      "connector_triggers": {
        "plan": ["claude"],
        "implement_backend": ["codex"],
        "implement_frontend": ["cursor"],
        "test": ["codex"],
        "review": ["claude"],
        "audit": ["gemini"]
      },
      "estimated_duration": "2-3 hours"
    }
  }'
```

#### Step 2: Start the Workflow
```bash
curl -X POST "http://localhost:8000/forge/runs" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "auth-complete-implementation",
    "run_mode": "full"
  }'
```

#### Step 3: Monitor Checkpoints
1. Navigate to the LangGraph section
2. Find your running workflow
3. You'll see checkpoints being created at each step
4. If the workflow fails, it can resume from the last checkpoint

#### Step 4: View Execution History
```bash
# Get the latest run details
curl -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/forge/tasks/auth-complete-implementation/runs/latest"
```

## Quality Gates Tutorial

### Exercise 7: Setting Up Quality Gates

Quality gates ensure work meets your standards before proceeding.

#### Step 1: Configure Quality Thresholds
1. Navigate to **Quality Gates** → **Configuration**
2. Set up quality thresholds:
   - **Code Coverage**: 80%
   - **Security Score**: 95%
   - **Performance Score**: 85%
   - **Documentation Coverage**: 70%

#### Step 2: Create Quality-Gated Task
```bash
curl -X POST "http://localhost:8000/tasks" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "auth-with-quality-gates",
    "description": "Implement authentication with strict quality requirements",
    "priority": 9,
    "metadata": {
      "connector_triggers": {
        "plan": ["claude"],
        "implement": ["codex"],
        "test": ["codex"],
        "review": ["claude"],
        "audit": ["gemini"]
      },
      "quality_gates": {
        "require_tests": true,
        "minimum_coverage": 80,
        "security_scan": true,
        "performance_benchmark": true
      }
    }
  }'
```

#### Step 3: Monitor Quality Gate Results
1. Start the workflow for this task
2. Navigate to **Quality Gates** → **Dashboard**
3. Watch as each quality gate is evaluated
4. See which gates pass or fail

#### Step 4: Handle Quality Gate Failures
If a quality gate fails:
1. The workflow pauses
2. You receive a notification
3. The responsible agent gets feedback to improve
4. The workflow resumes after fixes

### Exercise 8: Custom Quality Policies

Create custom quality policies for your organization.

#### Step 1: Navigate to Policy Editor
1. Go to **Policy Editor** in the navigation
2. Click **"Create New Policy"**

#### Step 2: Define a Security Policy
```rego
package nova_forge.security

# Require security review for authentication-related code
require_security_review {
    input.task.metadata.security_sensitive == true
}

# Require specific agents for security tasks
allowed_security_auditors := ["gemini", "claude"]

deny[msg] {
    input.task.metadata.security_sensitive == true
    input.connector_assignment.audit
    not input.connector_assignment.audit in allowed_security_auditors
    msg := "Security-sensitive tasks must be audited by approved agents"
}
```

#### Step 3: Apply the Policy
1. Save the policy
2. Navigate to **Policy Approval**
3. Review and approve the policy
4. The policy is now active for all future tasks

## Advanced Scenarios

### Exercise 9: Multi-Agent Collaboration

Create a complex scenario where multiple agents work together on different parts of a system.

#### Step 1: Define a Complex Project
```bash
curl -X POST "http://localhost:8000/tasks" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "full-stack-auth-system",
    "description": "Build complete authentication system: API, frontend, tests, docs, deployment",
    "priority": 10,
    "metadata": {
      "connector_triggers": {
        "plan": ["claude"],
        "api_implementation": ["codex"],
        "frontend_implementation": ["cursor"],
        "database_design": ["claude"],
        "testing": ["codex"],
        "documentation": ["gemini"],
        "security_review": ["gemini"],
        "deployment": ["claude"]
      },
      "deliverables": [
        "REST API with JWT authentication",
        "React frontend with login/register",
        "PostgreSQL database schema",
        "Comprehensive test suite",
        "API documentation",
        "Security audit report",
        "Docker deployment configuration"
      ]
    }
  }'
```

#### Step 2: Create Workflow Dependencies
Design a workflow where:
1. Claude creates the overall plan
2. Database design happens first (Claude)
3. API implementation follows (Codex)
4. Frontend implementation happens in parallel (Cursor)
5. Testing covers both API and frontend (Codex)
6. Documentation is generated (Gemini)
7. Security review happens before deployment (Gemini)
8. Deployment configuration is finalized (Claude)

#### Step 3: Monitor Parallel Execution
1. Start the workflow
2. Watch how Nova Forge coordinates parallel tasks
3. See how dependencies are managed automatically
4. Monitor resource allocation across agents

### Exercise 10: Handling Failures and Recovery

Learn how Nova Forge handles failures and automatic recovery.

#### Step 1: Create a Task Designed to Challenge Agents
```bash
curl -X POST "http://localhost:8000/tasks" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "challenging-auth-task",
    "description": "Implement OAuth2 with PKCE, multi-factor authentication, and advanced security features",
    "priority": 7,
    "metadata": {
      "connector_triggers": {
        "research": ["claude"],
        "implement": ["codex"],
        "security_review": ["gemini"],
        "optimization": ["claude"]
      },
      "complexity": "high",
      "requirements": [
        "OAuth2 with PKCE flow",
        "TOTP-based 2FA",
        "Rate limiting with Redis",
        "Audit logging",
        "GDPR compliance"
      ]
    }
  }'
```

#### Step 2: Observe Failure Handling
1. Start the workflow
2. If an agent fails or produces low-quality output:
   - The workflow pauses at the quality gate
   - The task gets reassigned or retried
   - Alternative agents may be tried
   - Human intervention may be requested

#### Step 3: Manual Intervention
If human intervention is needed:
1. Navigate to **Approvals** section
2. Review the failure details
3. Provide guidance or approve override
4. The workflow continues with your input

### Exercise 11: Integration with External Systems

Learn how to integrate Nova Forge with your existing development tools.

#### Step 1: GitHub Integration
Set up a webhook to trigger Nova Forge on pull requests:

```bash
# Example webhook payload that could trigger Nova Forge
curl -X POST "http://localhost:8000/webhooks/github" \
  -H "Content-Type: application/json" \
  -d '{
    "action": "opened",
    "pull_request": {
      "id": 123,
      "title": "Add user authentication",
      "html_url": "https://github.com/org/repo/pull/123",
      "head": {
        "sha": "abc123"
      }
    }
  }'
```

#### Step 2: CI/CD Pipeline Integration
Create a GitHub Actions workflow that triggers Nova Forge:

```yaml
# .github/workflows/nova-forge.yml
name: Nova Forge Code Review
on:
  pull_request:
    branches: [main]

jobs:
  nova-forge-review:
    runs-on: ubuntu-latest
    steps:
      - name: Trigger Nova Forge Review
        env:
          NOVA_FORGE_URL: ${{ secrets.NOVA_FORGE_URL }}
          NOVA_FORGE_TOKEN: ${{ secrets.NOVA_FORGE_TOKEN }}
        run: |
          curl -X POST "$NOVA_FORGE_URL/tasks" \
            -H "Authorization: Bearer $NOVA_FORGE_TOKEN" \
            -H "Content-Type: application/json" \
            -d '{
              "task_id": "pr-review-${{ github.event.number }}",
              "description": "Review PR #${{ github.event.number }}: ${{ github.event.pull_request.title }}",
              "priority": 5,
              "metadata": {
                "connector_triggers": {
                  "review": ["claude", "gemini"]
                },
                "pr_url": "${{ github.event.pull_request.html_url }}",
                "pr_number": ${{ github.event.number }}
              }
            }'
```

#### Step 3: Slack Notifications
Set up Slack notifications for task completion:

```bash
# Configure a task with Slack notification
curl -X POST "http://localhost:8000/tasks" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "auth-with-notifications",
    "description": "Authentication system with team notifications",
    "priority": 6,
    "metadata": {
      "connector_triggers": {
        "implement": ["codex"],
        "review": ["claude"]
      },
      "notifications": {
        "slack_channel": "#development",
        "notify_on": ["completed", "failed", "requires_approval"]
      }
    }
  }'
```

## Tutorial Wrap-Up

### What You've Learned

Congratulations! You've completed the Nova Forge tutorial. You now know how to:

1. ✅ **Create and manage tasks** through both UI and API
2. ✅ **Work with different AI agents** and understand their capabilities
3. ✅ **Design and execute workflows** using LangGraph
4. ✅ **Set up quality gates** to ensure high standards
5. ✅ **Handle complex multi-agent scenarios** with dependencies
6. ✅ **Integrate with external systems** like GitHub and Slack
7. ✅ **Monitor and troubleshoot** workflow execution

### Next Steps

#### Explore Advanced Features
- **Custom Connectors**: Create connectors for new AI tools
- **Policy Development**: Write custom governance policies
- **Performance Optimization**: Tune agent performance and resource usage
- **Monitoring & Alerting**: Set up comprehensive monitoring

#### Real-World Application
Apply what you've learned to your actual projects:

1. **Start Small**: Begin with simple code review tasks
2. **Add Complexity**: Gradually introduce more agents and workflows
3. **Measure Results**: Track quality improvements and time savings
4. **Scale Up**: Expand to larger projects and teams

#### Community Resources
- **Documentation**: Refer to the [User Guide](./NOVA_FORGE_USER_GUIDE.md)
- **Examples**: Check the `examples/` directory for more scenarios
- **Support**: Join the community for questions and discussions

### Practice Exercises

Try these additional exercises to solidify your understanding:

#### Exercise A: Custom Agent Workflow
Design a workflow for your specific use case (e.g., mobile app development, data pipeline creation, etc.)

#### Exercise B: Quality Gate Customization
Create custom quality gates for your organization's specific requirements

#### Exercise C: Integration Project
Integrate Nova Forge with your existing development tools and workflows

#### Exercise D: Performance Optimization
Optimize a complex workflow for speed and resource efficiency

### Troubleshooting Your Tutorial

If you encountered issues during the tutorial:

1. **Check Prerequisites**: Ensure all services are running
2. **Review Logs**: Check both backend and frontend logs
3. **Verify Authentication**: Ensure your tokens are valid
4. **Test Connectivity**: Verify agent connections
5. **Consult Documentation**: Reference the troubleshooting section in the User Guide

### Feedback

We'd love to hear about your tutorial experience! Please provide feedback on:
- Which sections were most helpful
- What challenges you encountered
- What additional examples would be useful
- How we can improve the tutorial

---

*Happy orchestrating with Nova Forge!*

*Tutorial Version: 1.0.0*
*Last Updated: January 2024*