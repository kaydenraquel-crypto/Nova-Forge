import { test, expect } from '@playwright/test';
import { TestHelpers, CustomAssertions, TEST_CONSTANTS } from '../../utils/test-helpers';

test.describe('Policy Approval and Governance Workflow', () => {
  let helpers: TestHelpers;

  test.beforeEach(async ({ page, baseURL }) => {
    helpers = new TestHelpers(page, baseURL, process.env.API_URL || 'http://localhost:8000');
    await helpers.loginAsAdmin();
  });

  test.afterEach(async () => {
    await helpers.cleanupTestData();
  });

  test('Complete policy creation and approval workflow', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests complete policy creation, review, and approval process'
    });

    // Step 1: Navigate to governance section
    await page.click('[data-testid="nav-governance"]');
    await page.waitForURL('/governance/policies');

    // Step 2: Create new policy
    await page.click('[data-testid="create-policy-button"]');
    await helpers.waitForModal('create-policy-modal');

    const policyData = {
      name: 'Test Security Policy',
      description: 'Comprehensive security policy for E2E testing',
      category: 'security',
      scope: 'global',
      priority: 'high'
    };

    await helpers.fillForm({
      'policy-name': policyData.name,
      'policy-description': policyData.description,
      'policy-category': policyData.category,
      'policy-scope': policyData.scope,
      'policy-priority': policyData.priority
    });

    // Step 3: Define policy rules
    await page.click('[data-testid="add-rule-button"]');
    await helpers.fillForm({
      'rule-condition': 'agent.type == "external"',
      'rule-action': 'require_approval',
      'rule-description': 'External agents require approval for all actions'
    });

    await page.click('[data-testid="add-rule-button"]');
    await helpers.fillForm({
      'rule-condition-1': 'task.priority == "critical"',
      'rule-action-1': 'multi_approval',
      'rule-description-1': 'Critical tasks require multiple approvals'
    });

    // Step 4: Set approval workflow
    await page.click('[data-testid="approval-settings-tab"]');
    await page.selectOption('[data-testid="approval-type"]', 'sequential');
    await page.fill('[data-testid="min-approvers"]', '2');
    await page.check('[data-testid="require-admin-approval"]');

    // Add approvers
    await page.click('[data-testid="add-approver-button"]');
    await page.selectOption('[data-testid="approver-role"]', 'security_officer');
    await page.click('[data-testid="add-approver-button"]');
    await page.selectOption('[data-testid="approver-role-1"]', 'system_admin');

    // Step 5: Submit policy for review
    await helpers.submitForm('submit-policy-button');
    await helpers.waitForToast('Policy submitted for review');

    // Step 6: Verify policy appears in pending state
    await helpers.waitForTableData();
    const policyRow = await helpers.getTableRowByText(policyData.name);
    await CustomAssertions.expectVisible(policyRow);
    await CustomAssertions.expectText(policyRow, 'pending_review');

    // Step 7: Review policy as security officer
    await helpers.logout();
    await helpers.login('security@test.nova-forge.com', 'security123');

    await page.click('[data-testid="nav-governance"]');
    await page.click('[data-testid="nav-policy-reviews"]');

    await helpers.waitForTableData();
    const reviewRow = await helpers.getTableRowByText(policyData.name);
    await helpers.clickTableRowAction(policyData.name, 'review-policy');

    await helpers.waitForModal('policy-review-modal');

    // Review policy details
    await CustomAssertions.expectText(
      page.locator('[data-testid="policy-name-display"]'),
      policyData.name
    );
    await CustomAssertions.expectText(
      page.locator('[data-testid="policy-rules-count"]'),
      '2'
    );

    // Add review comments
    await page.fill('[data-testid="review-comments"]', 'Security rules look comprehensive. Approved with minor suggestions.');
    await page.selectOption('[data-testid="review-decision"]', 'approved');
    await helpers.submitForm('submit-review-button');
    await helpers.waitForToast('Review submitted successfully');

    // Step 8: Review policy as system admin
    await helpers.logout();
    await helpers.login('admin@test.nova-forge.com', 'admin123');

    await page.click('[data-testid="nav-governance"]');
    await page.click('[data-testid="nav-policy-reviews"]');

    await helpers.clickTableRowAction(policyData.name, 'review-policy');
    await helpers.waitForModal('policy-review-modal');

    await page.fill('[data-testid="review-comments"]', 'Approved. Policy meets all administrative requirements.');
    await page.selectOption('[data-testid="review-decision"]', 'approved');
    await helpers.submitForm('submit-review-button');
    await helpers.waitForToast('Review submitted successfully');

    // Step 9: Verify policy approval and activation
    await page.click('[data-testid="nav-policies"]');
    await helpers.waitForTableData();
    const approvedRow = await helpers.getTableRowByText(policyData.name);
    await CustomAssertions.expectText(approvedRow, 'active');

    // Step 10: Test policy enforcement
    const testAgent = await helpers.createTestAgent({
      name: 'External Test Agent',
      type: 'external',
      capabilities: ['testing'],
      status: 'pending'
    });

    // Create task that should trigger policy
    const testTask = await helpers.createTestTask({
      title: 'Policy Test Task',
      description: 'Task to test policy enforcement',
      priority: 'critical',
      assignedAgent: testAgent.data.id
    });

    // Verify policy enforcement
    await helpers.navigateToTasks();
    await helpers.waitForTableData();
    const taskRow = await helpers.getTableRowByText('Policy Test Task');
    await CustomAssertions.expectText(taskRow, 'pending_approval');
  });

  test('Policy rejection and revision workflow', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests policy rejection and revision workflow'
    });

    // Create policy with intentional issues
    await page.click('[data-testid="nav-governance"]');
    await page.waitForURL('/governance/policies');

    await page.click('[data-testid="create-policy-button"]');
    await helpers.waitForModal('create-policy-modal');

    const flawedPolicy = {
      name: 'Flawed Test Policy',
      description: 'Policy with intentional flaws for testing rejection',
      category: 'operational',
      scope: 'limited',
      priority: 'low'
    };

    await helpers.fillForm({
      'policy-name': flawedPolicy.name,
      'policy-description': flawedPolicy.description,
      'policy-category': flawedPolicy.category,
      'policy-scope': flawedPolicy.scope,
      'policy-priority': flawedPolicy.priority
    });

    // Add problematic rule
    await page.click('[data-testid="add-rule-button"]');
    await helpers.fillForm({
      'rule-condition': 'true',
      'rule-action': 'deny_all',
      'rule-description': 'Overly restrictive rule that blocks everything'
    });

    await helpers.submitForm('submit-policy-button');
    await helpers.waitForToast('Policy submitted for review');

    // Review and reject as security officer
    await helpers.logout();
    await helpers.login('security@test.nova-forge.com', 'security123');

    await page.click('[data-testid="nav-governance"]');
    await page.click('[data-testid="nav-policy-reviews"]');

    await helpers.clickTableRowAction(flawedPolicy.name, 'review-policy');
    await helpers.waitForModal('policy-review-modal');

    await page.fill('[data-testid="review-comments"]', 'Policy is too restrictive. The rule "deny_all" would block legitimate operations. Please revise.');
    await page.selectOption('[data-testid="review-decision"]', 'rejected');
    await helpers.submitForm('submit-review-button');
    await helpers.waitForToast('Review submitted successfully');

    // Verify rejection status
    await page.click('[data-testid="nav-policies"]');
    await helpers.waitForTableData();
    const rejectedRow = await helpers.getTableRowByText(flawedPolicy.name);
    await CustomAssertions.expectText(rejectedRow, 'rejected');

    // Revise policy as original creator
    await helpers.logout();
    await helpers.loginAsAdmin();

    await page.click('[data-testid="nav-governance"]');
    await helpers.clickTableRowAction(flawedPolicy.name, 'revise-policy');
    await helpers.waitForModal('revise-policy-modal');

    // Fix the problematic rule
    await page.fill('[data-testid="rule-condition-0"]', 'agent.reputation < 0.5');
    await page.fill('[data-testid="rule-action-0"]', 'require_supervision');
    await page.fill('[data-testid="rule-description-0"]', 'Low reputation agents require supervision');

    await helpers.submitForm('resubmit-policy-button');
    await helpers.waitForToast('Policy revised and resubmitted');

    // Verify resubmission
    const resubmittedRow = await helpers.getTableRowByText(flawedPolicy.name);
    await CustomAssertions.expectText(resubmittedRow, 'pending_review');
  });

  test('Policy version management and rollback', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests policy versioning and rollback capabilities'
    });

    // Create and approve initial policy version
    await page.click('[data-testid="nav-governance"]');
    await page.click('[data-testid="create-policy-button"]');
    await helpers.waitForModal('create-policy-modal');

    const policyData = {
      name: 'Versioning Test Policy',
      description: 'Policy for testing version management',
      category: 'operational'
    };

    await helpers.fillForm({
      'policy-name': policyData.name,
      'policy-description': policyData.description,
      'policy-category': policyData.category
    });

    await page.click('[data-testid="add-rule-button"]');
    await helpers.fillForm({
      'rule-condition': 'task.duration > 3600',
      'rule-action': 'require_approval',
      'rule-description': 'Long running tasks require approval'
    });

    await helpers.submitForm('submit-policy-button');
    await helpers.waitForToast('Policy submitted for review');

    // Fast-track approval via API
    const policyResponse = await helpers.apiRequest('GET', '/policies?name=' + encodeURIComponent(policyData.name));
    const policyId = policyResponse.data[0].id;

    await helpers.apiRequest('POST', `/policies/${policyId}/approve`, {
      reviewerId: 'auto-test',
      comments: 'Auto-approved for version testing'
    });

    // Create second version with changes
    await page.reload();
    await helpers.waitForTableData();
    await helpers.clickTableRowAction(policyData.name, 'edit-policy');
    await helpers.waitForModal('edit-policy-modal');

    // Add new rule for version 2
    await page.click('[data-testid="add-rule-button"]');
    await helpers.fillForm({
      'rule-condition-1': 'agent.type == "experimental"',
      'rule-action-1': 'sandbox_execution',
      'rule-description-1': 'Experimental agents run in sandbox'
    });

    await page.fill('[data-testid="version-notes"]', 'Added sandbox rule for experimental agents');
    await helpers.submitForm('save-version-button');
    await helpers.waitForToast('New policy version created');

    // Verify version history
    await helpers.clickTableRowAction(policyData.name, 'view-versions');
    await helpers.waitForModal('policy-versions-modal');

    const versionList = page.locator('[data-testid="version-list"] li');
    await CustomAssertions.expectCount(versionList, 2);

    // Check version details
    const v2Row = page.locator('[data-testid="version-2"]');
    await CustomAssertions.expectText(v2Row, 'Added sandbox rule');
    await CustomAssertions.expectText(v2Row, 'draft');

    const v1Row = page.locator('[data-testid="version-1"]');
    await CustomAssertions.expectText(v1Row, 'active');

    // Test rollback capability
    await page.click('[data-testid="close-modal"]');
    await helpers.clickTableRowAction(policyData.name, 'rollback-policy');
    await helpers.waitForModal('rollback-policy-modal');

    await page.selectOption('[data-testid="rollback-version"]', '1');
    await page.fill('[data-testid="rollback-reason"]', 'Version 2 caused issues in production');
    await helpers.submitForm('confirm-rollback-button');
    await helpers.waitForToast('Policy rolled back successfully');

    // Verify rollback
    const rolledBackRow = await helpers.getTableRowByText(policyData.name);
    await CustomAssertions.expectText(rolledBackRow, 'v1.0');
  });

  test('Policy compliance monitoring and violations', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests policy compliance monitoring and violation handling'
    });

    // Setup active policy
    const policyData = {
      name: 'Compliance Test Policy',
      description: 'Policy for testing compliance monitoring',
      rules: [{
        condition: 'task.priority == "critical" && agent.experience < 0.8',
        action: 'escalate',
        description: 'Critical tasks require experienced agents'
      }]
    };

    const policyResponse = await helpers.apiRequest('POST', '/policies', policyData);
    await helpers.apiRequest('POST', `/policies/${policyResponse.data.id}/approve`, {
      reviewerId: 'auto-test'
    });

    // Create scenario that violates policy
    const inexperiencedAgent = await helpers.createTestAgent({
      name: 'Inexperienced Agent',
      type: 'execution',
      capabilities: ['execution'],
      experience: 0.3,
      status: 'active'
    });

    const criticalTask = await helpers.createTestTask({
      title: 'Critical System Task',
      priority: 'critical',
      assignedAgent: inexperiencedAgent.data.id
    });

    // Navigate to compliance dashboard
    await page.click('[data-testid="nav-governance"]');
    await page.click('[data-testid="nav-compliance"]');

    // Wait for violation detection
    await page.waitForTimeout(2000);
    await page.reload();
    await helpers.waitForTableData();

    // Verify violation is detected
    const violationRow = await helpers.getTableRowByText('Critical System Task');
    await CustomAssertions.expectVisible(violationRow);
    await CustomAssertions.expectText(violationRow, 'policy_violation');

    // Review violation details
    await helpers.clickTableRowAction('Critical System Task', 'view-violation');
    await helpers.waitForModal('violation-details-modal');

    await CustomAssertions.expectText(
      page.locator('[data-testid="violated-policy"]'),
      'Compliance Test Policy'
    );
    await CustomAssertions.expectText(
      page.locator('[data-testid="violation-rule"]'),
      'Critical tasks require experienced agents'
    );

    // Resolve violation
    await page.selectOption('[data-testid="resolution-action"]', 'reassign');
    await page.fill('[data-testid="resolution-notes"]', 'Reassigning to experienced agent');
    await helpers.submitForm('resolve-violation-button');
    await helpers.waitForToast('Violation resolved');

    // Verify resolution
    await page.reload();
    await helpers.waitForTableData();
    const resolvedRow = await helpers.getTableRowByText('Critical System Task');
    await CustomAssertions.expectText(resolvedRow, 'resolved');
  });

  test('Policy performance impact analysis', async ({ page }) => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests performance impact of policy enforcement'
    });

    // Create multiple policies
    const policies = [];
    for (let i = 0; i < 5; i++) {
      const policy = {
        name: `Performance Test Policy ${i + 1}`,
        description: `Policy ${i + 1} for performance testing`,
        rules: [{
          condition: `agent.id.startsWith('perf-${i}')`,
          action: 'log_access',
          description: `Logging rule for policy ${i + 1}`
        }]
      };

      const response = await helpers.apiRequest('POST', '/policies', policy);
      await helpers.apiRequest('POST', `/policies/${response.data.id}/approve`, {
        reviewerId: 'auto-test'
      });
      policies.push(response.data);
    }

    // Measure policy evaluation performance
    const startTime = Date.now();

    // Create agents that trigger policy evaluations
    const agents = [];
    for (let i = 0; i < 10; i++) {
      const agent = await helpers.createTestAgent({
        name: `Performance Agent ${i}`,
        id: `perf-${i % 5}-agent-${i}`,
        type: 'execution',
        capabilities: ['execution']
      });
      agents.push(agent);
    }

    // Create tasks to trigger policy enforcement
    const tasks = [];
    for (let i = 0; i < 20; i++) {
      const task = await helpers.createTestTask({
        title: `Performance Task ${i}`,
        assignedAgent: agents[i % 10].data.id,
        priority: 'medium'
      });
      tasks.push(task);
    }

    const policyEvaluationTime = Date.now() - startTime;

    // Navigate to performance metrics
    await page.click('[data-testid="nav-governance"]');
    await page.click('[data-testid="nav-policy-metrics"]');

    await helpers.waitForLoader();

    // Verify performance metrics
    const avgEvaluationTime = page.locator('[data-testid="avg-policy-evaluation-time"]');
    await CustomAssertions.expectVisible(avgEvaluationTime);

    const policyEvaluationsCount = page.locator('[data-testid="policy-evaluations-count"]');
    await CustomAssertions.expectVisible(policyEvaluationsCount);

    // Ensure policy evaluation doesn't exceed performance threshold
    CustomAssertions.expectPerformance(policyEvaluationTime, 5000); // 5 seconds max

    console.log(`Policy evaluation performance: ${policyEvaluationTime}ms for 5 policies, 10 agents, 20 tasks`);
  });

  test('Policy inheritance and hierarchy', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests policy inheritance and hierarchical policy management'
    });

    // Create parent policy
    const parentPolicy = {
      name: 'Global Security Policy',
      description: 'Top-level security policy',
      scope: 'global',
      category: 'security',
      rules: [{
        condition: 'true',
        action: 'require_encryption',
        description: 'All communications must be encrypted'
      }]
    };

    const parentResponse = await helpers.apiRequest('POST', '/policies', parentPolicy);
    await helpers.apiRequest('POST', `/policies/${parentResponse.data.id}/approve`, {
      reviewerId: 'auto-test'
    });

    // Create child policy that inherits from parent
    await page.click('[data-testid="nav-governance"]');
    await page.click('[data-testid="create-policy-button"]');
    await helpers.waitForModal('create-policy-modal');

    const childPolicy = {
      name: 'Department Security Policy',
      description: 'Department-specific security policy',
      scope: 'department',
      category: 'security'
    };

    await helpers.fillForm({
      'policy-name': childPolicy.name,
      'policy-description': childPolicy.description,
      'policy-scope': childPolicy.scope,
      'policy-category': childPolicy.category
    });

    // Set inheritance
    await page.click('[data-testid="inheritance-settings-tab"]');
    await page.check('[data-testid="enable-inheritance"]');
    await page.selectOption('[data-testid="parent-policy"]', parentResponse.data.id);

    // Add department-specific rule
    await page.click('[data-testid="rules-tab"]');
    await page.click('[data-testid="add-rule-button"]');
    await helpers.fillForm({
      'rule-condition': 'agent.department == "finance"',
      'rule-action': 'require_audit_log',
      'rule-description': 'Finance department requires audit logging'
    });

    await helpers.submitForm('submit-policy-button');
    await helpers.waitForToast('Policy submitted for review');

    // Approve child policy
    const childResponse = await helpers.apiRequest('GET', '/policies?name=' + encodeURIComponent(childPolicy.name));
    await helpers.apiRequest('POST', `/policies/${childResponse.data[0].id}/approve`, {
      reviewerId: 'auto-test'
    });

    // Test policy inheritance
    const financeAgent = await helpers.createTestAgent({
      name: 'Finance Agent',
      type: 'execution',
      department: 'finance',
      capabilities: ['financial_analysis']
    });

    const testTask = await helpers.createTestTask({
      title: 'Finance Analysis Task',
      assignedAgent: financeAgent.data.id
    });

    // Verify both parent and child policies apply
    await page.click('[data-testid="nav-compliance"]');
    await page.waitForTimeout(2000);
    await page.reload();

    const taskRow = await helpers.getTableRowByText('Finance Analysis Task');
    await helpers.clickTableRowAction('Finance Analysis Task', 'view-applied-policies');
    await helpers.waitForModal('applied-policies-modal');

    // Should show both parent and child policies
    const appliedPolicies = page.locator('[data-testid="applied-policy"]');
    await CustomAssertions.expectCount(appliedPolicies, 2);

    const parentPolicyElement = page.locator('[data-testid="policy-Global Security Policy"]');
    const childPolicyElement = page.locator('[data-testid="policy-Department Security Policy"]');

    await CustomAssertions.expectVisible(parentPolicyElement);
    await CustomAssertions.expectVisible(childPolicyElement);
  });
});