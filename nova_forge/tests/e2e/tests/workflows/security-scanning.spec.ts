import { test, expect } from '@playwright/test';
import { TestHelpers, CustomAssertions, TEST_CONSTANTS } from '../../utils/test-helpers';

test.describe('Security Scanning and Compliance Workflow', () => {
  let helpers: TestHelpers;

  test.beforeEach(async ({ page, baseURL }) => {
    helpers = new TestHelpers(page, baseURL, process.env.API_URL || 'http://localhost:8000');
    await helpers.loginAsAdmin();
  });

  test.afterEach(async () => {
    await helpers.cleanupTestData();
  });

  test('Complete security scanning workflow - Agent vulnerability assessment', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests complete security scanning workflow for agent vulnerability assessment'
    });

    // Step 1: Navigate to security dashboard
    await page.click('[data-testid="nav-security"]');
    await page.waitForURL('/security/dashboard');

    // Step 2: Create security scanning profile
    await page.click('[data-testid="create-scan-profile-button"]');
    await helpers.waitForModal('create-scan-profile-modal');

    const scanProfile = {
      name: 'Agent Vulnerability Scan',
      description: 'Comprehensive vulnerability scan for agents',
      scanType: 'vulnerability_assessment',
      scope: 'agents',
      severity: 'medium'
    };

    await helpers.fillForm({
      'profile-name': scanProfile.name,
      'profile-description': scanProfile.description,
      'scan-type': scanProfile.scanType,
      'scan-scope': scanProfile.scope,
      'min-severity': scanProfile.severity
    });

    // Configure scan parameters
    await page.check('[data-testid="check-code-vulnerabilities"]');
    await page.check('[data-testid="check-dependency-vulnerabilities"]');
    await page.check('[data-testid="check-configuration-issues"]');
    await page.check('[data-testid="check-access-permissions"]');

    await helpers.submitForm('create-profile-button');
    await helpers.waitForToast('Scan profile created successfully');

    // Step 3: Create test agents with various security issues
    const vulnerableAgent = await helpers.createTestAgent({
      name: 'Vulnerable Test Agent',
      type: 'execution',
      capabilities: ['execution'],
      securityConfig: {
        encryptionEnabled: false,
        accessLogging: false,
        dependencyVersions: {
          'vulnerable-lib': '1.0.0' // Known vulnerable version
        }
      }
    });

    const secureAgent = await helpers.createTestAgent({
      name: 'Secure Test Agent',
      type: 'monitoring',
      capabilities: ['monitoring'],
      securityConfig: {
        encryptionEnabled: true,
        accessLogging: true,
        dependencyVersions: {
          'secure-lib': '2.5.0' // Latest secure version
        }
      }
    });

    // Step 4: Initiate security scan
    await page.click('[data-testid="initiate-scan-button"]');
    await helpers.waitForModal('initiate-scan-modal');

    await page.selectOption('[data-testid="scan-profile-selector"]', scanProfile.name);
    await page.check(`[data-testid="agent-${vulnerableAgent.data.id}"]`);
    await page.check(`[data-testid="agent-${secureAgent.data.id}"]`);

    await helpers.submitForm('start-scan-button');
    await helpers.waitForToast('Security scan initiated');

    // Step 5: Monitor scan progress
    await page.click('[data-testid="nav-scan-results"]');
    await helpers.waitForTableData();

    // Wait for scan completion
    let scanStatus = 'running';
    let attempts = 0;
    while (scanStatus === 'running' && attempts < 10) {
      await page.waitForTimeout(3000);
      await page.reload();
      await helpers.waitForTableData();

      const scanRow = await helpers.getTableRowByText(scanProfile.name);
      const statusCell = scanRow.locator('[data-testid="scan-status"]');
      scanStatus = await statusCell.textContent();
      attempts++;
    }

    expect(scanStatus).toBe('completed');

    // Step 6: Review scan results
    await helpers.clickTableRowAction(scanProfile.name, 'view-results');
    await helpers.waitForModal('scan-results-modal');

    // Verify vulnerability detection
    const vulnerabilityList = page.locator('[data-testid="vulnerability-list"] li');
    const vulnerabilityCount = await vulnerabilityList.count();
    expect(vulnerabilityCount).toBeGreaterThan(0);

    // Check specific vulnerabilities
    const encryptionVuln = page.locator('[data-testid="vuln-encryption-disabled"]');
    await CustomAssertions.expectVisible(encryptionVuln);
    await CustomAssertions.expectText(encryptionVuln, 'Vulnerable Test Agent');

    const dependencyVuln = page.locator('[data-testid="vuln-vulnerable-dependency"]');
    await CustomAssertions.expectVisible(dependencyVuln);

    // Step 7: Generate remediation plan
    await page.click('[data-testid="generate-remediation-button"]');
    await helpers.waitForToast('Remediation plan generated');

    const remediationPlan = page.locator('[data-testid="remediation-plan"]');
    await CustomAssertions.expectVisible(remediationPlan);

    // Verify remediation steps
    const remediationSteps = page.locator('[data-testid="remediation-step"]');
    const stepCount = await remediationSteps.count();
    expect(stepCount).toBeGreaterThan(0);

    // Step 8: Apply automatic remediations
    await page.click('[data-testid="apply-auto-remediation-button"]');
    await helpers.waitForModal('confirm-remediation-modal');

    await page.check('[data-testid="remediate-encryption"]');
    await page.check('[data-testid="remediate-logging"]');

    await helpers.submitForm('confirm-remediation-button');
    await helpers.waitForToast('Automatic remediations applied');

    // Step 9: Verify remediation success
    await page.waitForTimeout(2000);
    await page.click('[data-testid="rescan-button"]');
    await helpers.waitForToast('Rescan initiated');

    // Wait for rescan completion
    await page.waitForTimeout(5000);
    await page.reload();

    const updatedResults = page.locator('[data-testid="vulnerability-count"]');
    const updatedCount = parseInt(await updatedResults.textContent());
    expect(updatedCount).toBeLessThan(vulnerabilityCount);
  });

  test('Security compliance monitoring - Real-time threat detection', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests real-time security threat detection and response'
    });

    // Setup security monitoring
    await page.click('[data-testid="nav-security"]');
    await page.click('[data-testid="nav-threat-monitoring"]');

    // Configure threat detection rules
    await page.click('[data-testid="configure-threat-detection-button"]');
    await helpers.waitForModal('threat-detection-config-modal');

    await page.check('[data-testid="enable-anomaly-detection"]');
    await page.check('[data-testid="enable-behavioral-analysis"]');
    await page.check('[data-testid="enable-communication-monitoring"]');

    // Set sensitivity levels
    await page.selectOption('[data-testid="anomaly-sensitivity"]', 'high');
    await page.selectOption('[data-testid="behavior-sensitivity"]', 'medium');

    await helpers.submitForm('save-config-button');
    await helpers.waitForToast('Threat detection configured');

    // Create agent with suspicious behavior
    const suspiciousAgent = await helpers.createTestAgent({
      name: 'Suspicious Test Agent',
      type: 'execution',
      capabilities: ['execution', 'network_access']
    });

    // Simulate suspicious activities via API
    const suspiciousActivities = [
      {
        type: 'unusual_network_access',
        agent: suspiciousAgent.data.id,
        details: 'Accessing external IP addresses not in whitelist'
      },
      {
        type: 'excessive_resource_usage',
        agent: suspiciousAgent.data.id,
        details: 'CPU usage spike to 98% for extended period'
      },
      {
        type: 'unauthorized_file_access',
        agent: suspiciousAgent.data.id,
        details: 'Attempting to access system configuration files'
      }
    ];

    for (const activity of suspiciousActivities) {
      await helpers.apiRequest('POST', '/security/events', activity);
    }

    // Monitor threat detection
    await page.waitForTimeout(3000);
    await page.reload();
    await helpers.waitForTableData();

    // Verify threat alerts
    const threatAlerts = page.locator('[data-testid="threat-alert"]');
    const alertCount = await threatAlerts.count();
    expect(alertCount).toBeGreaterThanOrEqual(3);

    // Review first threat alert
    await page.click('[data-testid="threat-alert"]:first-child');
    await helpers.waitForModal('threat-details-modal');

    await CustomAssertions.expectText(
      page.locator('[data-testid="threat-agent"]'),
      'Suspicious Test Agent'
    );

    const threatSeverity = page.locator('[data-testid="threat-severity"]');
    await CustomAssertions.expectVisible(threatSeverity);

    // Execute security response
    await page.selectOption('[data-testid="response-action"]', 'quarantine_agent');
    await page.fill('[data-testid="response-notes"]', 'Agent quarantined due to suspicious network access');

    await helpers.submitForm('execute-response-button');
    await helpers.waitForToast('Security response executed');

    // Verify agent quarantine
    await helpers.navigateToAgents();
    await helpers.waitForTableData();
    const agentRow = await helpers.getTableRowByText('Suspicious Test Agent');
    await CustomAssertions.expectText(agentRow, 'quarantined');
  });

  test('Security audit trail and forensics', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests security audit trail generation and forensic analysis'
    });

    // Enable comprehensive audit logging
    await page.click('[data-testid="nav-security"]');
    await page.click('[data-testid="nav-audit-settings"]');

    await page.check('[data-testid="log-agent-actions"]');
    await page.check('[data-testid="log-task-execution"]');
    await page.check('[data-testid="log-data-access"]');
    await page.check('[data-testid="log-authentication"]');
    await page.check('[data-testid="log-policy-enforcement"]');

    await page.selectOption('[data-testid="audit-retention"]', '90_days');
    await page.check('[data-testid="enable-tamper-detection"]');

    await helpers.submitForm('save-audit-settings-button');
    await helpers.waitForToast('Audit settings saved');

    // Create test scenario with multiple security events
    const testAgent = await helpers.createTestAgent({
      name: 'Audit Test Agent',
      type: 'execution',
      capabilities: ['execution', 'data_processing']
    });

    // Generate audit events
    const auditEvents = [
      {
        event: 'agent_authentication',
        agent: testAgent.data.id,
        timestamp: new Date().toISOString(),
        success: true
      },
      {
        event: 'task_execution_start',
        agent: testAgent.data.id,
        taskId: 'audit-test-task-1',
        timestamp: new Date().toISOString()
      },
      {
        event: 'sensitive_data_access',
        agent: testAgent.data.id,
        dataType: 'customer_records',
        timestamp: new Date().toISOString()
      },
      {
        event: 'policy_violation_attempt',
        agent: testAgent.data.id,
        policyId: 'data-access-policy',
        blocked: true,
        timestamp: new Date().toISOString()
      }
    ];

    for (const event of auditEvents) {
      await helpers.apiRequest('POST', '/security/audit', event);
    }

    // Access audit trail
    await page.click('[data-testid="nav-audit-trail"]');
    await helpers.waitForTableData();

    // Search for specific agent events
    await page.fill('[data-testid="audit-search"]', testAgent.data.id);
    await page.click('[data-testid="search-button"]');
    await helpers.waitForTableData();

    // Verify audit entries
    const auditEntries = page.locator('[data-testid="audit-entry"]');
    const entryCount = await auditEntries.count();
    expect(entryCount).toBe(4);

    // Review detailed audit entry
    await page.click('[data-testid="audit-entry"]:first-child');
    await helpers.waitForModal('audit-details-modal');

    await CustomAssertions.expectVisible(page.locator('[data-testid="audit-timestamp"]'));
    await CustomAssertions.expectVisible(page.locator('[data-testid="audit-agent-id"]'));
    await CustomAssertions.expectVisible(page.locator('[data-testid="audit-event-type"]'));

    // Generate forensic report
    await page.click('[data-testid="close-modal"]');
    await page.click('[data-testid="generate-forensic-report-button"]');
    await helpers.waitForModal('forensic-report-modal');

    await page.fill('[data-testid="report-title"]', 'Security Audit Analysis');
    await page.fill('[data-testid="report-description"]', 'Forensic analysis of agent security events');

    await page.check('[data-testid="include-timeline"]');
    await page.check('[data-testid="include-risk-analysis"]');
    await page.check('[data-testid="include-recommendations"]');

    await helpers.submitForm('generate-report-button');
    await helpers.waitForToast('Forensic report generated');

    // Verify report contents
    const reportTimeline = page.locator('[data-testid="report-timeline"]');
    await CustomAssertions.expectVisible(reportTimeline);

    const riskAnalysis = page.locator('[data-testid="risk-analysis"]');
    await CustomAssertions.expectVisible(riskAnalysis);

    const recommendations = page.locator('[data-testid="security-recommendations"]');
    await CustomAssertions.expectVisible(recommendations);
  });

  test('Security penetration testing simulation', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests automated security penetration testing capabilities'
    });

    // Setup penetration testing environment
    await page.click('[data-testid="nav-security"]');
    await page.click('[data-testid="nav-penetration-testing"]');

    await page.click('[data-testid="create-pentest-session-button"]');
    await helpers.waitForModal('pentest-session-modal');

    const pentestConfig = {
      name: 'Automated Security Assessment',
      description: 'Comprehensive penetration test of Nova Forge platform',
      scope: 'platform',
      intensity: 'medium'
    };

    await helpers.fillForm({
      'pentest-name': pentestConfig.name,
      'pentest-description': pentestConfig.description,
      'pentest-scope': pentestConfig.scope,
      'test-intensity': pentestConfig.intensity
    });

    // Configure test scenarios
    await page.check('[data-testid="test-authentication-bypass"]');
    await page.check('[data-testid="test-privilege-escalation"]');
    await page.check('[data-testid="test-data-exfiltration"]');
    await page.check('[data-testid="test-injection-attacks"]');
    await page.check('[data-testid="test-session-hijacking"]');

    // Set safety constraints
    await page.check('[data-testid="enable-safe-mode"]');
    await page.fill('[data-testid="max-test-duration"]', '30'); // 30 minutes
    await page.check('[data-testid="auto-rollback-changes"]');

    await helpers.submitForm('start-pentest-button');
    await helpers.waitForToast('Penetration test session started');

    // Monitor penetration test progress
    await helpers.waitForTableData();
    const pentestRow = await helpers.getTableRowByText(pentestConfig.name);

    // Wait for test completion
    let testStatus = 'running';
    let attempts = 0;
    while (testStatus === 'running' && attempts < 20) {
      await page.waitForTimeout(5000);
      await page.reload();
      await helpers.waitForTableData();

      const statusCell = pentestRow.locator('[data-testid="pentest-status"]');
      testStatus = await statusCell.textContent();
      attempts++;
    }

    expect(testStatus).toBe('completed');

    // Review penetration test results
    await helpers.clickTableRowAction(pentestConfig.name, 'view-results');
    await helpers.waitForModal('pentest-results-modal');

    // Verify test scenarios executed
    const executedTests = page.locator('[data-testid="executed-test"]');
    const testCount = await executedTests.count();
    expect(testCount).toBe(5);

    // Check for discovered vulnerabilities
    const discoveredVulns = page.locator('[data-testid="discovered-vulnerability"]');
    await CustomAssertions.expectVisible(discoveredVulns);

    // Review security score
    const securityScore = page.locator('[data-testid="security-score"]');
    await CustomAssertions.expectVisible(securityScore);

    const scoreValue = parseInt(await securityScore.textContent());
    expect(scoreValue).toBeGreaterThan(0);
    expect(scoreValue).toBeLessThanOrEqual(100);

    // Generate penetration test report
    await page.click('[data-testid="generate-pentest-report-button"]');
    await helpers.waitForToast('Penetration test report generated');

    const reportDownload = page.locator('[data-testid="download-report-button"]');
    await CustomAssertions.expectVisible(reportDownload);
  });

  test('Security incident response workflow', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests security incident response and escalation workflow'
    });

    // Setup incident response team
    await page.click('[data-testid="nav-security"]');
    await page.click('[data-testid="nav-incident-response"]');

    await page.click('[data-testid="configure-response-team-button"]');
    await helpers.waitForModal('response-team-config-modal');

    // Add incident response team members
    await page.click('[data-testid="add-team-member-button"]');
    await helpers.fillForm({
      'member-role': 'incident_commander',
      'member-email': 'security-lead@test.nova-forge.com',
      'member-phone': '+1-555-0101'
    });

    await page.click('[data-testid="add-team-member-button"]');
    await helpers.fillForm({
      'member-role-1': 'security_analyst',
      'member-email-1': 'analyst@test.nova-forge.com',
      'member-phone-1': '+1-555-0102'
    });

    await helpers.submitForm('save-team-config-button');
    await helpers.waitForToast('Incident response team configured');

    // Simulate security incident
    const incidentData = {
      type: 'data_breach_attempt',
      severity: 'high',
      source: 'external',
      details: 'Unauthorized access attempt to customer database',
      affectedSystems: ['customer-db', 'api-gateway'],
      timestamp: new Date().toISOString()
    };

    await helpers.apiRequest('POST', '/security/incidents', incidentData);

    // Verify incident detection and alert
    await page.waitForTimeout(2000);
    await page.reload();
    await helpers.waitForTableData();

    const incidentRow = await helpers.getTableRowByText('data_breach_attempt');
    await CustomAssertions.expectVisible(incidentRow);
    await CustomAssertions.expectText(incidentRow, 'high');

    // Initiate incident response
    await helpers.clickTableRowAction('data_breach_attempt', 'respond-to-incident');
    await helpers.waitForModal('incident-response-modal');

    // Verify incident details
    await CustomAssertions.expectText(
      page.locator('[data-testid="incident-severity"]'),
      'high'
    );

    const affectedSystems = page.locator('[data-testid="affected-system"]');
    await CustomAssertions.expectCount(affectedSystems, 2);

    // Execute initial response actions
    await page.check('[data-testid="isolate-affected-systems"]');
    await page.check('[data-testid="preserve-evidence"]');
    await page.check('[data-testid="notify-stakeholders"]');

    await page.fill('[data-testid="response-notes"]', 'Isolating systems and preserving evidence. Full investigation initiated.');

    await helpers.submitForm('execute-response-button');
    await helpers.waitForToast('Initial response actions executed');

    // Track incident investigation
    await page.click('[data-testid="track-investigation-button"]');
    await helpers.waitForModal('investigation-tracker-modal');

    // Add investigation milestones
    await page.click('[data-testid="add-milestone-button"]');
    await helpers.fillForm({
      'milestone-title': 'Forensic Analysis Complete',
      'milestone-description': 'Complete forensic analysis of affected systems',
      'milestone-due-date': '2024-12-31'
    });

    await page.click('[data-testid="add-milestone-button"]');
    await helpers.fillForm({
      'milestone-title-1': 'Security Patches Applied',
      'milestone-description-1': 'Apply security patches to prevent future incidents',
      'milestone-due-date-1': '2024-12-31'
    });

    await helpers.submitForm('save-milestones-button');
    await helpers.waitForToast('Investigation milestones created');

    // Generate incident report
    await page.click('[data-testid="generate-incident-report-button"]');
    await helpers.waitForModal('incident-report-modal');

    await helpers.fillForm({
      'report-executive-summary': 'High-severity data breach attempt detected and contained within 15 minutes.',
      'report-root-cause': 'Vulnerability in API authentication mechanism',
      'report-remediation': 'Immediate isolation of affected systems and implementation of additional security controls'
    });

    await helpers.submitForm('generate-report-button');
    await helpers.waitForToast('Incident report generated');

    // Close incident
    await page.click('[data-testid="close-incident-button"]');
    await helpers.waitForModal('close-incident-modal');

    await page.selectOption('[data-testid="closure-reason"]', 'resolved');
    await page.fill('[data-testid="closure-summary']', 'Incident successfully contained and resolved. Security measures enhanced.');

    await helpers.submitForm('close-incident-button');
    await helpers.waitForToast('Incident closed successfully');

    // Verify incident closure
    const closedIncidentRow = await helpers.getTableRowByText('data_breach_attempt');
    await CustomAssertions.expectText(closedIncidentRow, 'closed');
  });

  test('Security performance benchmarks', async ({ page }) => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests security scanning and monitoring performance benchmarks'
    });

    // Measure security scan performance
    const startTime = Date.now();

    // Create multiple agents for scanning
    const agents = [];
    for (let i = 0; i < 10; i++) {
      const agent = await helpers.createTestAgent({
        name: `Performance Test Agent ${i}`,
        type: 'execution',
        capabilities: ['execution']
      });
      agents.push(agent);
    }

    const agentCreationTime = Date.now() - startTime;

    // Execute bulk security scan
    const scanStartTime = Date.now();

    await page.click('[data-testid="nav-security"]');
    await page.click('[data-testid="bulk-scan-button"]');
    await helpers.waitForModal('bulk-scan-modal');

    // Select all agents
    await page.check('[data-testid="select-all-agents"]');
    await page.selectOption('[data-testid="scan-type"]', 'quick_scan');

    await helpers.submitForm('start-bulk-scan-button');
    await helpers.waitForToast('Bulk scan initiated');

    // Wait for scan completion
    await page.click('[data-testid="nav-scan-results"]');
    let allScansComplete = false;
    let scanAttempts = 0;

    while (!allScansComplete && scanAttempts < 20) {
      await page.waitForTimeout(3000);
      await page.reload();
      await helpers.waitForTableData();

      const runningScans = page.locator('[data-testid="scan-status"]:has-text("running")');
      const runningCount = await runningScans.count();
      allScansComplete = runningCount === 0;
      scanAttempts++;
    }

    const totalScanTime = Date.now() - scanStartTime;

    // Verify performance metrics
    CustomAssertions.expectPerformance(agentCreationTime, 10000); // 10 seconds max
    CustomAssertions.expectPerformance(totalScanTime, 60000); // 60 seconds max for bulk scan

    // Measure threat detection latency
    const threatStartTime = Date.now();

    // Generate security event
    await helpers.apiRequest('POST', '/security/events', {
      type: 'suspicious_activity',
      agent: agents[0].data.id,
      severity: 'medium'
    });

    // Check detection latency
    await page.click('[data-testid="nav-threat-monitoring"]');

    let threatDetected = false;
    let detectionAttempts = 0;
    while (!threatDetected && detectionAttempts < 10) {
      await page.waitForTimeout(1000);
      await page.reload();

      const threatAlerts = page.locator('[data-testid="threat-alert"]');
      const alertCount = await threatAlerts.count();
      threatDetected = alertCount > 0;
      detectionAttempts++;
    }

    const detectionLatency = Date.now() - threatStartTime;
    CustomAssertions.expectPerformance(detectionLatency, 5000); // 5 seconds max

    console.log(`Security performance metrics:
      Agent creation: ${agentCreationTime}ms for 10 agents
      Bulk scan: ${totalScanTime}ms for 10 agents
      Threat detection latency: ${detectionLatency}ms`);
  });
});