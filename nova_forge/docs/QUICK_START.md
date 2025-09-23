# Nova Forge: Quick Start Guide

Get up and running with Nova Forge in 10 minutes! This guide will have you orchestrating AI agents and running your first workflows.

## 🚀 1-Minute Setup

### Prerequisites
- Python 3.11+
- Node.js 18+
- Git

### Installation
```bash
# Clone and enter directory
git clone https://github.com/kaydenraquel-crypto/Nova-Forge.git
cd nova-forge

# Backend setup
python -m venv .venv
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # macOS/Linux

pip install -r backend/forge_orchestrator/requirements.txt
pip install passlib[bcrypt] pydantic[email] PyJWT

# Database setup
cd backend/forge_orchestrator
alembic upgrade head

# Start backend (Terminal 1)
uvicorn forge_orchestrator.app:app --host 0.0.0.0 --port 8000 --reload

# Frontend setup (Terminal 2)
cd ui
npm install
npm run dev
```

### Access Points
- **Dashboard**: http://localhost:3001
- **API Docs**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/api/health

## 🎯 Your First Task (2 minutes)

### Option 1: Using the Web UI
1. Open http://localhost:3001
2. Click **"Create Task"** in the sidebar
3. Fill in:
   - **Task ID**: `hello-world`
   - **Description**: `Create a simple Hello World Python script with tests`
   - **Priority**: `5`
4. Click **"Create Task"**
5. Navigate to **Tasks** to see your task

### Option 2: Using the API
```bash
curl -X POST "http://localhost:8000/tasks" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "hello-world-api",
    "description": "Create a Hello World Python script with tests",
    "priority": 5,
    "metadata": {
      "connector_triggers": {
        "implement": ["codex"],
        "review": ["claude"]
      }
    }
  }'
```

## 🤖 Working with AI Agents (2 minutes)

### Check Agent Status
1. Navigate to **Agents** in the UI
2. See available agents:
   - **Codex**: Fast coding and algorithms
   - **Claude**: Planning and complex reasoning
   - **Gemini**: Auditing and quality assurance

### Test an Agent Manually
```bash
curl -X POST "http://localhost:8000/connectors/codex/execute" \
  -H "Content-Type: application/json" \
  -d '{
    "action": "generate_code",
    "payload": {
      "description": "Create a Python function that calculates fibonacci numbers",
      "language": "python",
      "requirements": ["use recursion", "include docstring"]
    }
  }'
```

## 🔄 Your First Workflow (3 minutes)

### Start a Workflow Run
```bash
# Using the task from earlier
curl -X POST "http://localhost:8000/forge/runs" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "hello-world-api",
    "run_mode": "full"
  }'
```

### Monitor Progress
```bash
# Check run status
curl "http://localhost:8000/forge/tasks/hello-world-api/runs/latest"

# Or watch in the UI
# Navigate to LangGraph section to see visual workflow
```

### Real-time Updates
Open http://localhost:8000/telemetry/stream in your browser to see live telemetry data.

## 🎨 Explore the Dashboard (2 minutes)

### Main Sections
- **Dashboard**: System overview and health
- **Tasks**: Create and manage work items
- **Agents**: Monitor AI agent status
- **LangGraph**: Visual workflow designer
- **Quality Gates**: Set quality standards
- **Monitoring**: System metrics and alerts

### Key Features to Try
1. **Create Task**: Use the prominent "Create Task" button
2. **Agent Status**: See which AI agents are online
3. **Live Updates**: Watch real-time activity feeds
4. **Quality Gates**: Configure quality thresholds
5. **Workflow Visualization**: See execution graphs in LangGraph

## 🔧 Common Use Cases

### Code Review Automation
```bash
curl -X POST "http://localhost:8000/tasks" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "code-review-demo",
    "description": "Review and improve authentication module",
    "priority": 7,
    "metadata": {
      "connector_triggers": {
        "review": ["claude"],
        "security_audit": ["gemini"],
        "optimization": ["codex"]
      },
      "file_path": "src/auth.py"
    }
  }'
```

### Feature Development
```bash
curl -X POST "http://localhost:8000/tasks" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "feature-development",
    "description": "Implement user profile management with CRUD operations",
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
        "REST API endpoints",
        "Database models",
        "Input validation",
        "Unit tests",
        "API documentation"
      ]
    }
  }'
```

### Documentation Generation
```bash
curl -X POST "http://localhost:8000/tasks" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "docs-generation",
    "description": "Generate comprehensive API documentation",
    "priority": 6,
    "metadata": {
      "connector_triggers": {
        "analyze": ["claude"],
        "generate": ["gemini"],
        "review": ["claude"]
      },
      "documentation_type": "api_reference",
      "output_format": "markdown"
    }
  }'
```

## 🛡️ Quality Gates Demo

### Configure Quality Standards
1. Navigate to **Quality Gates** → **Configuration**
2. Set thresholds:
   - Code Coverage: 80%
   - Security Score: 95%
   - Performance: 85%

### Create Quality-Gated Task
```bash
curl -X POST "http://localhost:8000/tasks" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "quality-demo",
    "description": "Build a secure login system with high quality standards",
    "priority": 9,
    "metadata": {
      "connector_triggers": {
        "implement": ["codex"],
        "test": ["codex"],
        "security_review": ["gemini"],
        "final_review": ["claude"]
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

## 📊 Monitoring & Analytics

### System Health
```bash
# Quick health check
curl http://localhost:8000/api/health

# Detailed metrics
curl http://localhost:8000/metrics
```

### Performance Monitoring
- Navigate to **Monitoring** → **Performance** in the UI
- See agent utilization, task throughput, and response times
- Set up alerts for system issues

## 🔗 Integration Examples

### GitHub Webhook
```json
{
  "url": "http://localhost:8000/webhooks/github",
  "content_type": "json",
  "events": ["pull_request", "push"]
}
```

### CI/CD Pipeline
```yaml
# .github/workflows/nova-forge.yml
name: Nova Forge Integration
on:
  pull_request:
    branches: [main]

jobs:
  code-review:
    runs-on: ubuntu-latest
    steps:
      - name: Trigger Nova Forge Review
        run: |
          curl -X POST "${{ secrets.NOVA_FORGE_URL }}/tasks" \
            -H "Content-Type: application/json" \
            -d '{
              "task_id": "pr-${{ github.event.number }}",
              "description": "Review PR #${{ github.event.number }}",
              "metadata": {
                "connector_triggers": {
                  "review": ["claude", "gemini"]
                }
              }
            }'
```

## 🆘 Troubleshooting

### Backend Won't Start
```bash
# Check if port is in use
netstat -an | grep 8000

# Check logs
cd backend/forge_orchestrator
tail -f logs/app.log
```

### Frontend Issues
```bash
# Clear cache and restart
cd ui
rm -rf node_modules package-lock.json
npm install
npm run dev
```

### Agent Connection Problems
1. Check **Agents** section in UI
2. Look for offline agents
3. Check network connectivity
4. Verify agent configurations

## 📚 Next Steps

### Learn More
- **Comprehensive Guide**: [User Guide](./NOVA_FORGE_USER_GUIDE.md)
- **Hands-on Learning**: [Tutorial](./NOVA_FORGE_TUTORIAL.md)
- **API Details**: [API Reference](./API_REFERENCE.md)

### Try Advanced Features
1. **Custom Workflows**: Design complex LangGraph workflows
2. **Policy Management**: Create governance policies
3. **Custom Connectors**: Integrate new AI tools
4. **Monitoring Setup**: Configure alerts and dashboards

### Join the Community
- **GitHub Issues**: Report bugs and request features
- **Discussions**: Ask questions and share ideas
- **Contributing**: See [CONTRIBUTING.md](../CONTRIBUTING.md)

## 🎉 Success!

You now have Nova Forge running and know how to:
- ✅ Create tasks through UI and API
- ✅ Work with AI agents (Codex, Claude, Gemini)
- ✅ Start and monitor workflows
- ✅ Use quality gates for high standards
- ✅ Monitor system performance
- ✅ Integrate with external tools

**Ready to orchestrate AI agents like a pro!** 🚀

---

*Quick Start Guide Version: 1.0.0*
*Time to Complete: ~10 minutes*
*Last Updated: January 2024*