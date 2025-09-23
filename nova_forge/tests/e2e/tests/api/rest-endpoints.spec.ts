import { test, expect } from '@playwright/test';
import { TestHelpers, CustomAssertions, TEST_CONSTANTS } from '../../utils/test-helpers';

test.describe('REST API Endpoints Testing', () => {
  let helpers: TestHelpers;
  let apiURL: string;

  test.beforeEach(async ({ page, baseURL }) => {
    helpers = new TestHelpers(page, baseURL, process.env.API_URL || 'http://localhost:8000');
    apiURL = process.env.API_URL || 'http://localhost:8000';
  });

  test.afterEach(async () => {
    await helpers.cleanupTestData();
  });

  test('Agent Management API - CRUD operations', async () => {
    test.info().annotations.push({
      type: 'api-test',
      description: 'Tests complete CRUD operations for Agent management API'
    });

    // Test CREATE - POST /agents
    const newAgent = {
      name: 'API Test Agent',
      type: 'execution',
      capabilities: ['execution', 'monitoring'],
      description: 'Agent created via API testing',
      configuration: {
        maxConcurrentTasks: 5,
        timeout: 300
      }
    };

    const createResponse = await helpers.apiRequest('POST', '/agents', newAgent);
    CustomAssertions.expectApiResponse(createResponse, 201);

    const createdAgent = createResponse.data;
    expect(createdAgent.id).toBeDefined();
    expect(createdAgent.name).toBe(newAgent.name);
    expect(createdAgent.type).toBe(newAgent.type);
    expect(createdAgent.status).toBe('pending');

    // Test READ - GET /agents/{id}
    const getResponse = await helpers.apiRequest('GET', `/agents/${createdAgent.id}`);
    CustomAssertions.expectApiResponse(getResponse, 200);

    const retrievedAgent = getResponse.data;
    expect(retrievedAgent.id).toBe(createdAgent.id);
    expect(retrievedAgent.name).toBe(newAgent.name);
    expect(retrievedAgent.capabilities).toEqual(newAgent.capabilities);

    // Test READ - GET /agents (list)
    const listResponse = await helpers.apiRequest('GET', '/agents');
    CustomAssertions.expectApiResponse(listResponse, 200);

    const agentList = listResponse.data;
    expect(Array.isArray(agentList)).toBe(true);
    expect(agentList.some(agent => agent.id === createdAgent.id)).toBe(true);

    // Test UPDATE - PUT /agents/{id}
    const updateData = {
      name: 'Updated API Test Agent',
      description: 'Updated description via API',
      capabilities: ['execution', 'monitoring', 'security'],
      configuration: {
        maxConcurrentTasks: 10,
        timeout: 600
      }
    };

    const updateResponse = await helpers.apiRequest('PUT', `/agents/${createdAgent.id}`, updateData);
    CustomAssertions.expectApiResponse(updateResponse, 200);

    const updatedAgent = updateResponse.data;
    expect(updatedAgent.name).toBe(updateData.name);
    expect(updatedAgent.description).toBe(updateData.description);
    expect(updatedAgent.capabilities).toEqual(updateData.capabilities);

    // Test PATCH - PATCH /agents/{id}/status
    const statusUpdateResponse = await helpers.apiRequest('PATCH', `/agents/${createdAgent.id}/status`, {
      status: 'active'
    });
    CustomAssertions.expectApiResponse(statusUpdateResponse, 200);

    expect(statusUpdateResponse.data.status).toBe('active');

    // Test DELETE - DELETE /agents/{id}
    const deleteResponse = await helpers.apiRequest('DELETE', `/agents/${createdAgent.id}`);
    CustomAssertions.expectApiResponse(deleteResponse, 204);

    // Verify deletion
    try {
      await helpers.apiRequest('GET', `/agents/${createdAgent.id}`);
      expect(false).toBe(true); // Should not reach here
    } catch (error) {
      expect(error.response.status).toBe(404);
    }
  });

  test('Task Management API - Complex workflows', async () => {
    test.info().annotations.push({
      type: 'api-test',
      description: 'Tests complex task management workflows via API'
    });

    // Create prerequisite agent
    const agent = await helpers.createTestAgent({
      name: 'Task API Test Agent',
      type: 'execution',
      capabilities: ['execution', 'processing']
    });

    // Create parent task
    const parentTask = {
      title: 'Parent Task',
      description: 'Parent task for dependency testing',
      priority: 'high',
      requiredCapabilities: ['execution'],
      estimatedDuration: 1800
    };

    const parentResponse = await helpers.apiRequest('POST', '/tasks', parentTask);
    CustomAssertions.expectApiResponse(parentResponse, 201);

    const parentTaskData = parentResponse.data;

    // Create dependent task
    const dependentTask = {
      title: 'Dependent Task',
      description: 'Task dependent on parent task',
      priority: 'medium',
      requiredCapabilities: ['processing'],
      dependencies: [
        {
          taskId: parentTaskData.id,
          type: 'blocks'
        }
      ]
    };

    const dependentResponse = await helpers.apiRequest('POST', '/tasks', dependentTask);
    CustomAssertions.expectApiResponse(dependentResponse, 201);

    const dependentTaskData = dependentResponse.data;
    expect(dependentTaskData.status).toBe('blocked');

    // Assign parent task
    const assignResponse = await helpers.apiRequest('POST', `/tasks/${parentTaskData.id}/assign`, {
      agentId: agent.data.id
    });
    CustomAssertions.expectApiResponse(assignResponse, 200);

    // Start parent task
    const startResponse = await helpers.apiRequest('POST', `/tasks/${parentTaskData.id}/start`);
    CustomAssertions.expectApiResponse(startResponse, 200);

    // Add progress updates
    const progressResponse = await helpers.apiRequest('POST', `/tasks/${parentTaskData.id}/progress`, {
      progress: 50,
      notes: 'Task is halfway complete'
    });
    CustomAssertions.expectApiResponse(progressResponse, 200);

    // Complete parent task
    const completeResponse = await helpers.apiRequest('POST', `/tasks/${parentTaskData.id}/complete`, {
      result: 'Parent task completed successfully',
      outputs: {
        dataGenerated: 'parent_task_output.json',
        metrics: {
          duration: 1500,
          successRate: 100
        }
      }
    });
    CustomAssertions.expectApiResponse(completeResponse, 200);

    // Verify dependent task is unblocked
    const dependentCheckResponse = await helpers.apiRequest('GET', `/tasks/${dependentTaskData.id}`);
    CustomAssertions.expectApiResponse(dependentCheckResponse, 200);

    expect(dependentCheckResponse.data.status).toBe('pending');

    // Test task search and filtering
    const searchResponse = await helpers.apiRequest('GET', '/tasks?status=completed&priority=high');
    CustomAssertions.expectApiResponse(searchResponse, 200);

    const searchResults = searchResponse.data;
    expect(Array.isArray(searchResults)).toBe(true);
    expect(searchResults.some(task => task.id === parentTaskData.id)).toBe(true);

    // Test task metrics
    const metricsResponse = await helpers.apiRequest('GET', `/tasks/${parentTaskData.id}/metrics`);
    CustomAssertions.expectApiResponse(metricsResponse, 200);

    const metrics = metricsResponse.data;
    expect(metrics.duration).toBeDefined();
    expect(metrics.successRate).toBeDefined();
  });

  test('Workflow Management API - Orchestration', async () => {
    test.info().annotations.push({
      type: 'api-test',
      description: 'Tests workflow orchestration and management via API'
    });

    // Create workflow template
    const workflowTemplate = {
      name: 'API Test Workflow',
      description: 'Workflow for API testing',
      version: '1.0.0',
      steps: [
        {
          id: 'validate',
          name: 'Validation Step',
          type: 'validation',
          requiredCapabilities: ['validation'],
          configuration: {
            validationRules: ['required_fields', 'data_types']
          }
        },
        {
          id: 'process',
          name: 'Processing Step',
          type: 'processing',
          requiredCapabilities: ['processing'],
          dependencies: ['validate'],
          configuration: {
            processingMode: 'batch',
            timeout: 300
          }
        },
        {
          id: 'notify',
          name: 'Notification Step',
          type: 'notification',
          requiredCapabilities: ['notification'],
          dependencies: ['process'],
          configuration: {
            channels: ['email', 'webhook']
          }
        }
      ],
      triggers: [
        {
          type: 'manual',
          enabled: true
        },
        {
          type: 'scheduled',
          enabled: false,
          schedule: '0 2 * * *'
        }
      ]
    };

    const createWorkflowResponse = await helpers.apiRequest('POST', '/workflows', workflowTemplate);
    CustomAssertions.expectApiResponse(createWorkflowResponse, 201);

    const createdWorkflow = createWorkflowResponse.data;
    expect(createdWorkflow.id).toBeDefined();
    expect(createdWorkflow.status).toBe('draft');

    // Validate workflow
    const validateResponse = await helpers.apiRequest('POST', `/workflows/${createdWorkflow.id}/validate`);
    CustomAssertions.expectApiResponse(validateResponse, 200);

    expect(validateResponse.data.valid).toBe(true);
    expect(Array.isArray(validateResponse.data.validationResults)).toBe(true);

    // Activate workflow
    const activateResponse = await helpers.apiRequest('POST', `/workflows/${createdWorkflow.id}/activate`);
    CustomAssertions.expectApiResponse(activateResponse, 200);

    // Create workflow execution
    const executionData = {
      inputs: {
        data: 'test data for workflow execution',
        parameters: {
          priority: 'high',
          timeout: 1800
        }
      },
      metadata: {
        source: 'api_test',
        requestId: 'test-request-123'
      }
    };

    const executeResponse = await helpers.apiRequest('POST', `/workflows/${createdWorkflow.id}/execute`, executionData);
    CustomAssertions.expectApiResponse(executeResponse, 201);

    const execution = executeResponse.data;
    expect(execution.id).toBeDefined();
    expect(execution.workflowId).toBe(createdWorkflow.id);
    expect(execution.status).toBe('running');

    // Monitor execution progress
    let executionStatus = 'running';
    let attempts = 0;
    while (executionStatus === 'running' && attempts < 10) {
      await new Promise(resolve => setTimeout(resolve, 2000));

      const statusResponse = await helpers.apiRequest('GET', `/workflows/executions/${execution.id}`);
      CustomAssertions.expectApiResponse(statusResponse, 200);

      executionStatus = statusResponse.data.status;
      attempts++;
    }

    // Get execution details
    const executionDetailsResponse = await helpers.apiRequest('GET', `/workflows/executions/${execution.id}/details`);
    CustomAssertions.expectApiResponse(executionDetailsResponse, 200);

    const executionDetails = executionDetailsResponse.data;
    expect(executionDetails.steps).toBeDefined();
    expect(Array.isArray(executionDetails.steps)).toBe(true);
    expect(executionDetails.steps.length).toBe(3);

    // Test workflow metrics
    const workflowMetricsResponse = await helpers.apiRequest('GET', `/workflows/${createdWorkflow.id}/metrics`);
    CustomAssertions.expectApiResponse(workflowMetricsResponse, 200);

    const workflowMetrics = workflowMetricsResponse.data;
    expect(workflowMetrics.totalExecutions).toBeGreaterThan(0);
    expect(workflowMetrics.averageDuration).toBeDefined();
  });

  test('Security and Authentication API', async () => {
    test.info().annotations.push({
      type: 'api-test',
      description: 'Tests security, authentication, and authorization API endpoints'
    });

    // Test authentication
    const authResponse = await helpers.apiRequest('POST', '/auth/login', {
      email: 'admin@test.nova-forge.com',
      password: 'admin123'
    });
    CustomAssertions.expectApiResponse(authResponse, 200);

    const authData = authResponse.data;
    expect(authData.token).toBeDefined();
    expect(authData.user).toBeDefined();
    expect(authData.user.email).toBe('admin@test.nova-forge.com');

    const authToken = authData.token;

    // Test token validation
    const validateTokenResponse = await helpers.apiRequest('GET', '/auth/validate', null);
    // Add authorization header
    validateTokenResponse.config.headers = {
      ...validateTokenResponse.config.headers,
      'Authorization': `Bearer ${authToken}`
    };
    CustomAssertions.expectApiResponse(validateTokenResponse, 200);

    // Test role-based access
    const adminEndpointResponse = await helpers.apiRequest('GET', '/admin/system-status', null);
    adminEndpointResponse.config.headers = {
      'Authorization': `Bearer ${authToken}`
    };
    CustomAssertions.expectApiResponse(adminEndpointResponse, 200);

    // Test security policies API
    const securityPolicy = {
      name: 'API Test Security Policy',
      description: 'Security policy for API testing',
      rules: [
        {
          condition: 'request.path.startsWith("/admin")',
          action: 'require_admin_role'
        },
        {
          condition: 'request.method == "DELETE"',
          action: 'require_confirmation'
        }
      ],
      enabled: true
    };

    const createPolicyResponse = await helpers.apiRequest('POST', '/security/policies', securityPolicy);
    CustomAssertions.expectApiResponse(createPolicyResponse, 201);

    // Test audit logging
    const auditLogResponse = await helpers.apiRequest('GET', '/security/audit-logs?limit=10');
    CustomAssertions.expectApiResponse(auditLogResponse, 200);

    const auditLogs = auditLogResponse.data;
    expect(Array.isArray(auditLogs)).toBe(true);

    // Test security scan trigger
    const scanResponse = await helpers.apiRequest('POST', '/security/scans', {
      type: 'vulnerability_scan',
      target: 'system',
      depth: 'medium'
    });
    CustomAssertions.expectApiResponse(scanResponse, 201);

    // Test logout
    const logoutResponse = await helpers.apiRequest('POST', '/auth/logout', null);
    CustomAssertions.expectApiResponse(logoutResponse, 200);

    // Verify token is invalidated
    try {
      const invalidTokenResponse = await helpers.apiRequest('GET', '/auth/validate', null);
      invalidTokenResponse.config.headers = {
        'Authorization': `Bearer ${authToken}`
      };
      expect(false).toBe(true); // Should not reach here
    } catch (error) {
      expect(error.response.status).toBe(401);
    }
  });

  test('Monitoring and Metrics API', async () => {
    test.info().annotations.push({
      type: 'api-test',
      description: 'Tests monitoring and metrics collection API endpoints'
    });

    // Create test agent for metrics
    const metricsAgent = await helpers.createTestAgent({
      name: 'Metrics API Test Agent',
      type: 'monitoring',
      capabilities: ['monitoring', 'metrics_collection']
    });

    // Test metrics submission
    const metricsData = [
      {
        metric: 'cpu_usage_percent',
        value: 45.7,
        timestamp: new Date().toISOString(),
        tags: {
          agent: metricsAgent.data.id,
          environment: 'test'
        }
      },
      {
        metric: 'memory_usage_percent',
        value: 62.3,
        timestamp: new Date().toISOString(),
        tags: {
          agent: metricsAgent.data.id,
          environment: 'test'
        }
      },
      {
        metric: 'task_completion_rate',
        value: 95.5,
        timestamp: new Date().toISOString(),
        tags: {
          agent: metricsAgent.data.id,
          period: 'hourly'
        }
      }
    ];

    const submitMetricsResponse = await helpers.apiRequest('POST', '/monitoring/metrics', {
      metrics: metricsData
    });
    CustomAssertions.expectApiResponse(submitMetricsResponse, 201);

    // Test metrics retrieval
    const getMetricsResponse = await helpers.apiRequest('GET', `/monitoring/metrics?agent=${metricsAgent.data.id}&metric=cpu_usage_percent&timeRange=1h`);
    CustomAssertions.expectApiResponse(getMetricsResponse, 200);

    const retrievedMetrics = getMetricsResponse.data;
    expect(Array.isArray(retrievedMetrics)).toBe(true);
    expect(retrievedMetrics.length).toBeGreaterThan(0);

    // Test aggregated metrics
    const aggregatedResponse = await helpers.apiRequest('GET', `/monitoring/metrics/aggregated?agent=${metricsAgent.data.id}&metric=cpu_usage_percent&aggregation=avg&window=5m`);
    CustomAssertions.expectApiResponse(aggregatedResponse, 200);

    const aggregatedData = aggregatedResponse.data;
    expect(aggregatedData.value).toBeDefined();
    expect(aggregatedData.aggregation).toBe('avg');

    // Test alert rules
    const alertRule = {
      name: 'High CPU Usage Alert',
      description: 'Alert when CPU usage exceeds threshold',
      metric: 'cpu_usage_percent',
      condition: 'greater_than',
      threshold: 80,
      duration: 300, // 5 minutes
      severity: 'warning',
      enabled: true,
      notifications: [
        {
          type: 'email',
          target: 'ops@test.nova-forge.com'
        }
      ]
    };

    const createAlertResponse = await helpers.apiRequest('POST', '/monitoring/alerts/rules', alertRule);
    CustomAssertions.expectApiResponse(createAlertResponse, 201);

    // Test health check endpoints
    const healthResponse = await helpers.apiRequest('GET', '/health');
    CustomAssertions.expectApiResponse(healthResponse, 200);

    const healthData = healthResponse.data;
    expect(healthData.status).toBe('healthy');
    expect(healthData.timestamp).toBeDefined();

    // Test detailed health check
    const detailedHealthResponse = await helpers.apiRequest('GET', '/health/detailed');
    CustomAssertions.expectApiResponse(detailedHealthResponse, 200);

    const detailedHealth = detailedHealthResponse.data;
    expect(detailedHealth.database).toBeDefined();
    expect(detailedHealth.redis).toBeDefined();
    expect(detailedHealth.external_services).toBeDefined();
  });

  test('Data Management and Export API', async () => {
    test.info().annotations.push({
      type: 'api-test',
      description: 'Tests data management, import/export, and backup API endpoints'
    });

    // Create test data for export
    const testAgents = [];
    for (let i = 0; i < 5; i++) {
      const agent = await helpers.createTestAgent({
        name: `Export Test Agent ${i + 1}`,
        type: 'execution',
        capabilities: ['execution']
      });
      testAgents.push(agent.data);
    }

    const testTasks = [];
    for (let i = 0; i < 10; i++) {
      const task = await helpers.createTestTask({
        title: `Export Test Task ${i + 1}`,
        assignedAgent: testAgents[i % 5].id
      });
      testTasks.push(task.data);
    }

    // Test data export
    const exportResponse = await helpers.apiRequest('POST', '/data/export', {
      entities: ['agents', 'tasks'],
      format: 'json',
      filters: {
        agents: { name: { contains: 'Export Test' } },
        tasks: { title: { contains: 'Export Test' } }
      },
      includeMetadata: true
    });
    CustomAssertions.expectApiResponse(exportResponse, 201);

    const exportJob = exportResponse.data;
    expect(exportJob.id).toBeDefined();
    expect(exportJob.status).toBe('queued');

    // Monitor export job
    let exportStatus = 'queued';
    let attempts = 0;
    while (exportStatus !== 'completed' && exportStatus !== 'failed' && attempts < 10) {
      await new Promise(resolve => setTimeout(resolve, 2000));

      const statusResponse = await helpers.apiRequest('GET', `/data/export/${exportJob.id}/status`);
      CustomAssertions.expectApiResponse(statusResponse, 200);

      exportStatus = statusResponse.data.status;
      attempts++;
    }

    expect(exportStatus).toBe('completed');

    // Download export file
    const downloadResponse = await helpers.apiRequest('GET', `/data/export/${exportJob.id}/download`);
    CustomAssertions.expectApiResponse(downloadResponse, 200);

    const exportData = downloadResponse.data;
    expect(exportData.metadata).toBeDefined();
    expect(exportData.data).toBeDefined();
    expect(exportData.data.agents).toBeDefined();
    expect(exportData.data.tasks).toBeDefined();

    // Test data import
    const importData = {
      agents: [
        {
          name: 'Imported Test Agent',
          type: 'monitoring',
          capabilities: ['monitoring'],
          description: 'Agent imported via API'
        }
      ],
      tasks: [
        {
          title: 'Imported Test Task',
          description: 'Task imported via API',
          priority: 'low'
        }
      ]
    };

    const importResponse = await helpers.apiRequest('POST', '/data/import', {
      data: importData,
      options: {
        validateBeforeImport: true,
        skipDuplicates: true,
        createMissingReferences: true
      }
    });
    CustomAssertions.expectApiResponse(importResponse, 201);

    const importJob = importResponse.data;
    expect(importJob.id).toBeDefined();

    // Test backup creation
    const backupResponse = await helpers.apiRequest('POST', '/data/backup', {
      type: 'full',
      description: 'API test backup',
      compression: 'gzip',
      encryption: true
    });
    CustomAssertions.expectApiResponse(backupResponse, 201);

    const backupJob = backupResponse.data;
    expect(backupJob.id).toBeDefined();

    // Test backup listing
    const backupListResponse = await helpers.apiRequest('GET', '/data/backups');
    CustomAssertions.expectApiResponse(backupListResponse, 200);

    const backups = backupListResponse.data;
    expect(Array.isArray(backups)).toBe(true);
    expect(backups.some(backup => backup.id === backupJob.id)).toBe(true);

    // Test data validation
    const validationResponse = await helpers.apiRequest('POST', '/data/validate', {
      entities: ['agents', 'tasks'],
      checks: ['referential_integrity', 'data_consistency', 'schema_compliance']
    });
    CustomAssertions.expectApiResponse(validationResponse, 200);

    const validationResults = validationResponse.data;
    expect(validationResults.overall_status).toBeDefined();
    expect(validationResults.details).toBeDefined();
  });

  test('API Performance and Rate Limiting', async () => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests API performance benchmarks and rate limiting'
    });

    const startTime = Date.now();

    // Test concurrent API requests
    const concurrentRequests = 10;
    const promises = [];

    for (let i = 0; i < concurrentRequests; i++) {
      promises.push(helpers.apiRequest('GET', '/health'));
    }

    const responses = await Promise.all(promises);
    const concurrentRequestTime = Date.now() - startTime;

    // Verify all requests succeeded
    responses.forEach(response => {
      CustomAssertions.expectApiResponse(response, 200);
    });

    CustomAssertions.expectPerformance(concurrentRequestTime, 5000); // 5 seconds max

    // Test API rate limiting
    const rateLimitStartTime = Date.now();
    const rapidRequests = [];

    // Send rapid requests to trigger rate limiting
    for (let i = 0; i < 100; i++) {
      rapidRequests.push(
        helpers.apiRequest('GET', '/agents').catch(error => error.response)
      );
    }

    const rateLimitResponses = await Promise.all(rapidRequests);

    // Check that some requests were rate limited
    const rateLimitedCount = rateLimitResponses.filter(
      response => response.status === 429
    ).length;

    expect(rateLimitedCount).toBeGreaterThan(0);

    // Test API response times
    const endpointPerformanceTests = [
      { endpoint: '/health', maxTime: 100 },
      { endpoint: '/agents', maxTime: 500 },
      { endpoint: '/tasks', maxTime: 500 },
      { endpoint: '/workflows', maxTime: 1000 },
      { endpoint: '/monitoring/metrics?limit=10', maxTime: 1000 }
    ];

    for (const test of endpointPerformanceTests) {
      const testStartTime = Date.now();
      const response = await helpers.apiRequest('GET', test.endpoint);
      const responseTime = Date.now() - testStartTime;

      CustomAssertions.expectApiResponse(response, 200);
      CustomAssertions.expectPerformance(responseTime, test.maxTime);

      console.log(`${test.endpoint}: ${responseTime}ms`);
    }

    console.log(`API Performance Results:
      Concurrent requests (${concurrentRequests}): ${concurrentRequestTime}ms
      Rate limited requests: ${rateLimitedCount}/100`);
  });
});