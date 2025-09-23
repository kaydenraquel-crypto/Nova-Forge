import { test, expect } from '@playwright/test';
import { TestHelpers, CustomAssertions, TEST_CONSTANTS } from '../../utils/test-helpers';

test.describe('Real-time Monitoring and Alerting Workflow', () => {
  let helpers: TestHelpers;

  test.beforeEach(async ({ page, baseURL }) => {
    helpers = new TestHelpers(page, baseURL, process.env.API_URL || 'http://localhost:8000');
    await helpers.loginAsAdmin();
  });

  test.afterEach(async () => {
    await helpers.cleanupTestData();
  });

  test('Complete monitoring setup and alerting workflow', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests complete monitoring setup, metric collection, and alerting workflow'
    });

    // Step 1: Navigate to monitoring dashboard
    await helpers.navigateToMonitoring();

    // Step 2: Configure monitoring targets
    await page.click('[data-testid="configure-monitoring-button"]');
    await helpers.waitForModal('monitoring-config-modal');

    // Enable various monitoring categories
    await page.check('[data-testid="monitor-agent-health"]');
    await page.check('[data-testid="monitor-task-performance"]');
    await page.check('[data-testid="monitor-system-resources"]');
    await page.check('[data-testid="monitor-network-activity"]');
    await page.check('[data-testid="monitor-error-rates"]');

    // Set collection intervals
    await page.selectOption('[data-testid="health-check-interval"]', '30'); // 30 seconds
    await page.selectOption('[data-testid="performance-metrics-interval"]', '60'); // 60 seconds
    await page.selectOption('[data-testid="resource-metrics-interval"]', '15'); // 15 seconds

    await helpers.submitForm('save-monitoring-config-button');
    await helpers.waitForToast('Monitoring configuration saved');

    // Step 3: Create test agents and tasks for monitoring
    const monitoredAgent = await helpers.createTestAgent({
      name: 'Monitored Test Agent',
      type: 'execution',
      capabilities: ['execution', 'monitoring'],
      status: 'active'
    });

    const performanceTask = await helpers.createTestTask({
      title: 'Performance Monitoring Task',
      description: 'Long-running task for monitoring performance',
      priority: 'medium',
      estimatedDuration: 3600, // 1 hour
      assignedAgent: monitoredAgent.data.id
    });

    // Step 4: Set up alert rules
    await page.click('[data-testid="create-alert-rule-button"]');
    await helpers.waitForModal('create-alert-rule-modal');

    const alertRules = [
      {
        name: 'Agent Health Critical',
        description: 'Alert when agent health drops below critical threshold',
        metric: 'agent_health_score',
        condition: 'less_than',
        threshold: '20',
        severity: 'critical'
      },
      {
        name: 'Task Duration Warning',
        description: 'Alert when task duration exceeds expected time',
        metric: 'task_duration',
        condition: 'greater_than',
        threshold: '1800', // 30 minutes
        severity: 'warning'
      },
      {
        name: 'CPU Usage High',
        description: 'Alert when CPU usage is consistently high',
        metric: 'cpu_usage_percent',
        condition: 'greater_than',
        threshold: '85',
        severity: 'warning'
      }
    ];

    for (const rule of alertRules) {
      await helpers.fillForm({
        'rule-name': rule.name,
        'rule-description': rule.description,
        'metric-type': rule.metric,
        'condition-type': rule.condition,
        'threshold-value': rule.threshold,
        'alert-severity': rule.severity
      });

      // Configure notification settings
      await page.check('[data-testid="notify-email"]');
      await page.check('[data-testid="notify-webhook"]');
      await page.fill('[data-testid="notification-email"]', 'ops-team@test.nova-forge.com');

      await helpers.submitForm('create-rule-button');
      await helpers.waitForToast(`Alert rule '${rule.name}' created`);

      if (rule !== alertRules[alertRules.length - 1]) {
        await page.click('[data-testid="create-alert-rule-button"]');
        await helpers.waitForModal('create-alert-rule-modal');
      }
    }

    // Step 5: View monitoring dashboard
    await page.click('[data-testid="view-dashboard-button"]');
    await helpers.waitForLoader();

    // Verify monitoring widgets
    const healthWidget = page.locator('[data-testid="agent-health-widget"]');
    await CustomAssertions.expectVisible(healthWidget);

    const performanceWidget = page.locator('[data-testid="task-performance-widget"]');
    await CustomAssertions.expectVisible(performanceWidget);

    const resourceWidget = page.locator('[data-testid="system-resources-widget"]');
    await CustomAssertions.expectVisible(resourceWidget);

    // Step 6: Simulate metric data to trigger alerts
    // Simulate critical agent health
    await helpers.apiRequest('POST', '/monitoring/metrics', {
      agentId: monitoredAgent.data.id,
      metric: 'agent_health_score',
      value: 15,
      timestamp: new Date().toISOString()
    });

    // Simulate high CPU usage
    await helpers.apiRequest('POST', '/monitoring/metrics', {
      agentId: monitoredAgent.data.id,
      metric: 'cpu_usage_percent',
      value: 92,
      timestamp: new Date().toISOString()
    });

    // Simulate long-running task
    await helpers.apiRequest('POST', '/monitoring/metrics', {
      taskId: performanceTask.data.id,
      metric: 'task_duration',
      value: 2100, // 35 minutes
      timestamp: new Date().toISOString()
    });

    // Step 7: Verify alert generation
    await page.click('[data-testid="nav-alerts"]');
    await page.waitForTimeout(3000); // Allow for alert processing
    await page.reload();
    await helpers.waitForTableData();

    const alertRows = page.locator('[data-testid="alert-row"]');
    const alertCount = await alertRows.count();
    expect(alertCount).toBeGreaterThanOrEqual(2);

    // Check critical alert
    const criticalAlert = page.locator('[data-testid="alert-critical"]');
    await CustomAssertions.expectVisible(criticalAlert);
    await CustomAssertions.expectText(criticalAlert, 'Agent Health Critical');

    // Check warning alert
    const warningAlert = page.locator('[data-testid="alert-warning"]');
    await CustomAssertions.expectVisible(warningAlert);

    // Step 8: Acknowledge and resolve alerts
    await helpers.clickTableRowAction('Agent Health Critical', 'acknowledge-alert');
    await helpers.waitForModal('acknowledge-alert-modal');

    await page.fill('[data-testid="acknowledgment-notes"]', 'Investigating agent health issue. Escalating to engineering team.');
    await helpers.submitForm('acknowledge-button');
    await helpers.waitForToast('Alert acknowledged');

    // Resolve alert after fixing issue
    await helpers.apiRequest('POST', '/monitoring/metrics', {
      agentId: monitoredAgent.data.id,
      metric: 'agent_health_score',
      value: 85,
      timestamp: new Date().toISOString()
    });

    await page.waitForTimeout(2000);
    await helpers.clickTableRowAction('Agent Health Critical', 'resolve-alert');
    await helpers.waitForModal('resolve-alert-modal');

    await page.fill('[data-testid="resolution-notes"]', 'Agent health restored after system optimization.');
    await helpers.submitForm('resolve-button');
    await helpers.waitForToast('Alert resolved');

    // Step 9: Verify alert resolution
    const resolvedAlert = await helpers.getTableRowByText('Agent Health Critical');
    await CustomAssertions.expectText(resolvedAlert, 'resolved');
  });

  test('Real-time metrics streaming and visualization', async ({ page }) => {
    test.info().annotations.push({
      type: 'real-time',
      description: 'Tests real-time metrics streaming and dashboard visualization'
    });

    // Setup WebSocket connection for real-time metrics
    const metricsWs = await helpers.connectWebSocket('/ws/metrics');

    // Navigate to real-time dashboard
    await helpers.navigateToMonitoring();
    await page.click('[data-testid="real-time-dashboard-button"]');

    // Verify real-time charts are present
    const cpuChart = page.locator('[data-testid="cpu-usage-chart"]');
    await CustomAssertions.expectVisible(cpuChart);

    const memoryChart = page.locator('[data-testid="memory-usage-chart"]');
    await CustomAssertions.expectVisible(memoryChart);

    const networkChart = page.locator('[data-testid="network-activity-chart"]');
    await CustomAssertions.expectVisible(networkChart);

    // Create test agent for metrics
    const metricsAgent = await helpers.createTestAgent({
      name: 'Metrics Test Agent',
      type: 'monitoring',
      capabilities: ['monitoring', 'metrics_collection']
    });

    // Send real-time metrics and verify chart updates
    const metricsData = [
      { metric: 'cpu_usage_percent', value: 45 },
      { metric: 'memory_usage_percent', value: 62 },
      { metric: 'network_bytes_per_second', value: 1024000 },
      { metric: 'active_tasks_count', value: 8 },
      { metric: 'error_rate_percent', value: 2.1 }
    ];

    for (const metric of metricsData) {
      await helpers.apiRequest('POST', '/monitoring/metrics/realtime', {
        agentId: metricsAgent.data.id,
        ...metric,
        timestamp: new Date().toISOString()
      });

      // Wait for WebSocket update
      const wsMessage = await helpers.waitForWebSocketMessage(metricsWs, 3000);
      expect(wsMessage.type).toBe('metrics_update');
      expect(wsMessage.data.metric).toBe(metric.metric);
    }

    // Verify chart data updates
    const cpuValue = page.locator('[data-testid="current-cpu-value"]');
    await CustomAssertions.expectText(cpuValue, '45%');

    const memoryValue = page.locator('[data-testid="current-memory-value"]');
    await CustomAssertions.expectText(memoryValue, '62%');

    // Test metrics aggregation
    await page.click('[data-testid="toggle-aggregation"]');
    await page.selectOption('[data-testid="aggregation-window"]', '5m'); // 5 minute window

    // Send multiple data points for aggregation
    for (let i = 0; i < 10; i++) {
      await helpers.apiRequest('POST', '/monitoring/metrics/realtime', {
        agentId: metricsAgent.data.id,
        metric: 'cpu_usage_percent',
        value: 40 + Math.random() * 20, // 40-60% range
        timestamp: new Date(Date.now() - i * 30000).toISOString() // 30 second intervals
      });
    }

    // Verify aggregated metrics display
    const avgCpuValue = page.locator('[data-testid="avg-cpu-value"]');
    await CustomAssertions.expectVisible(avgCpuValue);

    const maxCpuValue = page.locator('[data-testid="max-cpu-value"]');
    await CustomAssertions.expectVisible(maxCpuValue);

    metricsWs.close();
  });

  test('Performance monitoring and SLA tracking', async ({ page }) => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests performance monitoring and SLA compliance tracking'
    });

    // Configure SLA thresholds
    await helpers.navigateToMonitoring();
    await page.click('[data-testid="sla-configuration-button"]');
    await helpers.waitForModal('sla-config-modal');

    const slaTargets = [
      {
        metric: 'task_completion_time',
        target: '300', // 5 minutes
        description: 'Task completion SLA'
      },
      {
        metric: 'system_availability',
        target: '99.9',
        description: 'System availability SLA'
      },
      {
        metric: 'response_time_p95',
        target: '2000', // 2 seconds
        description: 'API response time SLA'
      }
    ];

    for (const sla of slaTargets) {
      await helpers.fillForm({
        'sla-metric': sla.metric,
        'sla-target': sla.target,
        'sla-description': sla.description
      });

      await page.click('[data-testid="add-sla-button"]');
    }

    await helpers.submitForm('save-sla-config-button');
    await helpers.waitForToast('SLA configuration saved');

    // Create performance test scenario
    const performanceAgents = [];
    for (let i = 0; i < 5; i++) {
      const agent = await helpers.createTestAgent({
        name: `Performance Agent ${i + 1}`,
        type: 'execution',
        capabilities: ['execution', 'performance_testing']
      });
      performanceAgents.push(agent);
    }

    // Execute performance tasks
    const performanceTasks = [];
    for (let i = 0; i < 20; i++) {
      const task = await helpers.createTestTask({
        title: `Performance Task ${i + 1}`,
        assignedAgent: performanceAgents[i % 5].data.id,
        priority: 'medium'
      });
      performanceTasks.push(task);

      // Simulate task execution with varying performance
      const completionTime = 180 + Math.random() * 240; // 3-7 minutes
      await helpers.apiRequest('POST', '/monitoring/metrics', {
        taskId: task.data.id,
        metric: 'task_completion_time',
        value: completionTime,
        timestamp: new Date().toISOString()
      });
    }

    // View SLA dashboard
    await page.click('[data-testid="sla-dashboard-button"]');
    await helpers.waitForLoader();

    // Verify SLA metrics
    const slaWidget = page.locator('[data-testid="sla-widget"]');
    await CustomAssertions.expectVisible(slaWidget);

    const taskCompletionSla = page.locator('[data-testid="sla-task_completion_time"]');
    await CustomAssertions.expectVisible(taskCompletionSla);

    // Check SLA compliance status
    const complianceStatus = page.locator('[data-testid="sla-compliance-status"]');
    await CustomAssertions.expectVisible(complianceStatus);

    // View detailed SLA report
    await page.click('[data-testid="generate-sla-report-button"]');
    await helpers.waitForModal('sla-report-modal');

    await page.selectOption('[data-testid="report-period"]', 'last_24_hours');
    await helpers.submitForm('generate-report-button');
    await helpers.waitForToast('SLA report generated');

    // Verify report contents
    const slaViolations = page.locator('[data-testid="sla-violations"]');
    await CustomAssertions.expectVisible(slaViolations);

    const compliancePercentage = page.locator('[data-testid="compliance-percentage"]');
    await CustomAssertions.expectVisible(compliancePercentage);
  });

  test('Monitoring alerting escalation and notification', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests alert escalation and multi-channel notification system'
    });

    // Configure escalation policies
    await helpers.navigateToMonitoring();
    await page.click('[data-testid="escalation-policies-button"]');
    await helpers.waitForModal('escalation-config-modal');

    await page.click('[data-testid="create-escalation-policy-button"]');
    await helpers.fillForm({
      'policy-name': 'Critical System Alerts',
      'policy-description': 'Escalation policy for critical system alerts'
    });

    // Configure escalation levels
    await page.click('[data-testid="add-escalation-level-button"]');
    await helpers.fillForm({
      'level-name': 'Level 1 - On-call Engineer',
      'delay-minutes': '0',
      'notification-channels': 'email,sms'
    });

    await page.click('[data-testid="add-escalation-level-button"]');
    await helpers.fillForm({
      'level-name-1': 'Level 2 - Team Lead',
      'delay-minutes-1': '15',
      'notification-channels-1': 'email,phone,slack'
    });

    await page.click('[data-testid="add-escalation-level-button"]');
    await helpers.fillForm({
      'level-name-2': 'Level 3 - Management',
      'delay-minutes-2': '30',
      'notification-channels-2': 'email,phone'
    });

    await helpers.submitForm('save-escalation-policy-button');
    await helpers.waitForToast('Escalation policy created');

    // Create critical alert to test escalation
    const criticalAgent = await helpers.createTestAgent({
      name: 'Critical System Agent',
      type: 'critical_system',
      capabilities: ['system_monitoring']
    });

    // Simulate critical system failure
    await helpers.apiRequest('POST', '/monitoring/metrics', {
      agentId: criticalAgent.data.id,
      metric: 'system_availability',
      value: 0, // Complete system failure
      timestamp: new Date().toISOString()
    });

    // Wait for alert generation and escalation
    await page.click('[data-testid="nav-alerts"]');
    await page.waitForTimeout(2000);
    await page.reload();
    await helpers.waitForTableData();

    const criticalAlert = page.locator('[data-testid="alert-critical"]');
    await CustomAssertions.expectVisible(criticalAlert);

    // View escalation status
    await helpers.clickTableRowAction('system_availability', 'view-escalation');
    await helpers.waitForModal('escalation-status-modal');

    // Verify escalation level 1 triggered
    const level1Status = page.locator('[data-testid="escalation-level-1"]');
    await CustomAssertions.expectText(level1Status, 'triggered');

    // Simulate no response to test level 2 escalation
    await page.waitForTimeout(1000); // Fast-forward for testing
    await helpers.apiRequest('POST', '/monitoring/escalation/advance', {
      alertId: 'system_availability_alert',
      reason: 'no_response'
    });

    await page.reload();
    const level2Status = page.locator('[data-testid="escalation-level-2"]');
    await CustomAssertions.expectText(level2Status, 'triggered');

    // Verify notification history
    await page.click('[data-testid="notification-history-tab"]');
    const notifications = page.locator('[data-testid="notification-entry"]');
    const notificationCount = await notifications.count();
    expect(notificationCount).toBeGreaterThan(0);

    // Acknowledge alert to stop escalation
    await page.click('[data-testid="acknowledge-escalation-button"]');
    await page.fill('[data-testid="acknowledgment-notes"]', 'System failure acknowledged. Engineering team investigating.');
    await helpers.submitForm('acknowledge-button');
    await helpers.waitForToast('Alert acknowledged and escalation stopped');
  });

  test('Monitoring data retention and historical analysis', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests monitoring data retention and historical trend analysis'
    });

    // Configure data retention policies
    await helpers.navigateToMonitoring();
    await page.click('[data-testid="data-retention-settings-button"]');
    await helpers.waitForModal('retention-settings-modal');

    await page.selectOption('[data-testid="metrics-retention"]', '90_days');
    await page.selectOption('[data-testid="alerts-retention"]', '180_days');
    await page.selectOption('[data-testid="events-retention"]', '30_days');

    await page.check('[data-testid="enable-data-compression"]');
    await page.check('[data-testid="enable-data-archiving"]');

    await helpers.submitForm('save-retention-settings-button');
    await helpers.waitForToast('Data retention settings saved');

    // Generate historical data
    const historicalAgent = await helpers.createTestAgent({
      name: 'Historical Data Agent',
      type: 'monitoring',
      capabilities: ['data_collection']
    });

    // Generate metrics over time periods
    const timeRanges = [
      { days: 1, interval: 3600 }, // Last 24 hours, hourly
      { days: 7, interval: 21600 }, // Last week, 6 hourly
      { days: 30, interval: 86400 } // Last month, daily
    ];

    for (const range of timeRanges) {
      const pointCount = (range.days * 86400) / range.interval;

      for (let i = 0; i < pointCount; i++) {
        const timestamp = new Date(Date.now() - i * range.interval * 1000);

        await helpers.apiRequest('POST', '/monitoring/metrics/bulk', {
          agentId: historicalAgent.data.id,
          metrics: [
            {
              metric: 'cpu_usage_percent',
              value: 30 + Math.sin(i * 0.1) * 20 + Math.random() * 10,
              timestamp: timestamp.toISOString()
            },
            {
              metric: 'memory_usage_percent',
              value: 50 + Math.cos(i * 0.15) * 15 + Math.random() * 8,
              timestamp: timestamp.toISOString()
            }
          ]
        });
      }
    }

    // Access historical analysis dashboard
    await page.click('[data-testid="historical-analysis-button"]');
    await helpers.waitForLoader();

    // Test different time range views
    const timeRangeSelector = page.locator('[data-testid="time-range-selector"]');
    await timeRangeSelector.selectOption('24h');
    await helpers.waitForLoader();

    const hourlyChart = page.locator('[data-testid="hourly-metrics-chart"]');
    await CustomAssertions.expectVisible(hourlyChart);

    await timeRangeSelector.selectOption('7d');
    await helpers.waitForLoader();

    const weeklyChart = page.locator('[data-testid="weekly-metrics-chart"]');
    await CustomAssertions.expectVisible(weeklyChart);

    await timeRangeSelector.selectOption('30d');
    await helpers.waitForLoader();

    const monthlyChart = page.locator('[data-testid="monthly-metrics-chart"]');
    await CustomAssertions.expectVisible(monthlyChart);

    // Test trend analysis
    await page.click('[data-testid="trend-analysis-button"]');
    await helpers.waitForModal('trend-analysis-modal');

    await page.selectOption('[data-testid="trend-metric"]', 'cpu_usage_percent');
    await page.selectOption('[data-testid="trend-period"]', '7d');
    await helpers.submitForm('analyze-trend-button');

    await helpers.waitForLoader();

    // Verify trend analysis results
    const trendDirection = page.locator('[data-testid="trend-direction"]');
    await CustomAssertions.expectVisible(trendDirection);

    const trendPercentage = page.locator('[data-testid="trend-percentage"]');
    await CustomAssertions.expectVisible(trendPercentage);

    const seasonalityIndicator = page.locator('[data-testid="seasonality-indicator"]');
    await CustomAssertions.expectVisible(seasonalityIndicator);

    // Generate historical report
    await page.click('[data-testid="generate-historical-report-button"]');
    await helpers.waitForModal('historical-report-modal');

    await helpers.fillForm({
      'report-title': 'Monthly Performance Analysis',
      'report-description': 'Comprehensive analysis of system performance over the last month'
    });

    await page.check('[data-testid="include-trend-analysis"]');
    await page.check('[data-testid="include-anomaly-detection"]');
    await page.check('[data-testid="include-forecasting"]');

    await helpers.submitForm('generate-historical-report-button');
    await helpers.waitForToast('Historical report generated');

    const reportDownload = page.locator('[data-testid="download-historical-report-button"]');
    await CustomAssertions.expectVisible(reportDownload);
  });

  test('Monitoring system performance under load', async ({ page }) => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests monitoring system performance under high metric load'
    });

    // Create multiple monitored entities
    const monitoredAgents = [];
    for (let i = 0; i < 50; i++) {
      const agent = await helpers.createTestAgent({
        name: `Load Test Agent ${i + 1}`,
        type: 'execution',
        capabilities: ['execution']
      });
      monitoredAgents.push(agent);
    }

    // Measure monitoring system performance
    const startTime = Date.now();

    // Generate high-volume metrics
    const metricsCount = 1000;
    const batchSize = 50;

    for (let batch = 0; batch < metricsCount / batchSize; batch++) {
      const batchMetrics = [];

      for (let i = 0; i < batchSize; i++) {
        const agent = monitoredAgents[Math.floor(Math.random() * monitoredAgents.length)];
        batchMetrics.push({
          agentId: agent.data.id,
          metric: 'cpu_usage_percent',
          value: Math.random() * 100,
          timestamp: new Date().toISOString()
        });
      }

      await helpers.apiRequest('POST', '/monitoring/metrics/batch', {
        metrics: batchMetrics
      });
    }

    const metricsIngestionTime = Date.now() - startTime;

    // Navigate to monitoring dashboard and measure response time
    const dashboardStartTime = Date.now();
    await helpers.navigateToMonitoring();
    await helpers.waitForLoader();
    const dashboardLoadTime = Date.now() - dashboardStartTime;

    // Verify dashboard performance
    CustomAssertions.expectPerformance(dashboardLoadTime, 5000); // 5 seconds max

    // Test real-time updates performance
    const realtimeStartTime = Date.now();
    await page.click('[data-testid="real-time-dashboard-button"]');
    await helpers.waitForLoader();
    const realtimeLoadTime = Date.now() - realtimeStartTime;

    CustomAssertions.expectPerformance(realtimeLoadTime, 3000); // 3 seconds max

    // Verify metrics processing performance
    CustomAssertions.expectPerformance(metricsIngestionTime, 30000); // 30 seconds max for 1000 metrics

    console.log(`Monitoring performance metrics:
      Metrics ingestion: ${metricsIngestionTime}ms for ${metricsCount} metrics
      Dashboard load: ${dashboardLoadTime}ms
      Real-time dashboard: ${realtimeLoadTime}ms
      Agents monitored: ${monitoredAgents.length}`);

    // Verify all agents are visible in monitoring
    await page.click('[data-testid="monitored-entities-tab"]');
    await helpers.waitForTableData();

    const monitoredEntityRows = page.locator('[data-testid="monitored-entity-row"]');
    const entityCount = await monitoredEntityRows.count();
    expect(entityCount).toBe(monitoredAgents.length);
  });
});