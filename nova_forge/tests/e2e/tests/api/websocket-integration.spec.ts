import { test, expect } from '@playwright/test';
import { TestHelpers, CustomAssertions, TEST_CONSTANTS } from '../../utils/test-helpers';

test.describe('WebSocket Integration Testing', () => {
  let helpers: TestHelpers;

  test.beforeEach(async ({ page, baseURL }) => {
    helpers = new TestHelpers(page, baseURL, process.env.API_URL || 'http://localhost:8000');
  });

  test.afterEach(async () => {
    await helpers.cleanupTestData();
  });

  test('WebSocket connection and authentication', async () => {
    test.info().annotations.push({
      type: 'websocket-test',
      description: 'Tests WebSocket connection establishment and authentication'
    });

    // Test unauthenticated connection (should fail)
    try {
      const unauthWs = await helpers.connectWebSocket('/ws/agents');
      expect(false).toBe(true); // Should not reach here
    } catch (error) {
      // Expected to fail without authentication
      expect(error.message).toContain('WebSocket connection');
    }

    // Get authentication token
    const authResponse = await helpers.apiRequest('POST', '/auth/login', {
      email: 'admin@test.nova-forge.com',
      password: 'admin123'
    });
    const authToken = authResponse.data.token;

    // Test authenticated connection
    const wsUrl = (process.env.API_URL || 'http://localhost:8000').replace('http', 'ws');
    const authenticatedWs = new WebSocket(`${wsUrl}/ws/agents?token=${authToken}`);

    const connectionPromise = new Promise((resolve, reject) => {
      authenticatedWs.onopen = () => resolve(authenticatedWs);
      authenticatedWs.onerror = (error) => reject(error);
      authenticatedWs.onclose = (event) => {
        if (event.code !== 1000) {
          reject(new Error(`WebSocket closed with code: ${event.code}`));
        }
      };
      setTimeout(() => reject(new Error('Connection timeout')), 5000);
    });

    const ws = await connectionPromise;
    expect(ws.readyState).toBe(WebSocket.OPEN);

    // Test initial handshake message
    const handshakeMessage = await helpers.waitForWebSocketMessage(ws);
    expect(handshakeMessage.type).toBe('connection_established');
    expect(handshakeMessage.data.userId).toBeDefined();

    ws.close();
  });

  test('Real-time agent status updates', async () => {
    test.info().annotations.push({
      type: 'websocket-test',
      description: 'Tests real-time agent status updates via WebSocket'
    });

    // Get authentication token
    const authResponse = await helpers.apiRequest('POST', '/auth/login', {
      email: 'admin@test.nova-forge.com',
      password: 'admin123'
    });
    const authToken = authResponse.data.token;

    // Connect to agent updates WebSocket
    const wsUrl = (process.env.API_URL || 'http://localhost:8000').replace('http', 'ws');
    const agentWs = new WebSocket(`${wsUrl}/ws/agents?token=${authToken}`);

    await new Promise((resolve, reject) => {
      agentWs.onopen = resolve;
      agentWs.onerror = reject;
      setTimeout(() => reject(new Error('Connection timeout')), 5000);
    });

    // Skip handshake message
    await helpers.waitForWebSocketMessage(agentWs);

    // Create test agent
    const testAgent = await helpers.createTestAgent({
      name: 'WebSocket Test Agent',
      type: 'execution',
      capabilities: ['execution'],
      status: 'pending'
    });

    // Wait for agent creation notification
    const creationMessage = await helpers.waitForWebSocketMessage(agentWs);
    expect(creationMessage.type).toBe('agent_created');
    expect(creationMessage.data.agent.id).toBe(testAgent.data.id);
    expect(creationMessage.data.agent.name).toBe('WebSocket Test Agent');

    // Update agent status
    await helpers.apiRequest('PATCH', `/agents/${testAgent.data.id}/status`, {
      status: 'active'
    });

    // Wait for status update notification
    const statusUpdateMessage = await helpers.waitForWebSocketMessage(agentWs);
    expect(statusUpdateMessage.type).toBe('agent_status_changed');
    expect(statusUpdateMessage.data.agentId).toBe(testAgent.data.id);
    expect(statusUpdateMessage.data.oldStatus).toBe('pending');
    expect(statusUpdateMessage.data.newStatus).toBe('active');

    // Update agent configuration
    await helpers.apiRequest('PUT', `/agents/${testAgent.data.id}`, {
      name: 'Updated WebSocket Test Agent',
      capabilities: ['execution', 'monitoring']
    });

    // Wait for configuration update notification
    const configUpdateMessage = await helpers.waitForWebSocketMessage(agentWs);
    expect(configUpdateMessage.type).toBe('agent_updated');
    expect(configUpdateMessage.data.agentId).toBe(testAgent.data.id);
    expect(configUpdateMessage.data.changes.name).toBe('Updated WebSocket Test Agent');
    expect(configUpdateMessage.data.changes.capabilities).toEqual(['execution', 'monitoring']);

    agentWs.close();
  });

  test('Real-time task lifecycle updates', async () => {
    test.info().annotations.push({
      type: 'websocket-test',
      description: 'Tests real-time task lifecycle updates via WebSocket'
    });

    // Get authentication and setup WebSocket
    const authResponse = await helpers.apiRequest('POST', '/auth/login', {
      email: 'admin@test.nova-forge.com',
      password: 'admin123'
    });
    const authToken = authResponse.data.token;

    const wsUrl = (process.env.API_URL || 'http://localhost:8000').replace('http', 'ws');
    const taskWs = new WebSocket(`${wsUrl}/ws/tasks?token=${authToken}`);

    await new Promise((resolve, reject) => {
      taskWs.onopen = resolve;
      taskWs.onerror = reject;
      setTimeout(() => reject(new Error('Connection timeout')), 5000);
    });

    // Skip handshake
    await helpers.waitForWebSocketMessage(taskWs);

    // Create test agent
    const testAgent = await helpers.createTestAgent({
      name: 'Task WebSocket Test Agent',
      type: 'execution',
      capabilities: ['execution'],
      status: 'active'
    });

    // Create task
    const testTask = await helpers.createTestTask({
      title: 'WebSocket Task Test',
      description: 'Task for testing WebSocket updates',
      priority: 'medium'
    });

    // Wait for task creation notification
    const taskCreationMessage = await helpers.waitForWebSocketMessage(taskWs);
    expect(taskCreationMessage.type).toBe('task_created');
    expect(taskCreationMessage.data.task.id).toBe(testTask.data.id);
    expect(taskCreationMessage.data.task.title).toBe('WebSocket Task Test');

    // Assign task to agent
    await helpers.apiRequest('POST', `/tasks/${testTask.data.id}/assign`, {
      agentId: testAgent.data.id
    });

    // Wait for assignment notification
    const assignmentMessage = await helpers.waitForWebSocketMessage(taskWs);
    expect(assignmentMessage.type).toBe('task_assigned');
    expect(assignmentMessage.data.taskId).toBe(testTask.data.id);
    expect(assignmentMessage.data.agentId).toBe(testAgent.data.id);

    // Start task execution
    await helpers.apiRequest('POST', `/tasks/${testTask.data.id}/start`);

    // Wait for start notification
    const startMessage = await helpers.waitForWebSocketMessage(taskWs);
    expect(startMessage.type).toBe('task_started');
    expect(startMessage.data.taskId).toBe(testTask.data.id);
    expect(startMessage.data.status).toBe('running');

    // Send progress update
    await helpers.apiRequest('POST', `/tasks/${testTask.data.id}/progress`, {
      progress: 50,
      notes: 'Task is halfway complete'
    });

    // Wait for progress notification
    const progressMessage = await helpers.waitForWebSocketMessage(taskWs);
    expect(progressMessage.type).toBe('task_progress');
    expect(progressMessage.data.taskId).toBe(testTask.data.id);
    expect(progressMessage.data.progress).toBe(50);
    expect(progressMessage.data.notes).toBe('Task is halfway complete');

    // Complete task
    await helpers.apiRequest('POST', `/tasks/${testTask.data.id}/complete`, {
      result: 'Task completed successfully via WebSocket test',
      outputs: {
        dataGenerated: 'websocket_test_output.json'
      }
    });

    // Wait for completion notification
    const completionMessage = await helpers.waitForWebSocketMessage(taskWs);
    expect(completionMessage.type).toBe('task_completed');
    expect(completionMessage.data.taskId).toBe(testTask.data.id);
    expect(completionMessage.data.result).toBe('Task completed successfully via WebSocket test');

    taskWs.close();
  });

  test('Real-time monitoring metrics streaming', async () => {
    test.info().annotations.push({
      type: 'websocket-test',
      description: 'Tests real-time monitoring metrics streaming via WebSocket'
    });

    // Setup authentication and WebSocket connection
    const authResponse = await helpers.apiRequest('POST', '/auth/login', {
      email: 'admin@test.nova-forge.com',
      password: 'admin123'
    });
    const authToken = authResponse.data.token;

    const wsUrl = (process.env.API_URL || 'http://localhost:8000').replace('http', 'ws');
    const metricsWs = new WebSocket(`${wsUrl}/ws/metrics?token=${authToken}`);

    await new Promise((resolve, reject) => {
      metricsWs.onopen = resolve;
      metricsWs.onerror = reject;
      setTimeout(() => reject(new Error('Connection timeout')), 5000);
    });

    // Skip handshake
    await helpers.waitForWebSocketMessage(metricsWs);

    // Subscribe to specific metrics
    const subscriptionMessage = {
      type: 'subscribe',
      data: {
        metrics: ['cpu_usage_percent', 'memory_usage_percent', 'task_completion_rate'],
        agents: ['all'],
        interval: 1000 // 1 second
      }
    };

    metricsWs.send(JSON.stringify(subscriptionMessage));

    // Wait for subscription confirmation
    const subConfirmation = await helpers.waitForWebSocketMessage(metricsWs);
    expect(subConfirmation.type).toBe('subscription_confirmed');
    expect(subConfirmation.data.metrics).toEqual(['cpu_usage_percent', 'memory_usage_percent', 'task_completion_rate']);

    // Create test agent for metrics
    const metricsAgent = await helpers.createTestAgent({
      name: 'Metrics WebSocket Test Agent',
      type: 'monitoring',
      capabilities: ['monitoring', 'metrics_collection']
    });

    // Send metrics via API to trigger WebSocket updates
    const metricsData = [
      {
        agentId: metricsAgent.data.id,
        metric: 'cpu_usage_percent',
        value: 45.5,
        timestamp: new Date().toISOString()
      },
      {
        agentId: metricsAgent.data.id,
        metric: 'memory_usage_percent',
        value: 62.3,
        timestamp: new Date().toISOString()
      },
      {
        agentId: metricsAgent.data.id,
        metric: 'task_completion_rate',
        value: 95.7,
        timestamp: new Date().toISOString()
      }
    ];

    for (const metricData of metricsData) {
      await helpers.apiRequest('POST', '/monitoring/metrics', metricData);

      // Wait for metric update via WebSocket
      const metricMessage = await helpers.waitForWebSocketMessage(metricsWs);
      expect(metricMessage.type).toBe('metric_update');
      expect(metricMessage.data.agentId).toBe(metricsAgent.data.id);
      expect(metricMessage.data.metric).toBe(metricData.metric);
      expect(metricMessage.data.value).toBe(metricData.value);
    }

    // Test metric aggregation streaming
    const aggregationMessage = {
      type: 'subscribe_aggregated',
      data: {
        metric: 'cpu_usage_percent',
        aggregation: 'avg',
        window: '5m',
        agents: [metricsAgent.data.id]
      }
    };

    metricsWs.send(JSON.stringify(aggregationMessage));

    // Send multiple data points for aggregation
    for (let i = 0; i < 5; i++) {
      await helpers.apiRequest('POST', '/monitoring/metrics', {
        agentId: metricsAgent.data.id,
        metric: 'cpu_usage_percent',
        value: 40 + Math.random() * 20,
        timestamp: new Date().toISOString()
      });
    }

    // Wait for aggregated metric update
    const aggregatedMessage = await helpers.waitForWebSocketMessage(metricsWs, 10000);
    expect(aggregatedMessage.type).toBe('aggregated_metric_update');
    expect(aggregatedMessage.data.metric).toBe('cpu_usage_percent');
    expect(aggregatedMessage.data.aggregation).toBe('avg');
    expect(aggregatedMessage.data.value).toBeDefined();

    metricsWs.close();
  });

  test('WebSocket alert and notification streaming', async () => {
    test.info().annotations.push({
      type: 'websocket-test',
      description: 'Tests real-time alert and notification streaming via WebSocket'
    });

    // Setup WebSocket connection for alerts
    const authResponse = await helpers.apiRequest('POST', '/auth/login', {
      email: 'admin@test.nova-forge.com',
      password: 'admin123'
    });
    const authToken = authResponse.data.token;

    const wsUrl = (process.env.API_URL || 'http://localhost:8000').replace('http', 'ws');
    const alertWs = new WebSocket(`${wsUrl}/ws/alerts?token=${authToken}`);

    await new Promise((resolve, reject) => {
      alertWs.onopen = resolve;
      alertWs.onerror = reject;
      setTimeout(() => reject(new Error('Connection timeout')), 5000);
    });

    // Skip handshake
    await helpers.waitForWebSocketMessage(alertWs);

    // Create alert rule
    const alertRule = {
      name: 'WebSocket Test Alert Rule',
      description: 'Alert rule for WebSocket testing',
      metric: 'cpu_usage_percent',
      condition: 'greater_than',
      threshold: 80,
      severity: 'warning',
      enabled: true
    };

    const ruleResponse = await helpers.apiRequest('POST', '/monitoring/alerts/rules', alertRule);
    const createdRule = ruleResponse.data;

    // Create test agent
    const alertAgent = await helpers.createTestAgent({
      name: 'Alert WebSocket Test Agent',
      type: 'execution',
      capabilities: ['execution']
    });

    // Trigger alert by sending high CPU metric
    await helpers.apiRequest('POST', '/monitoring/metrics', {
      agentId: alertAgent.data.id,
      metric: 'cpu_usage_percent',
      value: 95.5, // Above threshold
      timestamp: new Date().toISOString()
    });

    // Wait for alert trigger notification
    const alertTriggeredMessage = await helpers.waitForWebSocketMessage(alertWs, 10000);
    expect(alertTriggeredMessage.type).toBe('alert_triggered');
    expect(alertTriggeredMessage.data.ruleId).toBe(createdRule.id);
    expect(alertTriggeredMessage.data.severity).toBe('warning');
    expect(alertTriggeredMessage.data.metric).toBe('cpu_usage_percent');
    expect(alertTriggeredMessage.data.value).toBe(95.5);

    // Acknowledge alert
    await helpers.apiRequest('POST', `/monitoring/alerts/${alertTriggeredMessage.data.alertId}/acknowledge`, {
      notes: 'Alert acknowledged via WebSocket test'
    });

    // Wait for acknowledgment notification
    const ackMessage = await helpers.waitForWebSocketMessage(alertWs);
    expect(ackMessage.type).toBe('alert_acknowledged');
    expect(ackMessage.data.alertId).toBe(alertTriggeredMessage.data.alertId);

    // Resolve alert by sending normal CPU metric
    await helpers.apiRequest('POST', '/monitoring/metrics', {
      agentId: alertAgent.data.id,
      metric: 'cpu_usage_percent',
      value: 45.0, // Below threshold
      timestamp: new Date().toISOString()
    });

    // Wait for alert resolution notification
    const resolvedMessage = await helpers.waitForWebSocketMessage(alertWs, 10000);
    expect(resolvedMessage.type).toBe('alert_resolved');
    expect(resolvedMessage.data.alertId).toBe(alertTriggeredMessage.data.alertId);

    alertWs.close();
  });

  test('WebSocket workflow execution streaming', async () => {
    test.info().annotations.push({
      type: 'websocket-test',
      description: 'Tests real-time workflow execution updates via WebSocket'
    });

    // Setup WebSocket connection for workflows
    const authResponse = await helpers.apiRequest('POST', '/auth/login', {
      email: 'admin@test.nova-forge.com',
      password: 'admin123'
    });
    const authToken = authResponse.data.token;

    const wsUrl = (process.env.API_URL || 'http://localhost:8000').replace('http', 'ws');
    const workflowWs = new WebSocket(`${wsUrl}/ws/workflows?token=${authToken}`);

    await new Promise((resolve, reject) => {
      workflowWs.onopen = resolve;
      workflowWs.onerror = reject;
      setTimeout(() => reject(new Error('Connection timeout')), 5000);
    });

    // Skip handshake
    await helpers.waitForWebSocketMessage(workflowWs);

    // Create workflow
    const workflowTemplate = {
      name: 'WebSocket Test Workflow',
      description: 'Workflow for WebSocket testing',
      version: '1.0.0',
      steps: [
        {
          id: 'step1',
          name: 'Validation Step',
          type: 'validation',
          requiredCapabilities: ['validation']
        },
        {
          id: 'step2',
          name: 'Processing Step',
          type: 'processing',
          requiredCapabilities: ['processing'],
          dependencies: ['step1']
        }
      ]
    };

    const workflowResponse = await helpers.apiRequest('POST', '/workflows', workflowTemplate);
    const createdWorkflow = workflowResponse.data;

    // Activate workflow
    await helpers.apiRequest('POST', `/workflows/${createdWorkflow.id}/activate`);

    // Execute workflow
    const executionData = {
      inputs: {
        data: 'test data for WebSocket workflow execution'
      }
    };

    const executeResponse = await helpers.apiRequest('POST', `/workflows/${createdWorkflow.id}/execute`, executionData);
    const execution = executeResponse.data;

    // Wait for workflow execution start notification
    const startMessage = await helpers.waitForWebSocketMessage(workflowWs);
    expect(startMessage.type).toBe('workflow_execution_started');
    expect(startMessage.data.executionId).toBe(execution.id);
    expect(startMessage.data.workflowId).toBe(createdWorkflow.id);

    // Wait for step execution notifications
    const step1StartMessage = await helpers.waitForWebSocketMessage(workflowWs, 10000);
    expect(step1StartMessage.type).toBe('workflow_step_started');
    expect(step1StartMessage.data.executionId).toBe(execution.id);
    expect(step1StartMessage.data.stepId).toBe('step1');

    const step1CompleteMessage = await helpers.waitForWebSocketMessage(workflowWs, 10000);
    expect(step1CompleteMessage.type).toBe('workflow_step_completed');
    expect(step1CompleteMessage.data.executionId).toBe(execution.id);
    expect(step1CompleteMessage.data.stepId).toBe('step1');

    const step2StartMessage = await helpers.waitForWebSocketMessage(workflowWs, 10000);
    expect(step2StartMessage.type).toBe('workflow_step_started');
    expect(step2StartMessage.data.executionId).toBe(execution.id);
    expect(step2StartMessage.data.stepId).toBe('step2');

    const step2CompleteMessage = await helpers.waitForWebSocketMessage(workflowWs, 10000);
    expect(step2CompleteMessage.type).toBe('workflow_step_completed');
    expect(step2CompleteMessage.data.executionId).toBe(execution.id);
    expect(step2CompleteMessage.data.stepId).toBe('step2');

    // Wait for workflow completion notification
    const completionMessage = await helpers.waitForWebSocketMessage(workflowWs, 10000);
    expect(completionMessage.type).toBe('workflow_execution_completed');
    expect(completionMessage.data.executionId).toBe(execution.id);
    expect(completionMessage.data.status).toBe('completed');

    workflowWs.close();
  });

  test('WebSocket connection handling and error recovery', async () => {
    test.info().annotations.push({
      type: 'websocket-test',
      description: 'Tests WebSocket connection handling, reconnection, and error recovery'
    });

    const authResponse = await helpers.apiRequest('POST', '/auth/login', {
      email: 'admin@test.nova-forge.com',
      password: 'admin123'
    });
    const authToken = authResponse.data.token;

    const wsUrl = (process.env.API_URL || 'http://localhost:8000').replace('http', 'ws');

    // Test connection with invalid token
    const invalidWs = new WebSocket(`${wsUrl}/ws/agents?token=invalid_token`);

    const connectionFailPromise = new Promise((resolve, reject) => {
      invalidWs.onopen = () => reject(new Error('Should not connect with invalid token'));
      invalidWs.onerror = () => resolve('Expected error');
      invalidWs.onclose = (event) => {
        if (event.code === 1002 || event.code === 1008) {
          resolve('Authentication failed as expected');
        }
      };
      setTimeout(() => resolve('Connection timeout as expected'), 3000);
    });

    await connectionFailPromise;

    // Test valid connection
    const validWs = new WebSocket(`${wsUrl}/ws/agents?token=${authToken}`);

    await new Promise((resolve, reject) => {
      validWs.onopen = resolve;
      validWs.onerror = reject;
      setTimeout(() => reject(new Error('Valid connection timeout')), 5000);
    });

    // Test ping/pong heartbeat
    const pingMessage = { type: 'ping', timestamp: Date.now() };
    validWs.send(JSON.stringify(pingMessage));

    const pongMessage = await helpers.waitForWebSocketMessage(validWs);
    expect(pongMessage.type).toBe('pong');
    expect(pongMessage.timestamp).toBeDefined();

    // Test message queuing during temporary disconnection
    const messageQueue = [];
    const originalSend = validWs.send.bind(validWs);

    // Simulate network interruption
    validWs.send = (data) => {
      messageQueue.push(data);
    };

    // Queue some messages
    validWs.send(JSON.stringify({ type: 'test_message_1' }));
    validWs.send(JSON.stringify({ type: 'test_message_2' }));

    // Restore connection and send queued messages
    validWs.send = originalSend;
    messageQueue.forEach(message => validWs.send(message));

    // Test subscription persistence after reconnection
    const subscriptionMessage = {
      type: 'subscribe',
      data: {
        events: ['agent_created', 'agent_updated'],
        filters: { type: 'execution' }
      }
    };

    validWs.send(JSON.stringify(subscriptionMessage));

    const subConfirmation = await helpers.waitForWebSocketMessage(validWs);
    expect(subConfirmation.type).toBe('subscription_confirmed');

    // Create agent to test subscription
    const testAgent = await helpers.createTestAgent({
      name: 'Connection Test Agent',
      type: 'execution',
      capabilities: ['execution']
    });

    const agentCreatedMessage = await helpers.waitForWebSocketMessage(validWs);
    expect(agentCreatedMessage.type).toBe('agent_created');
    expect(agentCreatedMessage.data.agent.id).toBe(testAgent.data.id);

    validWs.close();
  });

  test('WebSocket performance and scalability', async () => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests WebSocket performance under multiple connections and high message volume'
    });

    const authResponse = await helpers.apiRequest('POST', '/auth/login', {
      email: 'admin@test.nova-forge.com',
      password: 'admin123'
    });
    const authToken = authResponse.data.token;

    const wsUrl = (process.env.API_URL || 'http://localhost:8000').replace('http', 'ws');

    // Test multiple concurrent connections
    const connectionCount = 10;
    const connections = [];

    const startTime = Date.now();

    for (let i = 0; i < connectionCount; i++) {
      const ws = new WebSocket(`${wsUrl}/ws/agents?token=${authToken}`);

      const connectionPromise = new Promise((resolve, reject) => {
        ws.onopen = () => resolve(ws);
        ws.onerror = reject;
        setTimeout(() => reject(new Error(`Connection ${i} timeout`)), 5000);
      });

      connections.push(connectionPromise);
    }

    const establishedConnections = await Promise.all(connections);
    const connectionTime = Date.now() - startTime;

    expect(establishedConnections.length).toBe(connectionCount);
    CustomAssertions.expectPerformance(connectionTime, 10000); // 10 seconds max

    // Test message broadcast performance
    const messageStartTime = Date.now();

    // Create agent to trigger broadcast to all connections
    const broadcastAgent = await helpers.createTestAgent({
      name: 'Broadcast Test Agent',
      type: 'execution',
      capabilities: ['execution']
    });

    // Wait for all connections to receive the broadcast
    const broadcastPromises = establishedConnections.map(async (ws) => {
      // Skip handshake message
      await helpers.waitForWebSocketMessage(ws);
      // Wait for actual broadcast
      return helpers.waitForWebSocketMessage(ws);
    });

    const broadcastMessages = await Promise.all(broadcastPromises);
    const broadcastTime = Date.now() - messageStartTime;

    // Verify all connections received the broadcast
    broadcastMessages.forEach(message => {
      expect(message.type).toBe('agent_created');
      expect(message.data.agent.id).toBe(broadcastAgent.data.id);
    });

    CustomAssertions.expectPerformance(broadcastTime, 5000); // 5 seconds max

    // Test high-frequency message handling
    const highFreqStartTime = Date.now();
    const messageCount = 100;

    const metricsAgent = await helpers.createTestAgent({
      name: 'High Frequency Test Agent',
      type: 'monitoring',
      capabilities: ['monitoring']
    });

    // Subscribe first connection to metrics
    const metricsWs = establishedConnections[0];
    await helpers.waitForWebSocketMessage(metricsWs); // Skip handshake

    const subscribeMessage = {
      type: 'subscribe',
      data: {
        metrics: ['cpu_usage_percent'],
        agents: [metricsAgent.data.id]
      }
    };

    metricsWs.send(JSON.stringify(subscribeMessage));
    await helpers.waitForWebSocketMessage(metricsWs); // Subscription confirmation

    // Send high-frequency metrics
    const metricPromises = [];
    for (let i = 0; i < messageCount; i++) {
      const metricPromise = helpers.apiRequest('POST', '/monitoring/metrics', {
        agentId: metricsAgent.data.id,
        metric: 'cpu_usage_percent',
        value: Math.random() * 100,
        timestamp: new Date().toISOString()
      });
      metricPromises.push(metricPromise);
    }

    await Promise.all(metricPromises);

    // Count received messages
    let receivedCount = 0;
    const messageReceivePromise = new Promise((resolve) => {
      const timeout = setTimeout(() => resolve(receivedCount), 10000);

      const messageHandler = () => {
        receivedCount++;
        if (receivedCount >= messageCount) {
          clearTimeout(timeout);
          resolve(receivedCount);
        }
      };

      metricsWs.addEventListener('message', messageHandler);
    });

    const finalReceivedCount = await messageReceivePromise;
    const highFreqTime = Date.now() - highFreqStartTime;

    expect(finalReceivedCount).toBeGreaterThanOrEqual(messageCount * 0.9); // Allow 10% message loss
    CustomAssertions.expectPerformance(highFreqTime, 15000); // 15 seconds max

    // Close all connections
    establishedConnections.forEach(ws => ws.close());

    console.log(`WebSocket Performance Results:
      Connection establishment: ${connectionTime}ms for ${connectionCount} connections
      Broadcast time: ${broadcastTime}ms to ${connectionCount} connections
      High-frequency messaging: ${highFreqTime}ms for ${messageCount} messages
      Message delivery rate: ${finalReceivedCount}/${messageCount} (${((finalReceivedCount/messageCount)*100).toFixed(1)}%)`);
  });
});