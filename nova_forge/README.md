# Nova Forge

<div align="center">

![Nova Forge Logo](https://via.placeholder.com/200x80/1e3a8a/ffffff?text=Nova+Forge)

**Enterprise AI Orchestration Platform**

*Coordinate multiple AI CLI tools to automate complex software development workflows*

[![License](https://img.shields.io/badge/license-Proprietary-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-00a996.svg)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-14.2+-000000.svg)](https://nextjs.org)
[![OpenTelemetry](https://img.shields.io/badge/OpenTelemetry-Enabled-orange.svg)](https://opentelemetry.io)

[Quick Start](#quick-start) •
[Documentation](#documentation) •
[Architecture](#architecture) •
[Contributing](#contributing)

</div>

## What is Nova Forge?

Nova Forge is a **production-grade AI orchestration platform** that coordinates multiple AI CLI tools (Claude CLI, Codex CLI, Gemini CLI, Cursor CLI) to automate complex software development workflows. Instead of manually managing different AI tools, Nova Forge orchestrates them as a coordinated team to handle planning, building, reviewing, and auditing code.

### 🎯 **Key Value Propositions**

- **🤖 Multi-Agent Coordination**: AI agents specialize in different tasks (planning, building, reviewing, auditing) and work together seamlessly
- **⚡ Real CLI Integration**: Executes actual AI CLI commands with secure sandboxing, not simulations
- **🏢 Enterprise Ready**: JWT authentication, OpenTelemetry observability, horizontal scaling, SOC2-aligned security
- **📊 Real-time Dashboard**: Modern React-based UI for monitoring and controlling AI workflows
- **🔧 Production Proven**: Built with FastAPI, PostgreSQL, Redis, and enterprise-grade infrastructure patterns

## 🚀 **Use Cases**

- **Automated Code Generation**: AI planning with multi-agent review and quality assurance
- **Enterprise Development Workflows**: Large-scale AI orchestration for development teams
- **Quality Assurance Automation**: AI-driven code auditing and compliance checking
- **Multi-Agent Software Development**: Coordinated AI teams handling complex development tasks
- **Development Process Automation**: End-to-end automation of software development lifecycles

## 🏗️ **Architecture Overview**

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Next.js UI   │    │  FastAPI API    │    │  AI CLI Tools   │
│   Dashboard     │◄──►│  Orchestrator   │◄──►│  (Claude, etc.) │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                       ┌─────────────────┐
                       │  PostgreSQL +   │
                       │  Redis + OTel   │
                       └─────────────────┘
```

### **Technology Stack**

**Backend**
- **API Framework**: FastAPI + Python 3.11+
- **Database**: SQLModel + PostgreSQL/SQLite + Redis
- **Authentication**: JWT with FastAPI-Users integration
- **Observability**: OpenTelemetry + Jaeger + Prometheus
- **AI Integration**: ProductionAgentOrchestrator with real CLI execution

**Frontend**
- **Framework**: Next.js 14.2+ with React 18
- **UI Components**: Radix UI + Tailwind CSS
- **State Management**: TanStack Query + React Hook Form
- **Authentication**: JWT with secure token management

**Infrastructure**
- **Security**: Sandboxed CLI execution, rate limiting, CORS protection
- **Monitoring**: Real-time WebSocket events, comprehensive metrics
- **Scaling**: Horizontal scaling with Redis-backed sessions
- **Deployment**: Docker-ready with production configurations

## 🚀 Quick Start

### Prerequisites

- **Python 3.11+**
- **Node.js 18+** and **npm**
- **Redis** (optional, falls back to in-memory)
- **AI CLI Tools**: Install [Claude CLI](https://claude.ai/cli), Codex CLI, etc.

### 1. Clone Repository

```bash
git clone https://github.com/kaydenraquel-crypto/Nova-Forge.git
cd Nova-Forge
```

### 2. Backend Setup

```bash
# Navigate to backend
cd backend/forge_orchestrator

# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Apply database migrations
alembic upgrade head

# Run backend
uvicorn forge_orchestrator.app:app --reload --port 8000
```

### 3. Frontend Setup

```bash
# Navigate to UI (in new terminal)
cd ui

# Install dependencies
npm install

# Start development server
npm run dev
```

### 4. Access Application

- **Frontend Dashboard**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs

### 5. Default Authentication

```
Username: admin
Password: admin123
```

## 📖 Documentation

### **Core Concepts**

#### **Multi-Agent Workflow**
Nova Forge orchestrates AI agents in a coordinated workflow:

1. **Planner Agent** (Claude): Analyzes requirements and creates execution plan
2. **Builder Agent** (Claude/Codex): Implements code based on plan
3. **Reviewer Agent** (Gemini): Reviews code quality and functionality
4. **Auditor Agent** (Gemini): Performs security and compliance auditing

#### **Real CLI Integration**
Unlike simulation-based systems, Nova Forge executes real AI CLI commands:

```python
# Production CLI execution pattern
async def execute_ai_agent(agent_name: str, task: str) -> str:
    process = await asyncio.create_subprocess_exec(
        "claude", "--dangerously-skip-permissions", task,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=working_directory
    )
    stdout, stderr = await process.communicate()
    return stdout.decode()
```

### **API Examples**

#### **Create and Execute Task**

```bash
# Create task
curl -X POST http://localhost:8000/api/tasks \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -d '{
    "task_id": "build-api",
    "description": "Create a FastAPI endpoint for user management",
    "required_capabilities": ["planning", "building", "reviewing"]
  }'

# Execute workflow
curl -X POST http://localhost:8000/api/forge/runs \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -d '{
    "task_id": "build-api"
  }'
```

#### **Direct CLI Execution**

```bash
# Execute Claude CLI directly
curl -X POST http://localhost:8000/api/direct-cli/execute \
  -H "Content-Type: application/json" \
  -d '{
    "cli_tool": "claude",
    "task_description": "Create a Python function to calculate fibonacci numbers",
    "working_directory": "."
  }'
```

### **Configuration**

#### **Environment Variables**

```bash
# Database Configuration
DATABASE_URL=postgresql://user:pass@localhost/nova_forge
REDIS_URL=redis://localhost:6379

# JWT Authentication
JWT_SECRET_KEY=your-secret-key-32-chars-minimum
JWT_REFRESH_SECRET_KEY=your-refresh-secret-key

# AI CLI Integration
FORGE_CONNECTOR_CLAUDE_CMD=claude --dangerously-skip-permissions
FORGE_CONNECTOR_CODEX_CMD=codex
FORGE_CONNECTOR_GEMINI_CMD=gemini --stream

# Feature Flags
FORGE_LANGGRAPH_ENABLED=false
FORGE_SECURITY_ENABLED=true
```

#### **YAML Configuration (Alternative)**

```yaml
# nova_forge_config.yml
environment:
  name: development
  debug: true

connectors:
  claude:
    command: "claude --dangerously-skip-permissions"
    enabled: true
    timeout: 300

  gemini:
    command: "gemini --stream"
    enabled: true
    timeout: 180

database:
  url: "sqlite:///nova_forge.db"

observability:
  enabled: true
  jaeger_endpoint: "http://localhost:14268"
```

## 🔒 Security

Nova Forge implements enterprise-grade security:

- **🔐 JWT Authentication**: Secure token-based authentication with refresh tokens
- **⚡ Rate Limiting**: Configurable rate limits to prevent abuse
- **🔒 Sandboxed Execution**: AI CLI tools run in isolated environments
- **🛡️ Input Validation**: Comprehensive input sanitization and validation
- **📊 Security Monitoring**: Real-time security event monitoring with OpenTelemetry
- **🔑 Secret Management**: Secure handling of API keys and sensitive configuration

## 📊 Monitoring & Observability

### **OpenTelemetry Integration**
- **Distributed Tracing**: Full request tracing across all services
- **Metrics Collection**: Performance metrics, error rates, response times
- **Structured Logging**: Correlation IDs, structured log format
- **Alerting**: Real-time alerts for system health and performance

### **Dashboard Features**
- **Agent Status Monitoring**: Real-time status of all AI agents
- **Task Execution Tracking**: Progress monitoring for multi-step workflows
- **Performance Metrics**: Response times, success rates, resource usage
- **System Health**: Database connections, Redis status, CLI tool availability

## 🏢 Production Deployment

### **Docker Deployment**

```bash
# Build and run with Docker Compose
docker-compose -f docker-compose.prod.yml up -d
```

### **Kubernetes Deployment**

```bash
# Deploy to Kubernetes
kubectl apply -f k8s/
```

### **Environment-Specific Configurations**

Nova Forge supports multiple deployment environments:
- **Development**: SQLite, in-memory Redis, debug logging
- **Staging**: PostgreSQL, Redis cluster, structured logging
- **Production**: High-availability setup, enterprise security, comprehensive monitoring

## 🔧 Development

### **Project Structure**

```
nova-forge/
├── backend/forge_orchestrator/     # FastAPI backend
│   ├── forge_orchestrator/
│   │   ├── app.py                  # Main application
│   │   ├── auth/                   # Authentication system
│   │   ├── api/                    # API routes
│   │   ├── services/               # Business logic
│   │   └── runtime/                # Workflow execution
│   └── requirements.txt
├── ui/                             # Next.js frontend
│   ├── src/
│   │   ├── app/                    # App router pages
│   │   ├── components/             # React components
│   │   └── lib/                    # Utilities
│   └── package.json
├── connectors/                     # AI CLI integration
├── docs/                           # Documentation
└── tests/                          # Test suites
```

### **Running Tests**

```bash
# Backend tests
cd backend/forge_orchestrator
pytest

# Frontend tests
cd ui
npm test

# Integration tests
pytest tests/integration/
```

### **Development Workflow**

1. **Backend Development**: FastAPI with hot reload
2. **Frontend Development**: Next.js with hot reload
3. **Database Migrations**: Alembic for schema changes
4. **API Testing**: Built-in Swagger UI at `/docs`
5. **Real-time Debugging**: OpenTelemetry traces in Jaeger

## 🤝 Contributing

### **Development Setup**

1. Fork the repository
2. Create feature branch: `git checkout -b feature/amazing-feature`
3. Follow the development setup in [Quick Start](#quick-start)
4. Make your changes with tests
5. Commit: `git commit -m 'Add amazing feature'`
6. Push: `git push origin feature/amazing-feature`
7. Create Pull Request

### **Code Standards**

- **Python**: Follow PEP 8, use type hints, comprehensive error handling
- **TypeScript**: Strict mode, proper typing, ESLint compliance
- **Testing**: Unit tests required for all new features
- **Security**: Security-first approach, input validation, secure defaults
- **Documentation**: Update documentation for all user-facing changes

### **Development Guidelines**

- **No Simulation Code**: All implementations must be production-ready
- **Real CLI Integration**: Use actual AI CLI tools, not mocks
- **Enterprise Patterns**: Follow enterprise software patterns
- **Security First**: Implement security controls from the start
- **Comprehensive Testing**: Unit, integration, and end-to-end tests

## 📝 License

This project is proprietary software. See [LICENSE](LICENSE) for details.

## 🆘 Support

- **Documentation**: [Full documentation](docs/)
- **Issues**: [GitHub Issues](https://github.com/kaydenraquel-crypto/Nova-Forge/issues)
- **Discussions**: [GitHub Discussions](https://github.com/kaydenraquel-crypto/Nova-Forge/discussions)

## 🗺️ Roadmap

### **Current (v1.0)**
- ✅ Multi-agent AI orchestration
- ✅ Real CLI integration
- ✅ Enterprise authentication & security
- ✅ OpenTelemetry observability
- ✅ Production-ready dashboard

### **Near-term (v1.1-1.2)**
- 🔄 Enhanced workflow engine
- 🔄 Additional AI CLI integrations (Cursor, more providers)
- 🔄 Advanced scheduling and queuing
- 🔄 Performance optimizations

### **Future (v2.0+)**
- 📋 Multi-tenant architecture
- 📋 Advanced compliance features
- 📋 Machine learning optimization
- 📋 White-label deployment options

---

<div align="center">

**Built with ❤️ for the future of AI-driven software development**

[⭐ Star us on GitHub](https://github.com/kaydenraquel-crypto/Nova-Forge) • [📖 Read the docs](docs/) • [🤝 Contribute](CONTRIBUTING.md)

</div>