import { test, expect } from '@playwright/test';
import { TestHelpers, CustomAssertions, TEST_CONSTANTS } from '../../utils/test-helpers';

test.describe('Agent Onboarding Workflow', () => {
  let helpers: TestHelpers;

  test.beforeEach(async ({ page, baseURL }) => {
    helpers = new TestHelpers(page, baseURL, process.env.API_URL || 'http://localhost:8000');
    await helpers.loginAsAdmin();
  });

  test.afterEach(async () => {
    await helpers.cleanupTestData();
  });

  test('Complete agent onboarding workflow - Happy path', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests the complete agent onboarding process from registration to activation'
    });

    // Step 1: Navigate to agent onboarding
    await helpers.navigateToAgents();
    await page.click('[data-testid="add-agent-button"]');
    await helpers.waitForModal('agent-onboarding-modal');

    // Step 2: Fill agent registration form
    const agentData = helpers.generateTestData('agent');
    await helpers.fillForm({
      'agent-name': agentData.name,
      'agent-type': agentData.type,
      'agent-description': 'Test agent for E2E validation'
    });

    // Step 3: Select capabilities
    for (const capability of agentData.capabilities) {
      await page.check(`[data-testid="capability-${capability}"]`);
    }

    // Step 4: Submit registration
    await helpers.submitForm('register-agent-button');
    await helpers.waitForToast('Agent registration submitted');

    // Step 5: Verify agent appears in pending state
    await helpers.waitForTableData();
    const agentRow = await helpers.getTableRowByText(agentData.name);
    await CustomAssertions.expectVisible(agentRow);
    await CustomAssertions.expectText(agentRow, 'pending');

    // Step 6: Approve agent (admin action)
    await helpers.clickTableRowAction(agentData.name, 'approve-agent');
    await helpers.waitForModal('approve-agent-modal');
    await helpers.submitForm('confirm-approval-button');
    await helpers.waitForToast('Agent approved successfully');

    // Step 7: Configure agent settings
    await helpers.clickTableRowAction(agentData.name, 'configure-agent');
    await helpers.waitForModal('agent-config-modal');

    await helpers.fillForm({
      'max-concurrent-tasks': '5',
      'timeout-seconds': '300',
      'retry-attempts': '3'
    });

    await helpers.submitForm('save-config-button');
    await helpers.waitForToast('Agent configuration saved');

    // Step 8: Activate agent
    await helpers.clickTableRowAction(agentData.name, 'activate-agent');
    await helpers.waitForModal('activate-agent-modal');
    await helpers.submitForm('confirm-activation-button');
    await helpers.waitForToast('Agent activated successfully');

    // Step 9: Verify agent is active
    await page.reload();
    await helpers.waitForTableData();
    const activeAgentRow = await helpers.getTableRowByText(agentData.name);
    await CustomAssertions.expectText(activeAgentRow, 'active');

    // Step 10: Verify agent capabilities are available
    await helpers.clickTableRowAction(agentData.name, 'view-details');
    await helpers.waitForModal('agent-details-modal');

    for (const capability of agentData.capabilities) {
      const capabilityElement = page.locator(`[data-testid="capability-${capability}"]`);
      await CustomAssertions.expectVisible(capabilityElement);
    }
  });

  test('Agent onboarding validation - Invalid data', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests validation during agent onboarding with invalid data'
    });

    await helpers.navigateToAgents();
    await page.click('[data-testid="add-agent-button"]');
    await helpers.waitForModal('agent-onboarding-modal');

    // Test empty form submission
    await helpers.submitForm('register-agent-button');
    await CustomAssertions.expectVisible(page.locator('[data-testid="validation-error"]'));

    // Test invalid agent name
    await helpers.fillForm({
      'agent-name': '',
      'agent-type': 'planning'
    });
    await helpers.submitForm('register-agent-button');
    await CustomAssertions.expectText(
      page.locator('[data-testid="agent-name-error"]'),
      'Agent name is required'
    );

    // Test duplicate agent name
    const existingAgent = await helpers.createTestAgent({
      name: 'Duplicate Agent',
      type: 'execution'
    });

    await helpers.fillForm({
      'agent-name': 'Duplicate Agent',
      'agent-type': 'planning'
    });
    await helpers.submitForm('register-agent-button');
    await helpers.waitForToast('Agent name already exists');
  });

  test('Agent onboarding permissions - Regular user', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests agent onboarding permissions for regular users'
    });

    // Login as regular user
    await helpers.logout();
    await helpers.loginAsUser();

    await helpers.navigateToAgents();

    // Regular users should not see add agent button
    const addButton = page.locator('[data-testid="add-agent-button"]');
    await CustomAssertions.expectHidden(addButton);

    // Regular users should not see admin actions
    const agentRows = await helpers.getTableRows();
    const firstRow = agentRows.first();

    if (await firstRow.isVisible()) {
      const approveButton = firstRow.locator('[data-testid="approve-agent"]');
      const configureButton = firstRow.locator('[data-testid="configure-agent"]');
      const activateButton = firstRow.locator('[data-testid="activate-agent"]');

      await CustomAssertions.expectHidden(approveButton);
      await CustomAssertions.expectHidden(configureButton);
      await CustomAssertions.expectHidden(activateButton);
    }
  });

  test('Agent onboarding performance benchmark', async ({ page }) => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Benchmarks agent onboarding workflow performance'
    });

    const startTime = Date.now();

    // Measure form loading time
    await helpers.navigateToAgents();
    const formLoadTime = await helpers.measurePageLoad();
    CustomAssertions.expectPerformance(formLoadTime, TEST_CONSTANTS.PERFORMANCE.MAX_PAGE_LOAD);

    await page.click('[data-testid="add-agent-button"]');
    await helpers.waitForModal('agent-onboarding-modal');

    // Measure form submission time
    const agentData = helpers.generateTestData('agent');
    await helpers.fillForm({
      'agent-name': agentData.name,
      'agent-type': agentData.type,
      'agent-description': 'Performance test agent'
    });

    const submissionStart = Date.now();
    await helpers.submitForm('register-agent-button');
    await helpers.waitForToast('Agent registration submitted');
    const submissionTime = Date.now() - submissionStart;

    CustomAssertions.expectPerformance(submissionTime, 3000); // 3 seconds max

    // Measure total workflow time
    const totalTime = Date.now() - startTime;
    CustomAssertions.expectPerformance(totalTime, 10000); // 10 seconds max

    console.log(`Agent onboarding performance metrics:
      Form load: ${formLoadTime}ms
      Submission: ${submissionTime}ms
      Total workflow: ${totalTime}ms`);
  });

  test('Agent onboarding API integration', async ({ page }) => {
    test.info().annotations.push({
      type: 'api-integration',
      description: 'Tests API integration during agent onboarding workflow'
    });

    // Test agent creation API
    const agentData = helpers.generateTestData('agent');
    const createResponse = await helpers.apiRequest('POST', '/agents', agentData);
    CustomAssertions.expectApiResponse(createResponse, 201);

    // Verify agent exists in UI
    await helpers.navigateToAgents();
    await helpers.waitForTableData();
    const agentRow = await helpers.getTableRowByText(agentData.name);
    await CustomAssertions.expectVisible(agentRow);

    // Test agent status updates via API
    const statusResponse = await helpers.apiRequest('PATCH', `/agents/${agentData.id}/status`, {
      status: 'active'
    });
    CustomAssertions.expectApiResponse(statusResponse, 200);

    // Verify status update in UI
    await page.reload();
    await helpers.waitForTableData();
    const updatedRow = await helpers.getTableRowByText(agentData.name);
    await CustomAssertions.expectText(updatedRow, 'active');
  });

  test('Agent onboarding real-time updates', async ({ page, context }) => {
    test.info().annotations.push({
      type: 'real-time',
      description: 'Tests real-time updates during agent onboarding workflow'
    });

    // Open second browser context to simulate concurrent user
    const page2 = await context.newPage();
    const helpers2 = new TestHelpers(page2, page.url(), process.env.API_URL || 'http://localhost:8000');
    await helpers2.loginAsAdmin();

    // Navigate both pages to agents view
    await helpers.navigateToAgents();
    await helpers2.navigateToAgents();

    // Create agent in first page
    await page.click('[data-testid="add-agent-button"]');
    await helpers.waitForModal('agent-onboarding-modal');

    const agentData = helpers.generateTestData('agent');
    await helpers.fillForm({
      'agent-name': agentData.name,
      'agent-type': agentData.type,
      'agent-description': 'Real-time test agent'
    });

    await helpers.submitForm('register-agent-button');
    await helpers.waitForToast('Agent registration submitted');

    // Verify real-time update appears in second page
    await page2.waitForTimeout(2000); // Allow for real-time propagation
    await helpers2.waitForTableData();
    const agentRowPage2 = await helpers2.getTableRowByText(agentData.name);
    await CustomAssertions.expectVisible(agentRowPage2);

    // Approve agent in second page
    await helpers2.clickTableRowAction(agentData.name, 'approve-agent');
    await helpers2.waitForModal('approve-agent-modal');
    await helpers2.submitForm('confirm-approval-button');
    await helpers2.waitForToast('Agent approved successfully');

    // Verify approval update appears in first page
    await page.waitForTimeout(2000); // Allow for real-time propagation
    const approvedRowPage1 = await helpers.getTableRowByText(agentData.name);
    await CustomAssertions.expectText(approvedRowPage1, 'approved');

    await page2.close();
  });
});