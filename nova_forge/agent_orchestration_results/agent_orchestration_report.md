# Agent Orchestration Load Test Report

**Generated:** 2025-09-22 21:29:25

## Test Scenarios

| Scenario | Agents | Tasks | Duration (s) | Completed Tasks | Throughput (tasks/s) | Agent Utilization | Success Rate |
|----------|--------|-------|--------------|-----------------|---------------------|-------------------|---------------|
| Small Team | 5 | 25 | 10 | 0 | 0.0 | 22.50% | 76.00% |
| Medium Team | 15 | 75 | 20 | 0 | 0.0 | 10.62% | 62.67% |
| Large Team | 30 | 150 | 30 | 0 | 0.0 | 7.70% | 61.33% |
| High Throughput | 10 | 200 | 25 | 21 | 0.5 | 27.53% | 72.50% |
| Complex Dependencies | 20 | 100 | 35 | 0 | 0.0 | 7.55% | 69.00% |

## Detailed Analysis

### Small Team

- **Task Completion Rate:** 0/25 (0.00%)
- **Average Task Time:** 0.00 seconds
- **P95 Task Time:** 0.00 seconds
- **Agent Utilization:** 22.50%
- **Bottleneck Agents:** claude_0, codex_3

### Medium Team

- **Task Completion Rate:** 0/75 (0.00%)
- **Average Task Time:** 0.00 seconds
- **P95 Task Time:** 0.00 seconds
- **Agent Utilization:** 10.62%
- **Bottleneck Agents:** claude_0, gemini_1, codex_3

### Large Team

- **Task Completion Rate:** 0/150 (0.00%)
- **Average Task Time:** 0.00 seconds
- **P95 Task Time:** 0.00 seconds
- **Agent Utilization:** 7.70%
- **Bottleneck Agents:** claude_0, gemini_1, codex_3

### High Throughput

- **Task Completion Rate:** 21/200 (10.50%)
- **Average Task Time:** 33.59 seconds
- **P95 Task Time:** 38.68 seconds
- **Agent Utilization:** 27.53%
- **Bottleneck Agents:** claude_0, gemini_1, codex_3

### Complex Dependencies

- **Task Completion Rate:** 0/100 (0.00%)
- **Average Task Time:** 0.00 seconds
- **P95 Task Time:** 0.00 seconds
- **Agent Utilization:** 7.55%
- **Bottleneck Agents:** claude_0, gemini_1, codex_3

## Recommendations

- **Load Balancing:** Monitor agent utilization to ensure even distribution of work
- **Dependency Management:** Optimize task dependency resolution for better throughput
- **Scaling Strategy:** Consider horizontal scaling when agent utilization exceeds 80%
- **Performance Monitoring:** Implement real-time monitoring of task completion rates
