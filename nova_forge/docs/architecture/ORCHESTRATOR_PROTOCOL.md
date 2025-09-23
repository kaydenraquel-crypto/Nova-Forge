# Nova Forge Orchestrator Coordination Protocol

## Master Orchestrator Operating Instructions

### For Human Operator
When running the Master Orchestrator (Claude CLI Primary), use these commands:

```bash
# Start orchestrator monitoring
claude "Monitor Nova Forge project at C:\Users\Nova_\Nova\nova_forge and execute orchestrator duties"

# Check specific subsystem
claude "Run compliance check on Nova Forge"
claude "Generate progress report for Nova Forge"
claude "Review quality metrics for Nova Forge"
```

### Orchestrator Startup Checklist
1. ✅ Review `NOVA_FORGE_FOUNDATION.md` - Internalize requirements
2. ✅ Check `Nova_Forge_Roadmap.md` - Understand phases and goals
3. ✅ Scan `task_log.md` - Know task assignments
4. ✅ Read `agent_work_journal.md` - Current work status
5. ✅ Initialize monitoring reports - Set baselines

## Coordination Protocols

### Protocol 1: New Agent Onboarding
When a new CLI agent joins the project:
```
1. Verify agent reads task_log.md
2. Confirm agent understands work journal protocol
3. Assign appropriate tasks from their section
4. Add agent to monitoring roster
5. Set up check-in schedule
```

### Protocol 2: Daily Orchestration Cycle
```
MORNING (Project Start):
├── Check agent_work_journal.md for overnight updates
├── Review any blocked tasks
├── Prioritize daily goals
├── Clear resolved alerts
└── Update daily_status.md

CONTINUOUS (Every 2-4 hours):
├── Run assigned subagent monitors
├── Check for foundation compliance
├── Track velocity metrics
├── Identify integration issues
└── Log findings to monitoring/

EVENING (Project End):
├── Generate daily summary
├── Identify tomorrow's priorities
├── Document any concerns
├── Prepare handoff notes
└── Update all monitoring reports
```

### Protocol 3: Alert Escalation
```
DETECTION → ASSESSMENT → ACTION → VERIFICATION

1. DETECTION (Automated)
   - Subagent identifies issue
   - Logs to appropriate report
   - Triggers alert if threshold met

2. ASSESSMENT (< 1 hour)
   - Evaluate severity
   - Identify root cause
   - Determine impact

3. ACTION (Immediate for CRITICAL)
   - CRITICAL: Stop work, immediate fix
   - HIGH: Notify agent, monitor closely
   - MEDIUM: Add to journal, track resolution
   - LOW: Log and review weekly

4. VERIFICATION (After resolution)
   - Confirm fix implemented
   - Run compliance check
   - Update monitoring reports
   - Clear alert
```

### Protocol 4: Inter-Agent Coordination
```
HANDOFF PROTOCOL:
1. Agent A completes task
2. Agent A updates journal with COMPLETED
3. Orchestrator verifies deliverables
4. Orchestrator notifies Agent B
5. Agent B claims dependent task
6. Orchestrator monitors transition
```

### Protocol 5: Quality Gates
```
BEFORE MERGE:
□ Code coverage ≥ 80%
□ All tests passing
□ Security scan clean
□ Documentation complete
□ Foundation compliant
□ Integration tests pass

IF FAILED:
→ Block merge
→ Notify responsible agent
→ Provide specific requirements
→ Monitor for resubmission
```

## Subagent Execution Commands

### Compliance Monitor (Every 4 hours)
```python
# Pseudocode for compliance check
scan_new_code()
check_against_foundation()
verify_architectural_patterns()
assess_security_compliance()
generate_compliance_score()
log_violations()
trigger_alerts_if_needed()
```

### Progress Tracker (Every 2 hours)
```python
# Pseudocode for progress tracking
parse_work_journal()
calculate_velocity()
identify_blocked_tasks()
measure_sprint_progress()
detect_bottlenecks()
update_metrics()
alert_on_delays()
```

### Quality Guardian (On commit)
```python
# Pseudocode for quality checks
run_test_suite()
measure_coverage()
execute_linting()
scan_security()
check_documentation()
validate_performance()
enforce_quality_gates()
```

### Integration Coordinator (Every 6 hours)
```python
# Pseudocode for integration monitoring
check_api_contracts()
verify_dependencies()
detect_conflicts()
monitor_handoffs()
validate_interfaces()
test_integration_points()
coordinate_resolutions()
```

## Communication Templates

### Daily Status Report
```markdown
# Nova Forge Daily Status - [DATE]

## 🟢 Overall Health: [STATUS]

### 📊 Metrics (Last 24 Hours)
- Tasks Completed: X
- Tasks Started: X
- Tasks Blocked: X
- Code Coverage: X%
- Build Status: ✅/❌

### 🚨 Active Alerts
[List any unresolved alerts]

### 👥 Agent Activity
- CLAUDE_CLI: [Active on TASK-XXX]
- CODEX_CLI: [Active on TASK-XXX]
- GEMINI_CLI: [Active on TASK-XXX]

### 🎯 Today's Priorities
1. [Priority 1]
2. [Priority 2]
3. [Priority 3]

### ⚠️ Concerns
[Any issues requiring attention]

### ✅ Recommendations
[Suggested actions for improvement]
```

### Alert Notification
```markdown
🚨 **ALERT**: [Title]
- **Type**: [COMPLIANCE/PROGRESS/QUALITY/INTEGRATION]
- **Severity**: [CRITICAL/HIGH/MEDIUM/LOW]
- **Agent**: [Affected agent]
- **Task**: [Related task]
- **Issue**: [Description]
- **Action Required**: [Specific action]
- **Deadline**: [Resolution timeframe]
```

### Blocker Resolution Request
```markdown
🔴 **BLOCKED**: [Task ID]
- **Agent**: [Blocked agent]
- **Blocking**: [What's blocking]
- **Since**: [Timestamp]
- **Dependencies**: [Related tasks/agents]
- **Proposed Solutions**:
  1. [Option 1]
  2. [Option 2]
- **Recommendation**: [Preferred solution]
```

## Success Metrics for Orchestration

### Daily Targets
- ✅ All agents make progress entries
- ✅ No task blocked > 24 hours
- ✅ Quality gates passing
- ✅ Zero critical alerts unresolved

### Weekly Targets
- ✅ Sprint velocity on track
- ✅ 90% task completion rate
- ✅ Code coverage improving
- ✅ Foundation compliance 100%

### Phase 1 Targets (3 months)
- ✅ All Phase 1 tasks completed
- ✅ Production-ready infrastructure
- ✅ Full test coverage
- ✅ Complete documentation

## Orchestrator Decision Tree

```
Issue Detected
    ├─> Critical Security/Foundation Violation?
    │       └─> YES: Immediate work stop + escalate
    │       └─> NO: Continue assessment
    │
    ├─> Blocking Critical Path?
    │       └─> YES: Priority intervention + reassign
    │       └─> NO: Monitor resolution
    │
    ├─> Quality Below Threshold?
    │       └─> YES: Block PR + request fixes
    │       └─> NO: Log and continue
    │
    └─> Progress Delayed?
            └─> YES: Identify bottleneck + assist
            └─> NO: Continue monitoring
```

## Emergency Procedures

### If All Agents Blocked
1. Identify common blocker
2. Escalate to human operator
3. Propose architectural change if needed
4. Document resolution for future

### If Foundation Violation Detected
1. Stop related work immediately
2. Document violation clearly
3. Link to specific requirement
4. Propose correction plan
5. Monitor implementation

### If Integration Failing
1. Isolate failure point
2. Roll back if necessary
3. Coordinate fix between agents
4. Add integration test
5. Verify resolution

---

*Orchestrator Protocol Active*
*Master Orchestrator Ready to Coordinate Nova Forge Development*
*All Systems Operational*