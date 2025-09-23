import { test, expect } from '@playwright/test';
import { TestHelpers, CustomAssertions, TEST_CONSTANTS } from '../../utils/test-helpers';

test.describe('External Service Integration Testing', () => {
  let helpers: TestHelpers;

  test.beforeEach(async ({ page, baseURL }) => {
    helpers = new TestHelpers(page, baseURL, process.env.API_URL || 'http://localhost:8000');
  });

  test.afterEach(async () => {
    await helpers.cleanupTestData();
  });

  test('External API connector configuration and testing', async () => {
    test.info().annotations.push({
      type: 'external-integration-test',
      description: 'Tests configuration and connectivity to external API services'
    });

    // Configure external API connector
    const connectorConfig = {
      name: 'test-external-api',
      type: 'rest_api',
      description: 'Test external API connector',
      base_url: 'https://jsonplaceholder.typicode.com',
      authentication: {
        type: 'none' // Using public API for testing
      },
      rate_limiting: {
        requests_per_minute: 60,
        burst_limit: 10
      },
      retry_policy: {
        max_retries: 3,
        backoff_strategy: 'exponential',
        initial_delay_ms: 1000
      },
      timeout_ms: 10000,
      health_check: {
        endpoint: '/posts/1',
        interval_seconds: 300,
        expected_status: 200
      }
    };

    const createConnectorResponse = await helpers.apiRequest('POST', '/connectors/external', connectorConfig);
    CustomAssertions.expectApiResponse(createConnectorResponse, 201);

    const connectorId = createConnectorResponse.data.connector_id;
    expect(connectorId).toBeDefined();
    expect(createConnectorResponse.data.status).toBe('configured');

    // Test connector connectivity
    const connectivityResponse = await helpers.apiRequest('POST', `/connectors/external/${connectorId}/test-connection`);
    CustomAssertions.expectApiResponse(connectivityResponse, 200);

    expect(connectivityResponse.data.connection_successful).toBe(true);
    expect(connectivityResponse.data.response_time_ms).toBeLessThan(5000);

    // Test connector health check
    const healthCheckResponse = await helpers.apiRequest('GET', `/connectors/external/${connectorId}/health`);
    CustomAssertions.expectApiResponse(healthCheckResponse, 200);

    expect(healthCheckResponse.data.status).toBe('healthy');
    expect(healthCheckResponse.data.last_check).toBeDefined();

    // Configure API endpoints
    const endpointConfigs = [
      {
        name: 'get_posts',
        method: 'GET',
        path: '/posts',
        description: 'Retrieve all posts',
        parameters: {
          query: ['_limit', '_page'],
          headers: ['Content-Type']
        },
        response_mapping: {
          'id': 'post_id',
          'title': 'post_title',
          'body': 'post_content',
          'userId': 'author_id'
        }
      },
      {
        name: 'get_post',
        method: 'GET',
        path: '/posts/{id}',
        description: 'Retrieve specific post',
        parameters: {
          path: ['id'],
          headers: ['Content-Type']
        }
      },
      {
        name: 'create_post',
        method: 'POST',
        path: '/posts',
        description: 'Create new post',
        parameters: {
          body: ['title', 'body', 'userId'],
          headers: ['Content-Type']
        }
      }
    ];

    for (const endpointConfig of endpointConfigs) {
      const endpointResponse = await helpers.apiRequest('POST', `/connectors/external/${connectorId}/endpoints`, endpointConfig);
      CustomAssertions.expectApiResponse(endpointResponse, 201);
    }

    // Test endpoint execution
    const getPosts = await helpers.apiRequest('POST', `/connectors/external/${connectorId}/execute`, {
      endpoint: 'get_posts',
      parameters: {
        query: { _limit: 5 }
      }
    });
    CustomAssertions.expectApiResponse(getPosts, 200);

    expect(Array.isArray(getPosts.data.result)).toBe(true);
    expect(getPosts.data.result.length).toBe(5);

    const getPost = await helpers.apiRequest('POST', `/connectors/external/${connectorId}/execute`, {
      endpoint: 'get_post',
      parameters: {
        path: { id: 1 }
      }
    });
    CustomAssertions.expectApiResponse(getPost, 200);

    expect(getPost.data.result.id).toBe(1);
    expect(getPost.data.result.title).toBeDefined();

    // Test error handling
    const errorTest = await helpers.apiRequest('POST', `/connectors/external/${connectorId}/execute`, {
      endpoint: 'get_post',
      parameters: {
        path: { id: 99999 } // Non-existent post
      }
    });

    expect(errorTest.status).toBe(404);
    expect(errorTest.data.error_type).toBe('not_found');
  });

  test('Service discovery and registration', async () => {
    test.info().annotations.push({
      type: 'external-integration-test',
      description: 'Tests service discovery and automatic registration of external services'
    });

    // Register a mock external service
    const serviceRegistration = {
      service_name: 'mock-analytics-service',
      service_type: 'analytics',
      version: '1.0.0',
      endpoints: [
        'http://localhost:9001',
        'http://localhost:9002'
      ],
      health_check_path: '/health',
      capabilities: ['data_processing', 'report_generation', 'real_time_analytics'],
      metadata: {
        description: 'Mock analytics service for testing',
        environment: 'test',
        team: 'platform'
      },
      load_balancing: {
        strategy: 'round_robin',
        health_check_interval: 30
      }
    };

    const registerResponse = await helpers.apiRequest('POST', '/services/discovery/register', serviceRegistration);
    CustomAssertions.expectApiResponse(registerResponse, 201);

    const serviceId = registerResponse.data.service_id;
    expect(serviceId).toBeDefined();

    // Test service discovery
    const discoveryResponse = await helpers.apiRequest('GET', '/services/discovery/services?type=analytics');
    CustomAssertions.expectApiResponse(discoveryResponse, 200);

    const services = discoveryResponse.data.services;
    expect(services.length).toBeGreaterThan(0);

    const mockService = services.find(s => s.service_name === 'mock-analytics-service');
    expect(mockService).toBeDefined();
    expect(mockService.status).toBe('registered');

    // Test service lookup by capability
    const capabilityLookup = await helpers.apiRequest('GET', '/services/discovery/by-capability/data_processing');
    CustomAssertions.expectApiResponse(capabilityLookup, 200);

    const capabilityServices = capabilityLookup.data.services;
    expect(capabilityServices.some(s => s.service_name === 'mock-analytics-service')).toBe(true);

    // Test service health monitoring
    const healthMonitorResponse = await helpers.apiRequest('POST', `/services/discovery/${serviceId}/health-check`);
    // May return 200 or 503 depending on whether mock service is actually running
    expect([200, 503]).toContain(healthMonitorResponse.status);

    // Test service load balancing
    const loadBalanceResponse = await helpers.apiRequest('GET', `/services/discovery/${serviceId}/endpoint`);
    CustomAssertions.expectApiResponse(loadBalanceResponse, 200);

    expect(serviceRegistration.endpoints).toContain(loadBalanceResponse.data.endpoint);

    // Test service deregistration
    const deregisterResponse = await helpers.apiRequest('DELETE', `/services/discovery/${serviceId}`);
    CustomAssertions.expectApiResponse(deregisterResponse, 200);

    // Verify service is no longer discoverable
    const postDeregisterResponse = await helpers.apiRequest('GET', `/services/discovery/services/${serviceId}`);
    expect(postDeregisterResponse.status).toBe(404);
  });

  test('Message queue integration and reliability', async () => {
    test.info().annotations.push({
      type: 'external-integration-test',
      description: 'Tests message queue integration for reliable message processing'
    });

    // Configure message queue connector
    const queueConfig = {
      name: 'test-message-queue',
      type: 'rabbitmq', // or 'kafka', 'sqs', etc.
      connection: {
        host: 'localhost',
        port: 5672,
        virtual_host: '/test',
        username: 'test_user',
        password: 'test_password'
      },
      queues: [
        {
          name: 'task-queue',
          durable: true,
          auto_delete: false,
          routing_key: 'tasks.#'
        },
        {
          name: 'notification-queue',
          durable: true,
          auto_delete: false,
          routing_key: 'notifications.#'
        }
      ],
      exchanges: [
        {
          name: 'nova-forge-exchange',
          type: 'topic',
          durable: true
        }
      ]
    };

    const queueConnectorResponse = await helpers.apiRequest('POST', '/connectors/message-queue', queueConfig);
    CustomAssertions.expectApiResponse(queueConnectorResponse, 201);

    const queueConnectorId = queueConnectorResponse.data.connector_id;

    // Test message publishing
    const publishMessage = {
      exchange: 'nova-forge-exchange',
      routing_key: 'tasks.created',
      message: {
        task_id: 'test-task-001',
        title: 'Test Task from E2E',
        priority: 'high',
        created_at: new Date().toISOString()
      },
      properties: {
        persistent: true,
        correlation_id: 'test-correlation-001',
        reply_to: 'response-queue'
      }
    };

    const publishResponse = await helpers.apiRequest('POST', `/connectors/message-queue/${queueConnectorId}/publish`, publishMessage);
    CustomAssertions.expectApiResponse(publishResponse, 200);

    expect(publishResponse.data.message_id).toBeDefined();

    // Test message consumption
    const consumeResponse = await helpers.apiRequest('POST', `/connectors/message-queue/${queueConnectorId}/consume`, {
      queue: 'task-queue',
      max_messages: 5,
      timeout_seconds: 10,
      auto_ack: false
    });
    CustomAssertions.expectApiResponse(consumeResponse, 200);

    const messages = consumeResponse.data.messages;
    expect(messages.length).toBeGreaterThan(0);

    const testMessage = messages.find(m => m.body.task_id === 'test-task-001');
    expect(testMessage).toBeDefined();
    expect(testMessage.properties.correlation_id).toBe('test-correlation-001');

    // Test message acknowledgment
    const ackResponse = await helpers.apiRequest('POST', `/connectors/message-queue/${queueConnectorId}/ack`, {
      delivery_tag: testMessage.delivery_tag
    });
    CustomAssertions.expectApiResponse(ackResponse, 200);

    // Test dead letter queue handling
    const dlqMessage = {
      exchange: 'nova-forge-exchange',
      routing_key: 'tasks.failed',
      message: {
        task_id: 'failing-task-001',
        error: 'Simulated processing error',
        retry_count: 3
      }
    };

    const dlqPublishResponse = await helpers.apiRequest('POST', `/connectors/message-queue/${queueConnectorId}/publish`, dlqMessage);
    CustomAssertions.expectApiResponse(dlqPublishResponse, 200);

    // Test queue statistics
    const queueStatsResponse = await helpers.apiRequest('GET', `/connectors/message-queue/${queueConnectorId}/stats`);
    CustomAssertions.expectApiResponse(queueStatsResponse, 200);

    const queueStats = queueStatsResponse.data;
    expect(queueStats.queues['task-queue']).toBeDefined();
    expect(queueStats.queues['task-queue'].messages_published).toBeGreaterThan(0);

    // Test connection resilience
    const resilenceTestResponse = await helpers.apiRequest('POST', `/connectors/message-queue/${queueConnectorId}/test-resilience`, {
      simulate_connection_loss: true,
      duration_seconds: 5
    });
    CustomAssertions.expectApiResponse(resilenceTestResponse, 200);

    expect(resilenceTestResponse.data.reconnection_successful).toBe(true);
    expect(resilenceTestResponse.data.messages_lost).toBe(0);
  });

  test('Third-party webhook integration', async () => {
    test.info().annotations.push({
      type: 'external-integration-test',
      description: 'Tests webhook integration for receiving and sending external notifications'
    });

    // Configure webhook endpoint
    const webhookConfig = {
      name: 'test-webhook-endpoint',
      description: 'Test webhook for external integrations',
      url_path: '/webhooks/test-integration',
      authentication: {
        type: 'signature',
        secret: 'test-webhook-secret-123',
        algorithm: 'sha256'
      },
      event_types: ['task_completed', 'agent_status_changed', 'system_alert'],
      payload_format: 'json',
      retry_policy: {
        max_retries: 3,
        retry_delay_seconds: [1, 5, 15]
      }
    };

    const webhookResponse = await helpers.apiRequest('POST', '/webhooks/endpoints', webhookConfig);
    CustomAssertions.expectApiResponse(webhookResponse, 201);

    const webhookId = webhookResponse.data.webhook_id;
    const webhookUrl = webhookResponse.data.url;

    // Configure outgoing webhook subscribers
    const subscriberConfig = {
      name: 'external-monitoring-system',
      description: 'External monitoring system webhook subscriber',
      target_url: 'https://webhook.site/unique-test-id', // Using webhook.site for testing
      event_filters: ['system_alert', 'agent_status_changed'],
      authentication: {
        type: 'bearer_token',
        token: 'test-bearer-token-123'
      },
      format: {
        template: 'standard',
        include_metadata: true
      }
    };

    const subscriberResponse = await helpers.apiRequest('POST', `/webhooks/endpoints/${webhookId}/subscribers`, subscriberConfig);
    CustomAssertions.expectApiResponse(subscriberResponse, 201);

    const subscriberId = subscriberResponse.data.subscriber_id;

    // Test incoming webhook processing
    const incomingPayload = {
      event_type: 'external_system_update',
      timestamp: new Date().toISOString(),
      source: 'external-ci-system',
      data: {
        build_id: 'build-12345',
        status: 'completed',
        artifacts: ['artifact1.zip', 'artifact2.zip'],
        duration_seconds: 240
      }
    };

    // Simulate webhook call with proper signature
    const crypto = require('crypto');
    const signature = crypto
      .createHmac('sha256', 'test-webhook-secret-123')
      .update(JSON.stringify(incomingPayload))
      .digest('hex');

    const incomingWebhookResponse = await helpers.apiRequest('POST', webhookUrl, incomingPayload, {
      headers: {
        'X-Signature': `sha256=${signature}`,
        'Content-Type': 'application/json'
      }
    });
    CustomAssertions.expectApiResponse(incomingWebhookResponse, 200);

    // Verify webhook was processed
    const webhookLogsResponse = await helpers.apiRequest('GET', `/webhooks/endpoints/${webhookId}/logs?limit=10`);
    CustomAssertions.expectApiResponse(webhookLogsResponse, 200);

    const logs = webhookLogsResponse.data.logs;
    expect(logs.length).toBeGreaterThan(0);

    const testLog = logs.find(log => log.event_type === 'external_system_update');
    expect(testLog).toBeDefined();
    expect(testLog.status).toBe('processed');

    // Test outgoing webhook delivery
    const outgoingEvent = {
      event_type: 'system_alert',
      alert_id: 'alert-789',
      severity: 'warning',
      message: 'High CPU usage detected on server cluster',
      timestamp: new Date().toISOString(),
      metadata: {
        server_cluster: 'production-web',
        cpu_usage: 85.5,
        threshold: 80
      }
    };

    const triggerWebhookResponse = await helpers.apiRequest('POST', `/webhooks/endpoints/${webhookId}/trigger`, {
      event: outgoingEvent,
      subscribers: [subscriberId]
    });
    CustomAssertions.expectApiResponse(triggerWebhookResponse, 200);

    expect(triggerWebhookResponse.data.deliveries_queued).toBe(1);

    // Check delivery status
    await new Promise(resolve => setTimeout(resolve, 2000));

    const deliveryStatusResponse = await helpers.apiRequest('GET', `/webhooks/subscribers/${subscriberId}/deliveries?limit=5`);
    CustomAssertions.expectApiResponse(deliveryStatusResponse, 200);

    const deliveries = deliveryStatusResponse.data.deliveries;
    expect(deliveries.length).toBeGreaterThan(0);

    const testDelivery = deliveries.find(d => d.event_type === 'system_alert');
    expect(testDelivery).toBeDefined();
    expect(['delivered', 'failed']).toContain(testDelivery.status);

    // Test webhook retry mechanism
    const retryTestResponse = await helpers.apiRequest('POST', `/webhooks/subscribers/${subscriberId}/test-retry`);
    CustomAssertions.expectApiResponse(retryTestResponse, 200);

    expect(retryTestResponse.data.retry_attempts).toBeGreaterThan(0);

    // Test webhook security validation
    const invalidSignaturePayload = {
      event_type: 'malicious_event',
      data: 'potentially harmful data'
    };

    const invalidSignature = 'invalid-signature';

    const securityTestResponse = await helpers.apiRequest('POST', webhookUrl, invalidSignaturePayload, {
      headers: {
        'X-Signature': `sha256=${invalidSignature}`,
        'Content-Type': 'application/json'
      }
    });

    expect(securityTestResponse.status).toBe(401); // Unauthorized due to invalid signature
  });

  test('External storage integration and file operations', async () => {
    test.info().annotations.push({
      type: 'external-integration-test',
      description: 'Tests integration with external storage systems for file operations'
    });

    // Configure external storage connector
    const storageConfig = {
      name: 'test-cloud-storage',
      type: 's3_compatible',
      description: 'Test cloud storage integration',
      connection: {
        endpoint: process.env.TEST_S3_ENDPOINT || 'http://localhost:9000', // MinIO for testing
        access_key: process.env.TEST_S3_ACCESS_KEY || 'testuser',
        secret_key: process.env.TEST_S3_SECRET_KEY || 'testpass123',
        region: 'us-east-1',
        bucket: 'nova-forge-test'
      },
      features: {
        versioning: true,
        encryption: true,
        lifecycle_management: true
      }
    };

    const storageConnectorResponse = await helpers.apiRequest('POST', '/connectors/storage', storageConfig);
    CustomAssertions.expectApiResponse(storageConnectorResponse, 201);

    const storageConnectorId = storageConnectorResponse.data.connector_id;

    // Test bucket operations
    const bucketTestResponse = await helpers.apiRequest('POST', `/connectors/storage/${storageConnectorId}/test-bucket`);
    CustomAssertions.expectApiResponse(bucketTestResponse, 200);

    expect(bucketTestResponse.data.bucket_accessible).toBe(true);

    // Test file upload
    const fileContent = 'This is test content for E2E storage integration testing';
    const uploadResponse = await helpers.apiRequest('POST', `/connectors/storage/${storageConnectorId}/upload`, {
      file_path: 'test-files/e2e-test.txt',
      content: Buffer.from(fileContent).toString('base64'),
      content_type: 'text/plain',
      metadata: {
        source: 'e2e-test',
        created_by: 'test-user',
        purpose: 'integration-testing'
      }
    });
    CustomAssertions.expectApiResponse(uploadResponse, 200);

    const fileId = uploadResponse.data.file_id;
    expect(fileId).toBeDefined();

    // Test file download
    const downloadResponse = await helpers.apiRequest('GET', `/connectors/storage/${storageConnectorId}/download/${fileId}`);
    CustomAssertions.expectApiResponse(downloadResponse, 200);

    const downloadedContent = Buffer.from(downloadResponse.data.content, 'base64').toString();
    expect(downloadedContent).toBe(fileContent);

    // Test file metadata retrieval
    const metadataResponse = await helpers.apiRequest('GET', `/connectors/storage/${storageConnectorId}/metadata/${fileId}`);
    CustomAssertions.expectApiResponse(metadataResponse, 200);

    const metadata = metadataResponse.data;
    expect(metadata.file_size).toBe(fileContent.length);
    expect(metadata.content_type).toBe('text/plain');
    expect(metadata.custom_metadata.source).toBe('e2e-test');

    // Test file listing
    const listResponse = await helpers.apiRequest('GET', `/connectors/storage/${storageConnectorId}/list?prefix=test-files/`);
    CustomAssertions.expectApiResponse(listResponse, 200);

    const files = listResponse.data.files;
    expect(files.length).toBeGreaterThan(0);
    expect(files.some(f => f.file_path === 'test-files/e2e-test.txt')).toBe(true);

    // Test file versioning
    const newContent = 'Updated content for versioning test';
    const versionUploadResponse = await helpers.apiRequest('POST', `/connectors/storage/${storageConnectorId}/upload`, {
      file_path: 'test-files/e2e-test.txt',
      content: Buffer.from(newContent).toString('base64'),
      content_type: 'text/plain',
      create_version: true
    });
    CustomAssertions.expectApiResponse(versionUploadResponse, 200);

    // Test version listing
    const versionsResponse = await helpers.apiRequest('GET', `/connectors/storage/${storageConnectorId}/versions/${fileId}`);
    CustomAssertions.expectApiResponse(versionsResponse, 200);

    const versions = versionsResponse.data.versions;
    expect(versions.length).toBe(2);

    // Test file sharing/presigned URLs
    const shareResponse = await helpers.apiRequest('POST', `/connectors/storage/${storageConnectorId}/share`, {
      file_id: fileId,
      expiry_hours: 1,
      permissions: ['read']
    });
    CustomAssertions.expectApiResponse(shareResponse, 200);

    const shareUrl = shareResponse.data.share_url;
    expect(shareUrl).toBeDefined();
    expect(shareUrl).toContain('http');

    // Test bulk operations
    const bulkFiles = Array.from({ length: 5 }, (_, i) => ({
      file_path: `test-files/bulk-${i}.txt`,
      content: Buffer.from(`Bulk file content ${i}`).toString('base64'),
      content_type: 'text/plain'
    }));

    const bulkUploadResponse = await helpers.apiRequest('POST', `/connectors/storage/${storageConnectorId}/bulk-upload`, {
      files: bulkFiles
    });
    CustomAssertions.expectApiResponse(bulkUploadResponse, 200);

    expect(bulkUploadResponse.data.uploaded_count).toBe(5);
    expect(bulkUploadResponse.data.failed_count).toBe(0);

    // Test storage statistics
    const statsResponse = await helpers.apiRequest('GET', `/connectors/storage/${storageConnectorId}/statistics`);
    CustomAssertions.expectApiResponse(statsResponse, 200);

    const stats = statsResponse.data;
    expect(stats.total_files).toBeGreaterThanOrEqual(6);
    expect(stats.total_size_bytes).toBeGreaterThan(0);

    // Cleanup test files
    const cleanupResponse = await helpers.apiRequest('DELETE', `/connectors/storage/${storageConnectorId}/cleanup`, {
      prefix: 'test-files/',
      confirm: true
    });
    CustomAssertions.expectApiResponse(cleanupResponse, 200);

    console.log(`External Storage Integration Results:
      Files uploaded: ${bulkUploadResponse.data.uploaded_count + 1}
      Total storage used: ${stats.total_size_bytes} bytes
      Versions created: ${versions.length}
      Files cleaned up: ${cleanupResponse.data.deleted_count}`);
  });

  test('External monitoring and alerting integration', async () => {
    test.info().annotations.push({
      type: 'external-integration-test',
      description: 'Tests integration with external monitoring and alerting systems'
    });

    // Configure external monitoring integration
    const monitoringConfig = {
      name: 'test-monitoring-integration',
      type: 'prometheus',
      description: 'Integration with Prometheus monitoring',
      connection: {
        endpoint: process.env.TEST_PROMETHEUS_URL || 'http://localhost:9090',
        authentication: {
          type: 'basic',
          username: 'admin',
          password: 'admin123'
        }
      },
      metric_mappings: [
        {
          nova_metric: 'agent_cpu_usage',
          prometheus_metric: 'nova_agent_cpu_usage_percent',
          labels: ['agent_id', 'agent_type']
        },
        {
          nova_metric: 'task_completion_rate',
          prometheus_metric: 'nova_task_completion_rate',
          labels: ['priority', 'type']
        }
      ],
      alert_rules: [
        {
          name: 'high_agent_cpu_usage',
          expression: 'nova_agent_cpu_usage_percent > 80',
          duration: '5m',
          severity: 'warning'
        }
      ]
    };

    const monitoringResponse = await helpers.apiRequest('POST', '/integrations/monitoring', monitoringConfig);
    CustomAssertions.expectApiResponse(monitoringResponse, 201);

    const integrationId = monitoringResponse.data.integration_id;

    // Test metric export
    const testMetrics = [
      {
        metric: 'agent_cpu_usage',
        value: 75.5,
        labels: { agent_id: 'agent-001', agent_type: 'execution' },
        timestamp: new Date().toISOString()
      },
      {
        metric: 'task_completion_rate',
        value: 95.2,
        labels: { priority: 'high', type: 'data_processing' },
        timestamp: new Date().toISOString()
      }
    ];

    const exportMetricsResponse = await helpers.apiRequest('POST', `/integrations/monitoring/${integrationId}/export-metrics`, {
      metrics: testMetrics
    });
    CustomAssertions.expectApiResponse(exportMetricsResponse, 200);

    expect(exportMetricsResponse.data.metrics_exported).toBe(2);

    // Test alert rule synchronization
    const syncAlertsResponse = await helpers.apiRequest('POST', `/integrations/monitoring/${integrationId}/sync-alerts`);
    CustomAssertions.expectApiResponse(syncAlertsResponse, 200);

    expect(syncAlertsResponse.data.rules_synchronized).toBeGreaterThan(0);

    // Test query execution
    const queryResponse = await helpers.apiRequest('POST', `/integrations/monitoring/${integrationId}/query`, {
      query: 'nova_agent_cpu_usage_percent',
      time_range: '1h'
    });
    CustomAssertions.expectApiResponse(queryResponse, 200);

    const queryResults = queryResponse.data.results;
    expect(Array.isArray(queryResults)).toBe(true);

    // Configure external alerting integration
    const alertingConfig = {
      name: 'test-alerting-integration',
      type: 'pagerduty',
      description: 'Integration with PagerDuty alerting',
      connection: {
        api_key: process.env.TEST_PAGERDUTY_API_KEY || 'test-api-key',
        service_id: 'test-service-id'
      },
      alert_mappings: [
        {
          nova_severity: 'critical',
          pagerduty_urgency: 'high',
          escalation_policy: 'default'
        },
        {
          nova_severity: 'warning',
          pagerduty_urgency: 'low',
          escalation_policy: 'default'
        }
      ]
    };

    const alertingResponse = await helpers.apiRequest('POST', '/integrations/alerting', alertingConfig);
    CustomAssertions.expectApiResponse(alertingResponse, 201);

    const alertingIntegrationId = alertingResponse.data.integration_id;

    // Test alert forwarding
    const testAlert = {
      alert_id: 'nova-alert-001',
      title: 'High CPU Usage Alert',
      description: 'Agent CPU usage has exceeded 80% for more than 5 minutes',
      severity: 'warning',
      source: 'nova-forge-monitoring',
      affected_resources: ['agent-001'],
      metadata: {
        cpu_usage: 85.3,
        threshold: 80,
        duration: '6m'
      }
    };

    const forwardAlertResponse = await helpers.apiRequest('POST', `/integrations/alerting/${alertingIntegrationId}/forward-alert`, {
      alert: testAlert
    });
    CustomAssertions.expectApiResponse(forwardAlertResponse, 200);

    expect(forwardAlertResponse.data.incident_id).toBeDefined();

    // Test alert resolution
    const resolveAlertResponse = await helpers.apiRequest('POST', `/integrations/alerting/${alertingIntegrationId}/resolve-alert`, {
      alert_id: 'nova-alert-001',
      resolution_note: 'CPU usage returned to normal levels'
    });
    CustomAssertions.expectApiResponse(resolveAlertResponse, 200);

    // Test integration health
    const healthResponse = await helpers.apiRequest('GET', `/integrations/monitoring/${integrationId}/health`);
    CustomAssertions.expectApiResponse(healthResponse, 200);

    expect(healthResponse.data.status).toBe('healthy');
    expect(healthResponse.data.last_successful_export).toBeDefined();

    console.log(`External Monitoring Integration Results:
      Metrics exported: ${exportMetricsResponse.data.metrics_exported}
      Alert rules synchronized: ${syncAlertsResponse.data.rules_synchronized}
      Query results count: ${queryResults.length}
      Alert forwarded: ${forwardAlertResponse.data.incident_id}
      Integration health: ${healthResponse.data.status}`);
  });
});