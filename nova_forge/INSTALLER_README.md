# Nova Forge Professional Installer

## What is Nova Forge?

Nova Forge is a production-grade AI orchestration platform that coordinates multiple AI CLI developers (Codex, Claude, Gemini, Cursor, etc.) to build and maintain software projects with enterprise-grade quality and governance.

## Package Contents

This installer package contains:

### ✅ Two Installation Options

1. **NovaForgeInstaller.exe** (14 MB) - Full installation wizard
   - Professional GUI installer
   - Automatic dependency management
   - Database setup and configuration
   - Creates desktop shortcuts

2. **NovaForgeLauncher.exe** (15.5 MB) - One-click launcher
   - Standalone launcher for existing installations
   - Service management interface
   - Real-time monitoring
   - Quick access to dashboard and documentation

## Prerequisites

Before installation, ensure you have:

- **Python 3.11 or higher** - [Download here](https://python.org/downloads)
- **Node.js 18 or higher** - [Download here](https://nodejs.org)
- **Git** - [Download here](https://git-scm.com/downloads)
- **Windows 10/11** - 64-bit

### Quick Prerequisites Check

Run this command in Command Prompt to check:
```bash
python --version && node --version && git --version
```

If any command fails, install the missing software first.

## Installation Methods

### Method 1: Full Installation (Recommended)

1. **Download Prerequisites** - Install Python, Node.js, and Git if not already installed
2. **Run Installer** - Double-click `NovaForgeInstaller.exe`
3. **Follow Wizard** - The installer will:
   - Check your system prerequisites
   - Let you choose installation directory
   - Create Python virtual environment
   - Install all dependencies automatically
   - Set up the database
   - Create desktop shortcuts
4. **Launch** - Use the desktop shortcut to start Nova Forge

### Method 2: Launcher Only (For Developers)

If you already have Nova Forge source code:
1. Ensure you have the complete Nova Forge directory structure
2. Run `NovaForgeLauncher.exe` from the root directory
3. The launcher will manage services for you

## What Gets Installed

### Default Installation Locations
- **Program Files**: `C:\\Program Files\\Nova Forge`
- **User Data**: `%USERPROFILE%\\Nova Forge`

### Services Installed
- **Backend API Server** - FastAPI application (Port 8000)
- **Frontend UI** - Next.js dashboard (Port 3001)
- **Database** - SQLite with Alembic migrations
- **Virtual Environment** - Isolated Python environment

### Shortcuts Created
- **Desktop**: "Nova Forge" shortcut
- **Start Menu**: Nova Forge entry
- **Installation Directory**: Batch and PowerShell launchers

## Using Nova Forge

### Launching Nova Forge

**Option 1: Desktop Shortcut**
- Double-click the "Nova Forge" desktop icon
- Services will start automatically
- Dashboard opens in your browser

**Option 2: Manual Launch**
- Navigate to installation directory
- Run "Launch Nova Forge.bat" or "Launch Nova Forge.ps1"

**Option 3: Launcher GUI**
- Run `NovaForgeLauncher.exe`
- Use the GUI to start/stop services
- Monitor system status in real-time

### Accessing Nova Forge

Once services are running:

- **📊 Main Dashboard**: http://localhost:3001
- **📚 API Documentation**: http://localhost:8000/docs
- **❤️ Health Check**: http://localhost:8000/api/health

### Your First Task

1. Open the dashboard at http://localhost:3001
2. Click "Create Task" in the sidebar
3. Enter:
   - **Task ID**: `hello-world`
   - **Description**: `Create a simple Hello World Python script`
   - **Priority**: `5`
4. Click "Create Task"
5. Watch Nova Forge orchestrate AI agents to complete your task!

## Features Overview

### 🤖 Multi-Agent Orchestration
- **Codex CLI**: Fast coding and algorithmic tasks
- **Claude CLI**: Planning and complex reasoning
- **Gemini CLI**: Auditing, documentation, and QA
- **Cursor**: Frontend/UI specialization

### 🔄 Visual Workflows
- LangGraph-powered workflow designer
- Checkpoint persistence and recovery
- Real-time execution monitoring

### 🛡️ Quality Gates
- Automated testing and validation
- Security scanning and compliance
- Performance benchmarks

### 📊 Enterprise Features
- JWT authentication and RBAC
- Real-time monitoring dashboards
- Audit trails and governance
- Policy enforcement engine

## Troubleshooting

### Installation Issues

**"Prerequisites not met" error:**
- Install Python 3.11+, Node.js 18+, and Git
- Restart the installer after installing prerequisites

**"Permission denied" error:**
- Run installer as Administrator
- Choose a different installation directory

**Installation freezes:**
- Check antivirus isn't blocking the installer
- Ensure you have sufficient disk space (2GB minimum)

### Runtime Issues

**Services won't start:**
- Check if ports 8000 and 3001 are available
- Run Windows Firewall with advanced security
- Allow Nova Forge through firewall

**Dashboard won't load:**
- Wait 30-60 seconds for services to fully start
- Check if http://localhost:8000/api/health returns JSON
- Try restarting services using the launcher

**"Module not found" errors:**
- Virtual environment may not be created properly
- Reinstall using the installer
- Check Python version is 3.11+

### Common Solutions

**Reset Installation:**
1. Stop all Nova Forge services
2. Delete installation directory
3. Delete `%USERPROFILE%\\Nova Forge` directory
4. Run installer again

**Check Logs:**
- Installation logs: Check installer output
- Runtime logs: Available in the launcher GUI
- Service logs: Installation directory logs folder

**Port Conflicts:**
```bash
# Check what's using ports 8000 and 3001
netstat -an | findstr :8000
netstat -an | findstr :3001
```

## Advanced Usage

### Environment Configuration

Nova Forge uses these default settings:
- **Database**: SQLite in user data directory
- **Backend Port**: 8000
- **Frontend Port**: 3001
- **Log Level**: INFO

### API Access

Use the REST API programmatically:

```bash
# Create a task via API
curl -X POST "http://localhost:8000/tasks" \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "api-example",
    "description": "Example task via API",
    "priority": 5
  }'
```

### Integration Examples

**GitHub Webhooks**: Configure repository webhooks to trigger Nova Forge on pull requests

**CI/CD Integration**: Use GitHub Actions or Jenkins to automatically create tasks

**Slack Notifications**: Get notifications when tasks complete or require approval

## Uninstalling Nova Forge

### Manual Uninstall
1. Stop all Nova Forge services
2. Delete installation directory (default: `C:\\Program Files\\Nova Forge`)
3. Delete user data directory (`%USERPROFILE%\\Nova Forge`)
4. Remove desktop shortcuts
5. Remove Start Menu entries

### Clean Uninstall
1. Use the launcher to stop all services
2. Run Windows "Add or Remove Programs" (if available)
3. Or manually delete directories as above

## Support and Documentation

### 📚 Complete Documentation
- **[Quick Start Guide](docs/QUICK_START.md)** - 10-minute setup
- **[User Guide](docs/NOVA_FORGE_USER_GUIDE.md)** - Complete platform guide
- **[Tutorial](docs/NOVA_FORGE_TUTORIAL.md)** - Step-by-step examples
- **[API Reference](docs/API_REFERENCE.md)** - Complete API documentation

### 🆘 Getting Help
- **GitHub Issues**: https://github.com/kaydenraquel-crypto/Nova-Forge/issues
- **Documentation**: Comprehensive guides in the docs folder
- **Health Check**: Use http://localhost:8000/api/health to verify system status

### 🔧 For Developers
- **Source Code**: Full source available in installation directory
- **Custom Connectors**: Add new AI tools and integrations
- **Policy Engine**: Create custom governance rules
- **Workflow Designer**: Build complex multi-agent workflows

## System Requirements

### Minimum Requirements
- **OS**: Windows 10 64-bit
- **RAM**: 4 GB
- **Storage**: 2 GB free space
- **Network**: Internet connection for AI services

### Recommended Requirements
- **OS**: Windows 11 64-bit
- **RAM**: 8 GB or more
- **Storage**: 5 GB free space
- **CPU**: Multi-core processor
- **Network**: Broadband internet connection

## Security Notes

### Default Security
- JWT authentication enabled
- CORS configured for localhost only
- Rate limiting active
- Audit logging enabled

### Production Deployment
For production use:
- Change default secrets and keys
- Configure HTTPS
- Set up proper CORS origins
- Enable comprehensive monitoring
- Regular security updates

## Version Information

- **Installer Version**: 1.0.0
- **Nova Forge Version**: Latest
- **Build Date**: January 2024
- **Python Support**: 3.11+
- **Node.js Support**: 18+

---

## Quick Reference

### Service URLs
- **Dashboard**: http://localhost:3001
- **API**: http://localhost:8000
- **Health**: http://localhost:8000/api/health
- **API Docs**: http://localhost:8000/docs

### Default Directories
- **Installation**: `C:\\Program Files\\Nova Forge`
- **Data**: `%USERPROFILE%\\Nova Forge`
- **Logs**: Installation directory `logs\\` folder

### Key Files
- **Launcher**: `Launch Nova Forge.bat`
- **PowerShell**: `Launch Nova Forge.ps1`
- **GUI Launcher**: `NovaForgeLauncher.exe`
- **Config**: User data directory

---

**Welcome to Nova Forge - The Future of AI Orchestration!** 🚀

*Ready to coordinate AI agents like a pro? Start with the Quick Start Guide and build your first AI-orchestrated project today!*