# Master Orchestrator Subagent Tasks

## Active Monitoring Tasks

### MONITOR-001: Foundation Compliance Scan
**Assigned**: Compliance Monitor (Subagent 1)
**Status**: ACTIVE
**Frequency**: Every 4 hours
**Script**:
```python
def scan_compliance():
    # 1. Check all new files in backend/forge_orchestrator/
    # 2. Verify against NOVA_FORGE_FOUNDATION.md requirements:
    #    - LangGraph integration present
    #    - MCP protocol compliance
    #    - Security measures implemented
    #    - PostgreSQL migration ready
    # 3. Generate compliance score
    # 4. Log violations to compliance_report.md
    pass
```
**Checklist**:
- [ ] API endpoints follow FastAPI patterns
- [ ] Authentication middleware present
- [ ] Database models use SQLModel
- [ ] Redis integration for events
- [ ] OpenTelemetry instrumentation
- [ ] Error handling comprehensive
- [ ] Security headers implemented

---

### MONITOR-002: Velocity & Progress Tracking
**Assigned**: Progress Tracker (Subagent 2)
**Status**: ACTIVE
**Frequency**: Every 2 hours
**Script**:
```python
def track_progress():
    # 1. Parse agent_work_journal.md
    # 2. Count: COMPLETED, IN_PROGRESS, BLOCKED
    # 3. Calculate velocity (tasks/day)
    # 4. Identify bottlenecks
    # 5. Update progress_report.md
    # 6. Alert if velocity < target
    pass
```
**Metrics to Track**:
- Tasks started today
- Tasks completed today
- Average task duration
- Blocked task count
- Agent utilization rate
- Sprint burndown

---

### MONITOR-003: Quality Gate Enforcement
**Assigned**: Quality Guardian (Subagent 3)
**Status**: ACTIVE
**Frequency**: On commit/PR
**Script**:
```python
def check_quality():
    # 1. Run test coverage analysis
    # 2. Execute linting checks
    # 3. Run security scans
    # 4. Check documentation
    # 5. Validate performance
    # 6. Block PR if quality < threshold
    pass
```
**Quality Gates**:
- [ ] Test coverage >= 80%
- [ ] No critical security issues
- [ ] All tests passing
- [ ] Documentation updated
- [ ] Type hints present
- [ ] No TODO comments in production code

---

### MONITOR-004: Integration Health Check
**Assigned**: Integration Coordinator (Subagent 4)
**Status**: ACTIVE
**Frequency**: Every 6 hours
**Script**:
```python
def check_integration():
    # 1. Review cross-agent dependencies
    # 2. Check for merge conflicts
    # 3. Validate API contracts
    # 4. Monitor handoff points
    # 5. Alert on integration issues
    pass
```
**Integration Points**:
- Claude → Codex handoffs
- Codex → Gemini reviews
- API contract alignment
- Database schema consistency
- MCP connector compatibility

---

## Daily Orchestration Routine

### 00:00 UTC - Daily Kickoff
```markdown
1. Generate consolidated daily report
2. Review previous day's alerts
3. Prioritize blocked tasks
4. Assign daily focus areas
5. Update monitoring/daily_status.md
```

### 06:00 UTC - Morning Check
```markdown
1. Review overnight agent activity
2. Check CI/CD pipeline status
3. Validate build health
4. Clear any auto-resolved alerts
```

### 12:00 UTC - Midday Sync
```markdown
1. Calculate velocity metrics
2. Review progress against sprint goals
3. Identify any new blockers
4. Coordinate cross-agent dependencies
```

### 18:00 UTC - Evening Review
```markdown
1. Quality metrics assessment
2. Security scan results
3. Documentation status
4. Prepare handoff notes for next day
```

---

## Alert Response Playbooks

### Playbook: Task Blocked > 24 Hours
```
1. Identify blocking dependency
2. Check if blocking agent is active
3. Propose alternative approach
4. If critical path: escalate immediately
5. Update task with workaround options
```

### Playbook: Test Coverage Drop
```
1. Identify files causing drop
2. Request test addition from responsible agent
3. Block PR merge until resolved
4. Add to quality_report.md
5. Track resolution time
```

### Playbook: Foundation Violation
```
1. Document specific violation
2. Link to foundation requirement
3. Request immediate fix
4. Block related PRs
5. Monitor for compliance
```

### Playbook: Integration Failure
```
1. Identify integration point
2. Review both sides of interface
3. Coordinate fix between agents
4. Run integration tests
5. Verify resolution
```

---

## Monitoring Automation Scripts

### setup_monitoring.sh
```bash
#!/bin/bash
# Initialize monitoring structure
mkdir -p monitoring
touch monitoring/compliance_report.md
touch monitoring/progress_report.md
touch monitoring/quality_report.md
touch monitoring/integration_report.md
touch monitoring/daily_status.md
touch monitoring/alerts.log

echo "# Monitoring Reports Initialized" > monitoring/daily_status.md
echo "Orchestrator monitoring system ready"
```

### check_health.py
```python
#!/usr/bin/env python3
import json
import datetime
from pathlib import Path

def check_system_health():
    health = {
        "timestamp": datetime.datetime.now().isoformat(),
        "compliance": check_compliance_status(),
        "progress": check_progress_status(),
        "quality": check_quality_status(),
        "integration": check_integration_status()
    }

    overall = "GREEN"
    if any(v == "RED" for v in health.values()):
        overall = "RED"
    elif any(v == "YELLOW" for v in health.values()):
        overall = "YELLOW"

    health["overall"] = overall
    return health

# Implement check functions...
```

---

## Subagent Communication Protocol

### Status Updates
```markdown
## [TIMESTAMP] | ORCHESTRATOR | [SUBAGENT_NAME] | STATUS
[Finding/Alert/Recommendation]
Priority: [LOW|MEDIUM|HIGH|CRITICAL]
Action Required: [Yes/No]
---
```

### Alert Format
```markdown
🚨 ALERT: [TITLE]
Type: [COMPLIANCE|PROGRESS|QUALITY|INTEGRATION]
Severity: [LOW|MEDIUM|HIGH|CRITICAL]
Detected: [TIMESTAMP]
Details: [Description]
Recommendation: [Action to take]
Assigned To: [AGENT_NAME]
---
```

---

*Orchestrator task system initialized*
*Ready to monitor Nova Forge development*