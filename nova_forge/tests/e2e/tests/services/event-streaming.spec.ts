import { test, expect } from '@playwright/test';
import { TestHelpers, CustomAssertions, TEST_CONSTANTS } from '../../utils/test-helpers';

test.describe('Event Streaming and Processing Testing', () => {
  let helpers: TestHelpers;

  test.beforeEach(async ({ page, baseURL }) => {
    helpers = new TestHelpers(page, baseURL, process.env.API_URL || 'http://localhost:8000');
  });

  test.afterEach(async () => {
    await helpers.cleanupTestData();
  });

  test('Event stream creation and management', async () => {
    test.info().annotations.push({
      type: 'event-streaming-test',
      description: 'Tests event stream creation, configuration, and management'
    });

    // Create event stream
    const streamConfig = {
      name: 'test-agent-events',
      description: 'Event stream for agent lifecycle events',
      event_types: ['agent_created', 'agent_updated', 'agent_deleted', 'agent_status_changed'],
      partition_count: 3,
      retention_hours: 24,
      compression: 'gzip',
      schema: {
        type: 'object',
        properties: {
          event_type: { type: 'string' },
          agent_id: { type: 'string' },
          timestamp: { type: 'string', format: 'date-time' },
          data: { type: 'object' }
        },
        required: ['event_type', 'agent_id', 'timestamp']
      }
    };

    const createStreamResponse = await helpers.apiRequest('POST', '/events/streams', streamConfig);
    CustomAssertions.expectApiResponse(createStreamResponse, 201);

    const streamId = createStreamResponse.data.stream_id;
    expect(streamId).toBeDefined();
    expect(createStreamResponse.data.name).toBe('test-agent-events');
    expect(createStreamResponse.data.status).toBe('active');

    // Get stream information
    const getStreamResponse = await helpers.apiRequest('GET', `/events/streams/${streamId}`);
    CustomAssertions.expectApiResponse(getStreamResponse, 200);

    const streamInfo = getStreamResponse.data;
    expect(streamInfo.name).toBe('test-agent-events');
    expect(streamInfo.partition_count).toBe(3);
    expect(streamInfo.event_count).toBe(0);

    // List all streams
    const listStreamsResponse = await helpers.apiRequest('GET', '/events/streams');
    CustomAssertions.expectApiResponse(listStreamsResponse, 200);

    const streams = listStreamsResponse.data;
    expect(Array.isArray(streams)).toBe(true);
    expect(streams.some(stream => stream.stream_id === streamId)).toBe(true);

    // Update stream configuration
    const updateStreamResponse = await helpers.apiRequest('PUT', `/events/streams/${streamId}`, {
      description: 'Updated event stream for agent lifecycle events',
      retention_hours: 48
    });
    CustomAssertions.expectApiResponse(updateStreamResponse, 200);

    expect(updateStreamResponse.data.description).toBe('Updated event stream for agent lifecycle events');
    expect(updateStreamResponse.data.retention_hours).toBe(48);

    // Test stream health check
    const healthResponse = await helpers.apiRequest('GET', `/events/streams/${streamId}/health`);
    CustomAssertions.expectApiResponse(healthResponse, 200);

    const health = healthResponse.data;
    expect(health.status).toBe('healthy');
    expect(health.partition_health.length).toBe(3);
    expect(health.partition_health.every(p => p.status === 'healthy')).toBe(true);
  });

  test('Event publishing and consumption', async () => {
    test.info().annotations.push({
      type: 'event-streaming-test',
      description: 'Tests event publishing, consumption, and ordering'
    });

    // Create test stream
    const streamResponse = await helpers.apiRequest('POST', '/events/streams', {
      name: 'test-task-events',
      description: 'Event stream for task events',
      event_types: ['task_created', 'task_assigned', 'task_completed'],
      partition_count: 2
    });
    const streamId = streamResponse.data.stream_id;

    // Create consumer group
    const consumerGroupResponse = await helpers.apiRequest('POST', `/events/streams/${streamId}/consumer-groups`, {
      group_id: 'test-processors',
      auto_offset_reset: 'earliest',
      enable_auto_commit: false
    });
    CustomAssertions.expectApiResponse(consumerGroupResponse, 201);

    // Start consumer
    const consumerResponse = await helpers.apiRequest('POST', `/events/streams/${streamId}/consumers`, {
      consumer_id: 'test-consumer-1',
      group_id: 'test-processors',
      auto_commit: false
    });
    CustomAssertions.expectApiResponse(consumerResponse, 201);

    const consumerId = consumerResponse.data.consumer_id;

    // Publish test events
    const testEvents = [
      {
        event_type: 'task_created',
        task_id: 'task-001',
        timestamp: new Date().toISOString(),
        data: {
          title: 'Test Task 1',
          priority: 'high',
          created_by: 'user-123'
        }
      },
      {
        event_type: 'task_assigned',
        task_id: 'task-001',
        timestamp: new Date().toISOString(),
        data: {
          assigned_to: 'agent-456',
          assigned_by: 'user-123'
        }
      },
      {
        event_type: 'task_completed',
        task_id: 'task-001',
        timestamp: new Date().toISOString(),
        data: {
          result: 'success',
          duration_ms: 5000,
          completed_by: 'agent-456'
        }
      }
    ];

    const publishPromises = testEvents.map(event =>
      helpers.apiRequest('POST', `/events/streams/${streamId}/publish`, {
        events: [event],
        partition_key: event.task_id
      })
    );

    const publishResults = await Promise.all(publishPromises);
    publishResults.forEach(result => {
      CustomAssertions.expectApiResponse(result, 200);
      expect(result.data.events_published).toBe(1);
    });

    // Wait for events to be available
    await new Promise(resolve => setTimeout(resolve, 1000));

    // Consume events
    const consumeResponse = await helpers.apiRequest('POST', `/events/streams/${streamId}/consume`, {
      consumer_id: consumerId,
      max_events: 10,
      timeout_ms: 5000
    });
    CustomAssertions.expectApiResponse(consumeResponse, 200);

    const consumedEvents = consumeResponse.data.events;
    expect(consumedEvents.length).toBe(3);

    // Verify event ordering (events with same partition key should be ordered)
    const taskEvents = consumedEvents.filter(e => e.partition_key === 'task-001');
    expect(taskEvents[0].event_type).toBe('task_created');
    expect(taskEvents[1].event_type).toBe('task_assigned');
    expect(taskEvents[2].event_type).toBe('task_completed');

    // Commit offsets
    const offsetCommitResponse = await helpers.apiRequest('POST', `/events/streams/${streamId}/commit-offsets`, {
      consumer_id: consumerId,
      offsets: consumedEvents.map(event => ({
        partition: event.partition,
        offset: event.offset
      }))
    });
    CustomAssertions.expectApiResponse(offsetCommitResponse, 200);

    // Verify no more events available
    const noMoreEventsResponse = await helpers.apiRequest('POST', `/events/streams/${streamId}/consume`, {
      consumer_id: consumerId,
      max_events: 10,
      timeout_ms: 1000
    });
    CustomAssertions.expectApiResponse(noMoreEventsResponse, 200);
    expect(noMoreEventsResponse.data.events.length).toBe(0);
  });

  test('Event streaming with error handling and retries', async () => {
    test.info().annotations.push({
      type: 'event-streaming-test',
      description: 'Tests event streaming error handling, retries, and dead letter queues'
    });

    // Create stream with dead letter queue
    const streamResponse = await helpers.apiRequest('POST', '/events/streams', {
      name: 'test-error-handling',
      description: 'Stream for testing error handling',
      event_types: ['test_event'],
      partition_count: 1,
      dead_letter_queue: {
        enabled: true,
        max_retries: 3,
        retry_delay_ms: 1000
      }
    });
    const streamId = streamResponse.data.stream_id;

    // Create consumer with error simulation
    const consumerResponse = await helpers.apiRequest('POST', `/events/streams/${streamId}/consumers`, {
      consumer_id: 'error-test-consumer',
      group_id: 'error-processors',
      error_simulation: {
        error_rate: 0.5, // 50% of events will simulate errors
        error_types: ['processing_error', 'timeout', 'validation_error']
      }
    });
    const consumerId = consumerResponse.data.consumer_id;

    // Publish events that will trigger errors
    const errorTestEvents = Array.from({ length: 10 }, (_, i) => ({
      event_type: 'test_event',
      event_id: `error-test-${i}`,
      timestamp: new Date().toISOString(),
      data: {
        test_data: `Data for event ${i}`,
        should_fail: i % 2 === 0 // Even numbered events should fail
      }
    }));

    const publishResponse = await helpers.apiRequest('POST', `/events/streams/${streamId}/publish`, {
      events: errorTestEvents
    });
    CustomAssertions.expectApiResponse(publishResponse, 200);

    // Process events with error handling
    const processStartTime = Date.now();
    let totalProcessed = 0;
    let totalErrors = 0;

    while (totalProcessed < 10 && (Date.now() - processStartTime) < 30000) {
      const consumeResponse = await helpers.apiRequest('POST', `/events/streams/${streamId}/consume`, {
        consumer_id: consumerId,
        max_events: 5,
        timeout_ms: 2000
      });

      if (consumeResponse.data.events.length > 0) {
        const events = consumeResponse.data.events;
        totalProcessed += events.length;

        // Simulate processing and errors
        for (const event of events) {
          try {
            const processResponse = await helpers.apiRequest('POST', `/events/process`, {
              event: event,
              simulate_error: event.data.should_fail
            });

            if (processResponse.status === 200) {
              // Successfully processed - commit offset
              await helpers.apiRequest('POST', `/events/streams/${streamId}/commit-offsets`, {
                consumer_id: consumerId,
                offsets: [{ partition: event.partition, offset: event.offset }]
              });
            }
          } catch (error) {
            totalErrors++;

            // Report processing error
            await helpers.apiRequest('POST', `/events/streams/${streamId}/processing-error`, {
              consumer_id: consumerId,
              event_id: event.event_id,
              error_type: 'processing_error',
              error_message: 'Simulated processing error',
              retry_count: event.retry_count || 0
            });
          }
        }
      }

      await new Promise(resolve => setTimeout(resolve, 500));
    }

    // Check dead letter queue
    const dlqResponse = await helpers.apiRequest('GET', `/events/streams/${streamId}/dead-letter-queue`);
    CustomAssertions.expectApiResponse(dlqResponse, 200);

    const dlqEvents = dlqResponse.data.events;
    expect(dlqEvents.length).toBeGreaterThan(0);

    // Verify retry attempts
    dlqEvents.forEach(event => {
      expect(event.retry_count).toBe(3); // Should have been retried 3 times
      expect(event.error_history.length).toBeGreaterThan(0);
    });

    // Test manual retry from DLQ
    const retryResponse = await helpers.apiRequest('POST', `/events/streams/${streamId}/retry-from-dlq`, {
      event_ids: [dlqEvents[0].event_id],
      reset_retry_count: true
    });
    CustomAssertions.expectApiResponse(retryResponse, 200);

    console.log(`Error Handling Results:
      Total events processed: ${totalProcessed}
      Total errors encountered: ${totalErrors}
      Events in DLQ: ${dlqEvents.length}
      Retry success: ${retryResponse.data.events_retried} events`);
  });

  test('Event streaming performance and throughput', async () => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests event streaming performance under high throughput conditions'
    });

    // Create high-performance stream
    const streamResponse = await helpers.apiRequest('POST', '/events/streams', {
      name: 'performance-test-stream',
      description: 'High-performance event stream for testing',
      event_types: ['performance_event'],
      partition_count: 8,
      batch_size: 100,
      compression: 'lz4',
      buffer_size_kb: 1024
    });
    const streamId = streamResponse.data.stream_id;

    // Test high-volume publishing
    const publishStartTime = Date.now();
    const batchSize = 100;
    const batchCount = 10;
    const totalEvents = batchSize * batchCount;

    const publishPromises = [];

    for (let batch = 0; batch < batchCount; batch++) {
      const events = Array.from({ length: batchSize }, (_, i) => ({
        event_type: 'performance_event',
        event_id: `perf-${batch}-${i}`,
        timestamp: new Date().toISOString(),
        data: {
          batch_id: batch,
          event_index: i,
          payload: `Performance test payload ${batch}-${i}`,
          metadata: {
            source: 'performance-test',
            test_run: 'e2e-streaming'
          }
        }
      }));

      publishPromises.push(
        helpers.apiRequest('POST', `/events/streams/${streamId}/publish`, {
          events: events,
          async: true // Use async publishing for better performance
        })
      );
    }

    const publishResults = await Promise.all(publishPromises);
    const publishTime = Date.now() - publishStartTime;

    // Verify all events were published
    const totalPublished = publishResults.reduce((sum, result) =>
      sum + result.data.events_published, 0
    );
    expect(totalPublished).toBe(totalEvents);

    // Test concurrent consumers
    const consumerCount = 4;
    const consumerPromises = [];

    for (let i = 0; i < consumerCount; i++) {
      const consumerResponse = await helpers.apiRequest('POST', `/events/streams/${streamId}/consumers`, {
        consumer_id: `perf-consumer-${i}`,
        group_id: 'performance-processors',
        auto_commit: true
      });

      consumerPromises.push(
        helpers.apiRequest('POST', `/events/streams/${streamId}/consume-batch`, {
          consumer_id: `perf-consumer-${i}`,
          max_events: 250, // Each consumer should get ~250 events
          timeout_ms: 15000,
          parallel_processing: true
        })
      );
    }

    const consumeStartTime = Date.now();
    const consumerResults = await Promise.all(consumerPromises);
    const consumeTime = Date.now() - consumeStartTime;

    // Verify all events were consumed
    const totalConsumed = consumerResults.reduce((sum, result) =>
      sum + result.data.events_processed, 0
    );
    expect(totalConsumed).toBe(totalEvents);

    // Test stream statistics
    const statsResponse = await helpers.apiRequest('GET', `/events/streams/${streamId}/statistics`);
    CustomAssertions.expectApiResponse(statsResponse, 200);

    const stats = statsResponse.data;
    expect(stats.total_events).toBe(totalEvents);
    expect(stats.bytes_stored).toBeGreaterThan(0);
    expect(stats.average_event_size_bytes).toBeGreaterThan(0);

    // Calculate performance metrics
    const publishThroughput = (totalEvents / publishTime) * 1000; // events per second
    const consumeThroughput = (totalEvents / consumeTime) * 1000; // events per second

    // Performance expectations
    expect(publishThroughput).toBeGreaterThan(100); // At least 100 events/sec publishing
    expect(consumeThroughput).toBeGreaterThan(200); // At least 200 events/sec consuming

    // Test partition balance
    const partitionStatsResponse = await helpers.apiRequest('GET', `/events/streams/${streamId}/partition-stats`);
    const partitionStats = partitionStatsResponse.data.partitions;

    const eventCounts = partitionStats.map(p => p.event_count);
    const maxEvents = Math.max(...eventCounts);
    const minEvents = Math.min(...eventCounts);
    const balanceRatio = minEvents / maxEvents;

    expect(balanceRatio).toBeGreaterThan(0.7); // Partitions should be reasonably balanced

    console.log(`Event Streaming Performance Results:
      Publishing: ${publishTime}ms for ${totalEvents} events (${publishThroughput.toFixed(2)} events/sec)
      Consuming: ${consumeTime}ms for ${totalEvents} events (${consumeThroughput.toFixed(2)} events/sec)
      Average event size: ${stats.average_event_size_bytes} bytes
      Partition balance ratio: ${balanceRatio.toFixed(3)}
      Total storage: ${(stats.bytes_stored / 1024).toFixed(2)} KB`);
  });

  test('Event streaming with complex event processing', async () => {
    test.info().annotations.push({
      type: 'event-streaming-test',
      description: 'Tests complex event processing patterns and transformations'
    });

    // Create multiple related streams
    const streams = await Promise.all([
      helpers.apiRequest('POST', '/events/streams', {
        name: 'raw-events',
        description: 'Raw input events',
        event_types: ['user_action', 'system_event'],
        partition_count: 2
      }),
      helpers.apiRequest('POST', '/events/streams', {
        name: 'processed-events',
        description: 'Processed and enriched events',
        event_types: ['enriched_user_action', 'aggregated_metrics'],
        partition_count: 2
      }),
      helpers.apiRequest('POST', '/events/streams', {
        name: 'alert-events',
        description: 'Generated alerts and notifications',
        event_types: ['threshold_alert', 'anomaly_detected'],
        partition_count: 1
      })
    ]);

    const [rawStreamId, processedStreamId, alertStreamId] = streams.map(s => s.data.stream_id);

    // Create event processor pipeline
    const processorResponse = await helpers.apiRequest('POST', '/events/processors', {
      name: 'complex-event-processor',
      description: 'Complex event processing pipeline',
      source_streams: [rawStreamId],
      target_streams: [processedStreamId, alertStreamId],
      processing_rules: [
        {
          name: 'enrich_user_actions',
          condition: 'event_type == "user_action"',
          transformations: [
            'lookup_user_profile',
            'add_geolocation',
            'calculate_session_metrics'
          ],
          output_stream: processedStreamId,
          output_event_type: 'enriched_user_action'
        },
        {
          name: 'detect_anomalies',
          condition: 'event_type == "system_event" && value > threshold',
          transformations: [
            'calculate_moving_average',
            'detect_statistical_anomaly'
          ],
          output_stream: alertStreamId,
          output_event_type: 'anomaly_detected'
        },
        {
          name: 'aggregate_metrics',
          condition: 'true',
          window: {
            type: 'tumbling',
            duration_seconds: 60
          },
          aggregations: [
            'count_by_event_type',
            'calculate_throughput',
            'measure_latency_percentiles'
          ],
          output_stream: processedStreamId,
          output_event_type: 'aggregated_metrics'
        }
      ]
    });
    CustomAssertions.expectApiResponse(processorResponse, 201);

    const processorId = processorResponse.data.processor_id;

    // Start the processor
    const startProcessorResponse = await helpers.apiRequest('POST', `/events/processors/${processorId}/start`);
    CustomAssertions.expectApiResponse(startProcessorResponse, 200);

    // Generate test events
    const testEvents = [
      // User action events
      ...Array.from({ length: 20 }, (_, i) => ({
        event_type: 'user_action',
        user_id: `user-${i % 5}`,
        timestamp: new Date(Date.now() - (19 - i) * 1000).toISOString(),
        data: {
          action: ['login', 'view_page', 'click_button', 'logout'][i % 4],
          page: `/page-${i % 3}`,
          session_id: `session-${Math.floor(i / 5)}`
        }
      })),
      // System events with some anomalies
      ...Array.from({ length: 30 }, (_, i) => ({
        event_type: 'system_event',
        metric: 'cpu_usage',
        timestamp: new Date(Date.now() - (29 - i) * 1000).toISOString(),
        data: {
          value: i === 15 || i === 25 ? 95 : 45 + Math.random() * 10, // Inject anomalies
          host: `server-${i % 3}`,
          threshold: 80
        }
      }))
    ];

    // Publish events to raw stream
    const publishResponse = await helpers.apiRequest('POST', `/events/streams/${rawStreamId}/publish`, {
      events: testEvents
    });
    CustomAssertions.expectApiResponse(publishResponse, 200);

    // Wait for processing to complete
    await new Promise(resolve => setTimeout(resolve, 5000));

    // Verify processed events
    const processedConsumerResponse = await helpers.apiRequest('POST', `/events/streams/${processedStreamId}/consumers`, {
      consumer_id: 'processed-events-consumer',
      group_id: 'verification-group'
    });

    const processedEventsResponse = await helpers.apiRequest('POST', `/events/streams/${processedStreamId}/consume`, {
      consumer_id: 'processed-events-consumer',
      max_events: 100,
      timeout_ms: 5000
    });

    const processedEvents = processedEventsResponse.data.events;
    expect(processedEvents.length).toBeGreaterThan(0);

    // Verify enriched user actions
    const enrichedUserActions = processedEvents.filter(e => e.event_type === 'enriched_user_action');
    expect(enrichedUserActions.length).toBeGreaterThan(0);

    enrichedUserActions.forEach(event => {
      expect(event.data.user_profile).toBeDefined();
      expect(event.data.geolocation).toBeDefined();
      expect(event.data.session_metrics).toBeDefined();
    });

    // Verify aggregated metrics
    const aggregatedMetrics = processedEvents.filter(e => e.event_type === 'aggregated_metrics');
    expect(aggregatedMetrics.length).toBeGreaterThan(0);

    const latestMetrics = aggregatedMetrics[aggregatedMetrics.length - 1];
    expect(latestMetrics.data.event_counts).toBeDefined();
    expect(latestMetrics.data.throughput).toBeDefined();
    expect(latestMetrics.data.latency_percentiles).toBeDefined();

    // Verify alert events
    const alertConsumerResponse = await helpers.apiRequest('POST', `/events/streams/${alertStreamId}/consumers`, {
      consumer_id: 'alert-events-consumer',
      group_id: 'verification-group'
    });

    const alertEventsResponse = await helpers.apiRequest('POST', `/events/streams/${alertStreamId}/consume`, {
      consumer_id: 'alert-events-consumer',
      max_events: 50,
      timeout_ms: 3000
    });

    const alertEvents = alertEventsResponse.data.events;
    expect(alertEvents.length).toBeGreaterThanOrEqual(2); // Should detect 2 anomalies

    alertEvents.forEach(event => {
      expect(event.event_type).toBe('anomaly_detected');
      expect(event.data.anomaly_score).toBeGreaterThan(0.8);
      expect(event.data.threshold_exceeded).toBe(true);
    });

    // Check processor statistics
    const processorStatsResponse = await helpers.apiRequest('GET', `/events/processors/${processorId}/statistics`);
    CustomAssertions.expectApiResponse(processorStatsResponse, 200);

    const processorStats = processorStatsResponse.data;
    expect(processorStats.events_processed).toBe(50);
    expect(processorStats.events_output).toBeGreaterThan(20);
    expect(processorStats.processing_latency_avg_ms).toBeLessThan(1000);

    console.log(`Complex Event Processing Results:
      Input events: 50
      Processed events: ${processorStats.events_processed}
      Output events: ${processorStats.events_output}
      Enriched user actions: ${enrichedUserActions.length}
      Aggregated metrics: ${aggregatedMetrics.length}
      Anomaly alerts: ${alertEvents.length}
      Average processing latency: ${processorStats.processing_latency_avg_ms}ms`);
  });

  test('Event streaming monitoring and observability', async () => {
    test.info().annotations.push({
      type: 'event-streaming-test',
      description: 'Tests event streaming monitoring, metrics, and observability features'
    });

    // Create monitored stream
    const streamResponse = await helpers.apiRequest('POST', '/events/streams', {
      name: 'monitored-stream',
      description: 'Stream with comprehensive monitoring',
      event_types: ['monitored_event'],
      partition_count: 2,
      monitoring: {
        metrics_enabled: true,
        health_checks_enabled: true,
        alerting_enabled: true,
        retention_monitoring: true
      }
    });
    const streamId = streamResponse.data.stream_id;

    // Configure monitoring alerts
    const alertConfigResponse = await helpers.apiRequest('POST', `/events/streams/${streamId}/monitoring/alerts`, {
      alerts: [
        {
          name: 'high_error_rate',
          condition: 'error_rate > 0.1',
          window_minutes: 5,
          severity: 'warning'
        },
        {
          name: 'consumer_lag_high',
          condition: 'consumer_lag > 1000',
          window_minutes: 2,
          severity: 'critical'
        },
        {
          name: 'low_throughput',
          condition: 'throughput < 10',
          window_minutes: 10,
          severity: 'info'
        }
      ]
    });
    CustomAssertions.expectApiResponse(alertConfigResponse, 200);

    // Create consumers with different behaviors
    const normalConsumerResponse = await helpers.apiRequest('POST', `/events/streams/${streamId}/consumers`, {
      consumer_id: 'normal-consumer',
      group_id: 'monitoring-test-group',
      processing_delay_ms: 100
    });

    const slowConsumerResponse = await helpers.apiRequest('POST', `/events/streams/${streamId}/consumers`, {
      consumer_id: 'slow-consumer',
      group_id: 'monitoring-test-group',
      processing_delay_ms: 2000 // Slow processing to create lag
    });

    // Generate events to trigger monitoring
    const monitoringEvents = Array.from({ length: 100 }, (_, i) => ({
      event_type: 'monitored_event',
      event_id: `monitoring-${i}`,
      timestamp: new Date().toISOString(),
      data: {
        value: Math.random() * 100,
        category: ['A', 'B', 'C'][i % 3]
      }
    }));

    // Publish events in batches to simulate real-time flow
    for (let i = 0; i < 5; i++) {
      const batch = monitoringEvents.slice(i * 20, (i + 1) * 20);
      await helpers.apiRequest('POST', `/events/streams/${streamId}/publish`, {
        events: batch
      });
      await new Promise(resolve => setTimeout(resolve, 1000));
    }

    // Start consuming with different patterns
    const normalConsumption = helpers.apiRequest('POST', `/events/streams/${streamId}/consume-continuous`, {
      consumer_id: 'normal-consumer',
      duration_seconds: 15
    });

    const slowConsumption = helpers.apiRequest('POST', `/events/streams/${streamId}/consume-continuous`, {
      consumer_id: 'slow-consumer',
      duration_seconds: 15
    });

    await Promise.all([normalConsumption, slowConsumption]);

    // Check real-time metrics
    const metricsResponse = await helpers.apiRequest('GET', `/events/streams/${streamId}/metrics/realtime`);
    CustomAssertions.expectApiResponse(metricsResponse, 200);

    const metrics = metricsResponse.data;
    expect(metrics.throughput.events_per_second).toBeGreaterThan(0);
    expect(metrics.latency.avg_processing_time_ms).toBeDefined();
    expect(metrics.consumer_lag.total_lag).toBeGreaterThan(0);
    expect(metrics.partition_stats.length).toBe(2);

    // Check historical metrics
    const historicalResponse = await helpers.apiRequest('GET', `/events/streams/${streamId}/metrics/historical`, {
      start_time: new Date(Date.now() - 300000).toISOString(), // Last 5 minutes
      end_time: new Date().toISOString(),
      granularity: 'minute'
    });
    CustomAssertions.expectApiResponse(historicalResponse, 200);

    const historical = historicalResponse.data;
    expect(historical.data_points.length).toBeGreaterThan(0);
    expect(historical.metrics.includes('throughput')).toBe(true);
    expect(historical.metrics.includes('latency')).toBe(true);

    // Check consumer metrics
    const consumerMetricsResponse = await helpers.apiRequest('GET', `/events/streams/${streamId}/consumers/metrics`);
    CustomAssertions.expectApiResponse(consumerMetricsResponse, 200);

    const consumerMetrics = consumerMetricsResponse.data.consumers;
    expect(consumerMetrics.length).toBe(2);

    const normalConsumerMetrics = consumerMetrics.find(c => c.consumer_id === 'normal-consumer');
    const slowConsumerMetrics = consumerMetrics.find(c => c.consumer_id === 'slow-consumer');

    expect(normalConsumerMetrics.events_processed).toBeGreaterThan(0);
    expect(slowConsumerMetrics.lag).toBeGreaterThan(normalConsumerMetrics.lag);

    // Check generated alerts
    const alertsResponse = await helpers.apiRequest('GET', `/events/streams/${streamId}/monitoring/alerts/active`);
    CustomAssertions.expectApiResponse(alertsResponse, 200);

    const activeAlerts = alertsResponse.data.alerts;
    expect(activeAlerts.some(alert => alert.name === 'consumer_lag_high')).toBe(true);

    // Check health status
    const healthResponse = await helpers.apiRequest('GET', `/events/streams/${streamId}/health/detailed`);
    CustomAssertions.expectApiResponse(healthResponse, 200);

    const health = healthResponse.data;
    expect(health.overall_status).toBeOneOf(['healthy', 'degraded', 'unhealthy']);
    expect(health.partition_health.length).toBe(2);
    expect(health.consumer_health.length).toBe(2);

    // Generate monitoring dashboard data
    const dashboardResponse = await helpers.apiRequest('GET', `/events/streams/${streamId}/monitoring/dashboard`);
    CustomAssertions.expectApiResponse(dashboardResponse, 200);

    const dashboard = dashboardResponse.data;
    expect(dashboard.summary.total_events).toBe(100);
    expect(dashboard.summary.active_consumers).toBe(2);
    expect(dashboard.charts.throughput_chart).toBeDefined();
    expect(dashboard.charts.latency_chart).toBeDefined();
    expect(dashboard.charts.consumer_lag_chart).toBeDefined();

    console.log(`Event Streaming Monitoring Results:
      Total events: ${dashboard.summary.total_events}
      Average throughput: ${metrics.throughput.events_per_second.toFixed(2)} events/sec
      Average latency: ${metrics.latency.avg_processing_time_ms.toFixed(2)}ms
      Total consumer lag: ${metrics.consumer_lag.total_lag}
      Active alerts: ${activeAlerts.length}
      Overall health: ${health.overall_status}`);
  });
});