import { test, expect } from '@playwright/test';
import { TestHelpers, CustomAssertions, TEST_CONSTANTS } from '../../utils/test-helpers';

test.describe('Task Assignment Workflow', () => {
  let helpers: TestHelpers;

  test.beforeEach(async ({ page, baseURL }) => {
    helpers = new TestHelpers(page, baseURL, process.env.API_URL || 'http://localhost:8000');
    await helpers.loginAsAdmin();
  });

  test.afterEach(async () => {
    await helpers.cleanupTestData();
  });

  test('Complete task assignment workflow - Manual assignment', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests manual task assignment from creation to completion'
    });

    // Setup: Create test agents
    const planningAgent = await helpers.createTestAgent({
      name: 'Planning Agent',
      type: 'planning',
      capabilities: ['planning', 'strategy'],
      status: 'active'
    });

    const executionAgent = await helpers.createTestAgent({
      name: 'Execution Agent',
      type: 'execution',
      capabilities: ['execution', 'monitoring'],
      status: 'active'
    });

    // Step 1: Navigate to tasks and create new task
    await helpers.navigateToTasks();
    await page.click('[data-testid="create-task-button"]');
    await helpers.waitForModal('create-task-modal');

    // Step 2: Fill task details
    const taskData = helpers.generateTestData('task');
    await helpers.fillForm({
      'task-title': taskData.title,
      'task-description': taskData.description,
      'task-priority': taskData.priority,
      'task-deadline': '2024-12-31'
    });

    // Step 3: Select required capabilities
    await page.check('[data-testid="capability-planning"]');
    await page.check('[data-testid="capability-execution"]');

    // Step 4: Submit task creation
    await helpers.submitForm('create-task-button');
    await helpers.waitForToast('Task created successfully');

    // Step 5: Verify task appears in task list
    await helpers.waitForTableData();
    const taskRow = await helpers.getTableRowByText(taskData.title);
    await CustomAssertions.expectVisible(taskRow);
    await CustomAssertions.expectText(taskRow, 'unassigned');

    // Step 6: Assign task to planning agent
    await helpers.clickTableRowAction(taskData.title, 'assign-task');
    await helpers.waitForModal('assign-task-modal');

    // Select planning agent
    await page.click('[data-testid="agent-selector"]');
    await page.click(`[data-testid="agent-option-${planningAgent.data.id}"]`);
    await helpers.submitForm('assign-task-button');
    await helpers.waitForToast('Task assigned successfully');

    // Step 7: Verify assignment
    const assignedRow = await helpers.getTableRowByText(taskData.title);
    await CustomAssertions.expectText(assignedRow, 'assigned');
    await CustomAssertions.expectText(assignedRow, 'Planning Agent');

    // Step 8: Start task execution
    await helpers.clickTableRowAction(taskData.title, 'start-task');
    await helpers.waitForModal('start-task-modal');
    await helpers.submitForm('confirm-start-button');
    await helpers.waitForToast('Task started');

    // Step 9: Monitor task progress
    await helpers.clickTableRowAction(taskData.title, 'view-progress');
    await helpers.waitForModal('task-progress-modal');

    // Verify progress indicators
    await CustomAssertions.expectVisible(page.locator('[data-testid="progress-bar"]'));
    await CustomAssertions.expectVisible(page.locator('[data-testid="task-logs"]'));
    await CustomAssertions.expectText(page.locator('[data-testid="task-status"]'), 'in_progress');

    // Step 10: Simulate task completion via API
    await helpers.apiRequest('PATCH', `/tasks/${taskData.id}/status`, {
      status: 'completed',
      result: 'Task completed successfully'
    });

    // Step 11: Verify completion in UI
    await page.reload();
    await helpers.waitForTableData();
    const completedRow = await helpers.getTableRowByText(taskData.title);
    await CustomAssertions.expectText(completedRow, 'completed');
  });

  test('Automatic task assignment - Capability matching', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests automatic task assignment based on agent capabilities'
    });

    // Setup: Create specialized agents
    const securityAgent = await helpers.createTestAgent({
      name: 'Security Specialist',
      type: 'security',
      capabilities: ['security_scanning', 'compliance', 'audit'],
      status: 'active'
    });

    const monitoringAgent = await helpers.createTestAgent({
      name: 'Monitoring Agent',
      type: 'monitoring',
      capabilities: ['monitoring', 'alerting', 'metrics'],
      status: 'active'
    });

    // Step 1: Create task requiring security capabilities
    await helpers.navigateToTasks();
    await page.click('[data-testid="create-task-button"]');
    await helpers.waitForModal('create-task-modal');

    const securityTask = {
      title: 'Security Audit Task',
      description: 'Perform security audit of system components',
      priority: 'high'
    };

    await helpers.fillForm({
      'task-title': securityTask.title,
      'task-description': securityTask.description,
      'task-priority': securityTask.priority
    });

    // Select security capability
    await page.check('[data-testid="capability-security_scanning"]');

    // Enable auto-assignment
    await page.check('[data-testid="enable-auto-assignment"]');

    await helpers.submitForm('create-task-button');
    await helpers.waitForToast('Task created and auto-assigned');

    // Step 2: Verify automatic assignment to security agent
    await helpers.waitForTableData();
    const taskRow = await helpers.getTableRowByText(securityTask.title);
    await CustomAssertions.expectText(taskRow, 'assigned');
    await CustomAssertions.expectText(taskRow, 'Security Specialist');

    // Step 3: Create task requiring monitoring capabilities
    await page.click('[data-testid="create-task-button"]');
    await helpers.waitForModal('create-task-modal');

    const monitoringTask = {
      title: 'Performance Monitoring Setup',
      description: 'Configure system performance monitoring',
      priority: 'medium'
    };

    await helpers.fillForm({
      'task-title': monitoringTask.title,
      'task-description': monitoringTask.description,
      'task-priority': monitoringTask.priority
    });

    await page.check('[data-testid="capability-monitoring"]');
    await page.check('[data-testid="enable-auto-assignment"]');

    await helpers.submitForm('create-task-button');
    await helpers.waitForToast('Task created and auto-assigned');

    // Step 4: Verify assignment to monitoring agent
    const monitoringRow = await helpers.getTableRowByText(monitoringTask.title);
    await CustomAssertions.expectText(monitoringRow, 'assigned');
    await CustomAssertions.expectText(monitoringRow, 'Monitoring Agent');
  });

  test('Task assignment with dependencies', async ({ page }) => {
    test.info().annotations.push({
      type: 'test-case',
      description: 'Tests task assignment and execution with dependencies'
    });

    const agent = await helpers.createTestAgent({
      name: 'Multi-Purpose Agent',
      type: 'execution',
      capabilities: ['planning', 'execution', 'monitoring'],
      status: 'active'
    });

    // Create parent task
    await helpers.navigateToTasks();
    await page.click('[data-testid="create-task-button"]');
    await helpers.waitForModal('create-task-modal');

    const parentTask = {
      title: 'Parent Planning Task',
      description: 'Initial planning phase',
      priority: 'high'
    };

    await helpers.fillForm({
      'task-title': parentTask.title,
      'task-description': parentTask.description,
      'task-priority': parentTask.priority
    });

    await page.check('[data-testid="capability-planning"]');
    await helpers.submitForm('create-task-button');
    await helpers.waitForToast('Task created successfully');

    // Get parent task ID from UI
    await helpers.waitForTableData();
    const parentRow = await helpers.getTableRowByText(parentTask.title);
    const parentTaskId = await parentRow.getAttribute('data-task-id');

    // Create dependent task
    await page.click('[data-testid="create-task-button"]');
    await helpers.waitForModal('create-task-modal');

    const dependentTask = {
      title: 'Dependent Execution Task',
      description: 'Execution phase dependent on planning',
      priority: 'medium'
    };

    await helpers.fillForm({
      'task-title': dependentTask.title,
      'task-description': dependentTask.description,
      'task-priority': dependentTask.priority
    });

    await page.check('[data-testid="capability-execution"]');

    // Add dependency
    await page.click('[data-testid="add-dependency"]');
    await page.fill('[data-testid="dependency-task-id"]', parentTaskId);
    await page.selectOption('[data-testid="dependency-type"]', 'blocks');

    await helpers.submitForm('create-task-button');
    await helpers.waitForToast('Task created with dependencies');

    // Verify dependent task is blocked
    const dependentRow = await helpers.getTableRowByText(dependentTask.title);
    await CustomAssertions.expectText(dependentRow, 'blocked');

    // Assign and complete parent task
    await helpers.clickTableRowAction(parentTask.title, 'assign-task');
    await helpers.waitForModal('assign-task-modal');
    await page.click('[data-testid="agent-selector"]');
    await page.click(`[data-testid="agent-option-${agent.data.id}"]`);
    await helpers.submitForm('assign-task-button');

    // Start and complete parent task
    await helpers.clickTableRowAction(parentTask.title, 'start-task');
    await helpers.waitForModal('start-task-modal');
    await helpers.submitForm('confirm-start-button');

    // Complete via API
    await helpers.apiRequest('PATCH', `/tasks/${parentTaskId}/status`, {
      status: 'completed'
    });

    // Verify dependent task becomes available
    await page.reload();
    await helpers.waitForTableData();
    const unblockedRow = await helpers.getTableRowByText(dependentTask.title);
    await CustomAssertions.expectText(unblockedRow, 'unassigned');
  });

  test('Task assignment load balancing', async ({ page }) => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests load balancing during high-volume task assignment'
    });

    // Create multiple agents with same capabilities
    const agents = [];
    for (let i = 0; i < 3; i++) {
      const agent = await helpers.createTestAgent({
        name: `Load Test Agent ${i + 1}`,
        type: 'execution',
        capabilities: ['execution', 'processing'],
        status: 'active',
        maxConcurrentTasks: 5
      });
      agents.push(agent);
    }

    // Create multiple tasks for load balancing
    const tasks = [];
    for (let i = 0; i < 9; i++) {
      const taskData = {
        title: `Load Test Task ${i + 1}`,
        description: `Load testing task ${i + 1}`,
        priority: 'medium',
        requiredCapabilities: ['execution']
      };

      const response = await helpers.createTestTask(taskData);
      tasks.push(response.data);
    }

    // Enable auto-assignment for all tasks
    for (const task of tasks) {
      await helpers.apiRequest('PATCH', `/tasks/${task.id}/auto-assign`, {
        enabled: true
      });
    }

    // Wait for assignment processing
    await page.waitForTimeout(3000);

    // Verify load distribution
    await helpers.navigateToTasks();
    await helpers.waitForTableData();

    const agentAssignments = {};
    for (const agent of agents) {
      agentAssignments[agent.data.name] = 0;
    }

    // Count assignments per agent
    for (const task of tasks) {
      const taskRow = await helpers.getTableRowByText(task.title);
      const agentCell = taskRow.locator('[data-testid="assigned-agent"]');
      const agentName = await agentCell.textContent();

      if (agentName && agentAssignments.hasOwnProperty(agentName)) {
        agentAssignments[agentName]++;
      }
    }

    // Verify balanced distribution (each agent should have roughly equal tasks)
    const assignmentCounts = Object.values(agentAssignments);
    const maxAssignments = Math.max(...assignmentCounts);
    const minAssignments = Math.min(...assignmentCounts);

    expect(maxAssignments - minAssignments).toBeLessThanOrEqual(2); // Allow for some imbalance
  });

  test('Task assignment failure scenarios', async ({ page }) => {
    test.info().annotations.push({
      type: 'error-handling',
      description: 'Tests task assignment failure scenarios and error handling'
    });

    // Scenario 1: No available agents
    await helpers.navigateToTasks();
    await page.click('[data-testid="create-task-button"]');
    await helpers.waitForModal('create-task-modal');

    await helpers.fillForm({
      'task-title': 'Impossible Task',
      'task-description': 'Task requiring non-existent capabilities',
      'task-priority': 'high'
    });

    // Select non-existent capability
    await page.check('[data-testid="capability-quantum-computing"]');
    await page.check('[data-testid="enable-auto-assignment"]');

    await helpers.submitForm('create-task-button');
    await helpers.waitForToast('No agents available for assignment');

    // Scenario 2: Agent becomes unavailable during assignment
    const agent = await helpers.createTestAgent({
      name: 'Unreliable Agent',
      type: 'execution',
      capabilities: ['execution'],
      status: 'active'
    });

    const taskData = helpers.generateTestData('task');
    await helpers.fillForm({
      'task-title': taskData.title,
      'task-description': taskData.description,
      'task-priority': 'medium'
    });

    await page.check('[data-testid="capability-execution"]');

    // Disable agent via API while assignment is happening
    await helpers.apiRequest('PATCH', `/agents/${agent.data.id}/status`, {
      status: 'offline'
    });

    await helpers.submitForm('create-task-button');
    await helpers.waitForToast('Agent became unavailable during assignment');

    // Scenario 3: Task assignment timeout
    const slowAgent = await helpers.createTestAgent({
      name: 'Slow Agent',
      type: 'execution',
      capabilities: ['slow-processing'],
      status: 'active',
      responseTimeout: 1000 // Very short timeout
    });

    const slowTask = {
      title: 'Timeout Test Task',
      description: 'Task that should timeout during assignment',
      priority: 'low'
    };

    await helpers.fillForm({
      'task-title': slowTask.title,
      'task-description': slowTask.description,
      'task-priority': 'low'
    });

    await page.check('[data-testid="capability-slow-processing"]');
    await page.check('[data-testid="enable-auto-assignment"]');

    await helpers.submitForm('create-task-button');
    await helpers.waitForToast('Task assignment timed out', TEST_CONSTANTS.TIMEOUTS.LONG);
  });

  test('Task assignment WebSocket real-time updates', async ({ page, context }) => {
    test.info().annotations.push({
      type: 'real-time',
      description: 'Tests real-time updates during task assignment via WebSocket'
    });

    // Setup WebSocket connection
    const ws = await helpers.connectWebSocket('/ws/tasks');

    // Create agent
    const agent = await helpers.createTestAgent({
      name: 'WebSocket Test Agent',
      type: 'execution',
      capabilities: ['execution'],
      status: 'active'
    });

    // Navigate to tasks
    await helpers.navigateToTasks();

    // Create task
    const taskData = helpers.generateTestData('task');
    await page.click('[data-testid="create-task-button"]');
    await helpers.waitForModal('create-task-modal');

    await helpers.fillForm({
      'task-title': taskData.title,
      'task-description': taskData.description,
      'task-priority': 'high'
    });

    await page.check('[data-testid="capability-execution"]');

    // Submit and wait for WebSocket update
    await helpers.submitForm('create-task-button');

    const createMessage = await helpers.waitForWebSocketMessage(ws);
    expect(createMessage.type).toBe('task_created');
    expect(createMessage.data.title).toBe(taskData.title);

    // Assign task and wait for update
    await helpers.waitForTableData();
    await helpers.clickTableRowAction(taskData.title, 'assign-task');
    await helpers.waitForModal('assign-task-modal');
    await page.click('[data-testid="agent-selector"]');
    await page.click(`[data-testid="agent-option-${agent.data.id}"]`);
    await helpers.submitForm('assign-task-button');

    const assignMessage = await helpers.waitForWebSocketMessage(ws);
    expect(assignMessage.type).toBe('task_assigned');
    expect(assignMessage.data.agentId).toBe(agent.data.id);

    ws.close();
  });
});