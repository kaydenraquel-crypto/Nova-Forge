import { test, expect } from '@playwright/test';
import { TestHelpers, CustomAssertions, TEST_CONSTANTS } from '../../utils/test-helpers';

test.describe('Database Performance and Load Testing', () => {
  let helpers: TestHelpers;

  test.beforeEach(async ({ page, baseURL }) => {
    helpers = new TestHelpers(page, baseURL, process.env.API_URL || 'http://localhost:8000');
  });

  test.afterEach(async () => {
    await helpers.cleanupTestData();
  });

  test('Database write performance under load', async () => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests database write performance under various load conditions'
    });

    // Baseline single insert performance
    const singleInsertStartTime = Date.now();
    const baselineAgent = await helpers.createTestAgent({
      name: 'Baseline Performance Agent',
      type: 'execution',
      capabilities: ['execution']
    });
    const singleInsertTime = Date.now() - singleInsertStartTime;

    CustomAssertions.expectPerformance(singleInsertTime, 1000); // 1 second max for single insert

    // Batch insert performance test
    const batchSizes = [10, 50, 100, 250];
    const batchResults = [];

    for (const batchSize of batchSizes) {
      const batchData = [];
      for (let i = 0; i < batchSize; i++) {
        batchData.push({
          name: `Batch Agent ${batchSize}-${i}`,
          type: 'execution',
          capabilities: ['execution'],
          configuration: {
            maxConcurrentTasks: 5,
            timeout: 300
          }
        });
      }

      const batchStartTime = Date.now();
      const batchResponse = await helpers.apiRequest('POST', '/agents/batch', {
        agents: batchData
      });
      const batchTime = Date.now() - batchStartTime;

      CustomAssertions.expectApiResponse(batchResponse, 201);
      expect(batchResponse.data.created_count).toBe(batchSize);

      const throughput = (batchSize / batchTime) * 1000; // records per second
      batchResults.push({
        batchSize,
        time: batchTime,
        throughput: throughput.toFixed(2)
      });

      // Performance expectations based on batch size
      const maxTime = batchSize < 50 ? 2000 : batchSize < 100 ? 5000 : 10000;
      CustomAssertions.expectPerformance(batchTime, maxTime);
    }

    // Concurrent write performance test
    const concurrentWrites = 20;
    const concurrentStartTime = Date.now();
    const concurrentPromises = [];

    for (let i = 0; i < concurrentWrites; i++) {
      const agentData = {
        name: `Concurrent Agent ${i}`,
        type: 'execution',
        capabilities: ['execution'],
        priority: Math.floor(Math.random() * 3) + 1
      };

      concurrentPromises.push(helpers.createTestAgent(agentData));
    }

    const concurrentResults = await Promise.all(concurrentPromises);
    const concurrentTime = Date.now() - concurrentStartTime;

    expect(concurrentResults.length).toBe(concurrentWrites);
    CustomAssertions.expectPerformance(concurrentTime, 10000); // 10 seconds max for 20 concurrent writes

    // Mixed workload performance test (reads + writes)
    const mixedWorkloadStartTime = Date.now();
    const mixedPromises = [];

    // 50% reads, 50% writes
    for (let i = 0; i < 30; i++) {
      if (i % 2 === 0) {
        // Write operation
        mixedPromises.push(helpers.createTestTask({
          title: `Mixed Workload Task ${i}`,
          description: 'Task created during mixed workload test',
          priority: 'medium'
        }));
      } else {
        // Read operation
        mixedPromises.push(helpers.apiRequest('GET', '/agents?limit=5'));
      }
    }

    const mixedResults = await Promise.all(mixedPromises);
    const mixedWorkloadTime = Date.now() - mixedWorkloadStartTime;

    expect(mixedResults.length).toBe(30);
    CustomAssertions.expectPerformance(mixedWorkloadTime, 15000); // 15 seconds max

    console.log(`Database Write Performance Results:
      Single insert: ${singleInsertTime}ms
      Batch performance:
        ${batchResults.map(r => `${r.batchSize} records: ${r.time}ms (${r.throughput} rec/sec)`).join('\n        ')}
      Concurrent writes: ${concurrentTime}ms for ${concurrentWrites} operations
      Mixed workload: ${mixedWorkloadTime}ms for 30 operations`);
  });

  test('Database read performance and query optimization', async () => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests database read performance and query optimization'
    });

    // Create test dataset
    const datasetSize = 500;
    const testAgents = [];

    console.log(`Creating test dataset of ${datasetSize} agents...`);
    const datasetStartTime = Date.now();

    for (let i = 0; i < datasetSize; i += 50) {
      const batch = [];
      for (let j = 0; j < Math.min(50, datasetSize - i); j++) {
        batch.push({
          name: `Test Agent ${i + j + 1}`,
          type: ['execution', 'monitoring', 'security'][Math.floor(Math.random() * 3)],
          capabilities: ['execution', 'monitoring', 'security'].slice(0, Math.floor(Math.random() * 3) + 1),
          status: ['active', 'pending', 'inactive'][Math.floor(Math.random() * 3)],
          created_at: new Date(Date.now() - Math.random() * 30 * 24 * 60 * 60 * 1000).toISOString()
        });
      }

      const batchResponse = await helpers.apiRequest('POST', '/agents/batch', { agents: batch });
      testAgents.push(...batchResponse.data.agents);
    }

    const datasetCreationTime = Date.now() - datasetStartTime;
    console.log(`Dataset created in ${datasetCreationTime}ms`);

    // Simple SELECT performance tests
    const selectTests = [
      {
        name: 'Small limit query',
        query: '/agents?limit=10',
        maxTime: 100
      },
      {
        name: 'Medium limit query',
        query: '/agents?limit=50',
        maxTime: 200
      },
      {
        name: 'Large limit query',
        query: '/agents?limit=100',
        maxTime: 500
      },
      {
        name: 'Full table scan (no limit)',
        query: '/agents',
        maxTime: 2000
      }
    ];

    const selectResults = [];

    for (const test of selectTests) {
      const testStartTime = Date.now();
      const response = await helpers.apiRequest('GET', test.query);
      const queryTime = Date.now() - testStartTime;

      CustomAssertions.expectApiResponse(response, 200);
      CustomAssertions.expectPerformance(queryTime, test.maxTime);

      selectResults.push({
        name: test.name,
        time: queryTime,
        recordCount: response.data.length
      });
    }

    // Filtered query performance tests
    const filterTests = [
      {
        name: 'Filter by type',
        query: '/agents?type=execution',
        maxTime: 300
      },
      {
        name: 'Filter by status',
        query: '/agents?status=active',
        maxTime: 300
      },
      {
        name: 'Multiple filters',
        query: '/agents?type=execution&status=active',
        maxTime: 400
      },
      {
        name: 'Text search',
        query: '/agents?search=Test Agent 1',
        maxTime: 500
      },
      {
        name: 'Date range filter',
        query: `/agents?created_after=${new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString()}`,
        maxTime: 600
      }
    ];

    const filterResults = [];

    for (const test of filterTests) {
      const testStartTime = Date.now();
      const response = await helpers.apiRequest('GET', test.query);
      const queryTime = Date.now() - testStartTime;

      CustomAssertions.expectApiResponse(response, 200);
      CustomAssertions.expectPerformance(queryTime, test.maxTime);

      filterResults.push({
        name: test.name,
        time: queryTime,
        recordCount: response.data.length
      });
    }

    // Pagination performance tests
    const paginationTests = [];
    const pageSize = 20;
    const totalPages = 10;

    const paginationStartTime = Date.now();

    for (let page = 0; page < totalPages; page++) {
      const offset = page * pageSize;
      const testStartTime = Date.now();
      const response = await helpers.apiRequest('GET', `/agents?limit=${pageSize}&offset=${offset}`);
      const queryTime = Date.now() - testStartTime;

      CustomAssertions.expectApiResponse(response, 200);
      CustomAssertions.expectPerformance(queryTime, 300);

      paginationTests.push({
        page: page + 1,
        time: queryTime,
        recordCount: response.data.length
      });
    }

    const totalPaginationTime = Date.now() - paginationStartTime;

    // Sorting performance tests
    const sortTests = [
      {
        name: 'Sort by name (indexed)',
        query: '/agents?sort=name&limit=50',
        maxTime: 400
      },
      {
        name: 'Sort by created_at (indexed)',
        query: '/agents?sort=created_at&limit=50',
        maxTime: 400
      },
      {
        name: 'Sort by type + name',
        query: '/agents?sort=type,name&limit=50',
        maxTime: 600
      },
      {
        name: 'Reverse sort',
        query: '/agents?sort=-created_at&limit=50',
        maxTime: 400
      }
    ];

    const sortResults = [];

    for (const test of sortTests) {
      const testStartTime = Date.now();
      const response = await helpers.apiRequest('GET', test.query);
      const queryTime = Date.now() - testStartTime;

      CustomAssertions.expectApiResponse(response, 200);
      CustomAssertions.expectPerformance(queryTime, test.maxTime);

      sortResults.push({
        name: test.name,
        time: queryTime
      });
    }

    console.log(`Database Read Performance Results:
      SELECT queries:
        ${selectResults.map(r => `${r.name}: ${r.time}ms (${r.recordCount} records)`).join('\n        ')}

      Filtered queries:
        ${filterResults.map(r => `${r.name}: ${r.time}ms (${r.recordCount} records)`).join('\n        ')}

      Pagination: ${totalPaginationTime}ms for ${totalPages} pages (avg: ${(totalPaginationTime / totalPages).toFixed(2)}ms/page)

      Sorting queries:
        ${sortResults.map(r => `${r.name}: ${r.time}ms`).join('\n        ')}`);
  });

  test('Database connection pool stress testing', async () => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests database connection pool under extreme stress conditions'
    });

    // Get initial pool status
    const initialPoolStatus = await helpers.apiRequest('GET', '/admin/database/pool-status');
    const maxConnections = initialPoolStatus.data.pool_size;

    console.log(`Testing connection pool with max size: ${maxConnections}`);

    // Test connection exhaustion scenario
    const exhaustionTestPromises = [];
    const operationsCount = maxConnections + 10; // Exceed pool size

    const exhaustionStartTime = Date.now();

    for (let i = 0; i < operationsCount; i++) {
      // Use long-running queries to hold connections
      const promise = helpers.apiRequest('GET', `/agents?slow_query=true&duration=2000&id=${i}`);
      exhaustionTestPromises.push(promise);
    }

    const exhaustionResults = await Promise.allSettled(exhaustionTestPromises);
    const exhaustionTime = Date.now() - exhaustionStartTime;

    // Analyze results
    const successful = exhaustionResults.filter(r => r.status === 'fulfilled').length;
    const failed = exhaustionResults.filter(r => r.status === 'rejected').length;

    console.log(`Connection exhaustion test: ${successful} successful, ${failed} failed out of ${operationsCount}`);
    expect(successful).toBeGreaterThan(0); // Some should succeed
    CustomAssertions.expectPerformance(exhaustionTime, 30000); // 30 seconds max

    // Test connection recovery
    await new Promise(resolve => setTimeout(resolve, 3000)); // Wait for connections to be released

    const recoveryPoolStatus = await helpers.apiRequest('GET', '/admin/database/pool-status');
    expect(recoveryPoolStatus.data.active_connections).toBeLessThan(maxConnections);

    // Test rapid connection cycling
    const cyclingTestPromises = [];
    const cyclingStartTime = Date.now();

    for (let cycle = 0; cycle < 5; cycle++) {
      for (let i = 0; i < 20; i++) {
        cyclingTestPromises.push(
          helpers.apiRequest('GET', '/health')
        );
      }
      await Promise.all(cyclingTestPromises.splice(-20)); // Wait for batch to complete
    }

    const cyclingTime = Date.now() - cyclingStartTime;
    CustomAssertions.expectPerformance(cyclingTime, 10000); // 10 seconds max

    // Test connection leak detection
    const leakTestStartTime = Date.now();
    const leakTestPromises = [];

    for (let i = 0; i < 50; i++) {
      leakTestPromises.push(
        helpers.apiRequest('GET', '/agents?limit=1').catch(error => error)
      );
    }

    await Promise.all(leakTestPromises);
    const leakTestTime = Date.now() - leakTestStartTime;

    // Check for connection leaks
    await new Promise(resolve => setTimeout(resolve, 2000));
    const finalPoolStatus = await helpers.apiRequest('GET', '/admin/database/pool-status');

    expect(finalPoolStatus.data.active_connections).toBeLessThanOrEqual(maxConnections);
    CustomAssertions.expectPerformance(leakTestTime, 15000); // 15 seconds max

    console.log(`Connection Pool Stress Test Results:
      Initial pool size: ${maxConnections}
      Exhaustion test: ${exhaustionTime}ms (${successful}/${operationsCount} successful)
      Cycling test: ${cyclingTime}ms
      Leak test: ${leakTestTime}ms
      Final active connections: ${finalPoolStatus.data.active_connections}/${maxConnections}`);
  });

  test('Database deadlock and concurrency testing', async () => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests database deadlock prevention and concurrency handling'
    });

    // Create test data for concurrency testing
    const concurrencyTestAgents = [];
    for (let i = 0; i < 10; i++) {
      const agent = await helpers.createTestAgent({
        name: `Concurrency Test Agent ${i}`,
        type: 'execution',
        capabilities: ['execution']
      });
      concurrencyTestAgents.push(agent.data);
    }

    // Test concurrent updates to same records
    const concurrentUpdatePromises = [];
    const updateStartTime = Date.now();

    for (let i = 0; i < 20; i++) {
      const agentToUpdate = concurrencyTestAgents[i % 10];
      const updatePromise = helpers.apiRequest('PUT', `/agents/${agentToUpdate.id}`, {
        name: `Updated Agent ${agentToUpdate.id} - ${i}`,
        description: `Updated by concurrent test ${i}`
      }).catch(error => ({ error: true, status: error.response?.status }));

      concurrentUpdatePromises.push(updatePromise);
    }

    const updateResults = await Promise.all(concurrentUpdatePromises);
    const updateTime = Date.now() - updateStartTime;

    // Analyze concurrent update results
    const successfulUpdates = updateResults.filter(r => !r.error).length;
    const conflictErrors = updateResults.filter(r => r.error && r.status === 409).length;

    expect(successfulUpdates).toBeGreaterThan(0);
    console.log(`Concurrent updates: ${successfulUpdates} successful, ${conflictErrors} conflicts`);

    // Test transaction isolation levels
    const isolationTestResponse = await helpers.apiRequest('POST', '/admin/database/test-isolation-levels', {
      test_scenarios: [
        'read_committed',
        'repeatable_read',
        'phantom_reads',
        'dirty_reads'
      ]
    });

    CustomAssertions.expectApiResponse(isolationTestResponse, 200);
    expect(isolationTestResponse.data.all_tests_passed).toBe(true);

    // Test deadlock detection and resolution
    const deadlockTestResponse = await helpers.apiRequest('POST', '/admin/database/test-deadlocks', {
      concurrent_transactions: 10,
      operations_per_transaction: 5,
      create_deadlock_scenario: true
    });

    CustomAssertions.expectApiResponse(deadlockTestResponse, 200);

    const deadlockResults = deadlockTestResponse.data;
    expect(deadlockResults.deadlocks_detected).toBeGreaterThanOrEqual(0);
    expect(deadlockResults.deadlocks_resolved).toBe(deadlockResults.deadlocks_detected);
    expect(deadlockResults.transactions_completed).toBeGreaterThan(0);

    // Test optimistic vs pessimistic locking
    const lockingTestResponse = await helpers.apiRequest('POST', '/admin/database/test-locking-strategies', {
      optimistic_locking_tests: 10,
      pessimistic_locking_tests: 10,
      concurrent_access_level: 'high'
    });

    CustomAssertions.expectApiResponse(lockingTestResponse, 200);

    const lockingResults = lockingTestResponse.data;
    expect(lockingResults.optimistic_locking.success_rate).toBeGreaterThan(0.7); // 70% success rate
    expect(lockingResults.pessimistic_locking.success_rate).toBeGreaterThan(0.9); // 90% success rate

    CustomAssertions.expectPerformance(updateTime, 10000); // 10 seconds max

    console.log(`Database Concurrency Test Results:
      Update time: ${updateTime}ms
      Successful updates: ${successfulUpdates}/20
      Conflict errors: ${conflictErrors}
      Deadlocks detected/resolved: ${deadlockResults.deadlocks_detected}/${deadlockResults.deadlocks_resolved}
      Optimistic locking success rate: ${(lockingResults.optimistic_locking.success_rate * 100).toFixed(1)}%
      Pessimistic locking success rate: ${(lockingResults.pessimistic_locking.success_rate * 100).toFixed(1)}%`);
  });

  test('Database memory and resource usage optimization', async () => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests database memory usage and resource optimization'
    });

    // Get baseline resource usage
    const baselineResourcesResponse = await helpers.apiRequest('GET', '/admin/database/resource-usage');
    CustomAssertions.expectApiResponse(baselineResourcesResponse, 200);

    const baselineResources = baselineResourcesResponse.data;
    const baselineMemory = baselineResources.memory_usage_bytes;
    const baselineCpu = baselineResources.cpu_usage_percent;

    console.log(`Baseline resources - Memory: ${(baselineMemory / 1024 / 1024).toFixed(2)}MB, CPU: ${baselineCpu}%`);

    // Test memory usage under heavy SELECT load
    const heavySelectPromises = [];
    const selectStartTime = Date.now();

    for (let i = 0; i < 50; i++) {
      heavySelectPromises.push(
        helpers.apiRequest('GET', '/agents?include_metadata=true&limit=100')
      );
    }

    await Promise.all(heavySelectPromises);
    const selectTime = Date.now() - selectStartTime;

    // Check resource usage after heavy SELECT operations
    const postSelectResourcesResponse = await helpers.apiRequest('GET', '/admin/database/resource-usage');
    const postSelectResources = postSelectResourcesResponse.data;
    const selectMemoryIncrease = postSelectResources.memory_usage_bytes - baselineMemory;

    console.log(`After heavy SELECT - Memory increase: ${(selectMemoryIncrease / 1024 / 1024).toFixed(2)}MB`);

    // Test memory usage under heavy INSERT load
    const heavyInsertData = [];
    for (let i = 0; i < 200; i++) {
      heavyInsertData.push({
        name: `Memory Test Agent ${i}`,
        type: 'execution',
        capabilities: ['execution'],
        configuration: {
          maxConcurrentTasks: 5,
          timeout: 300,
          metadata: {
            description: 'Agent created for memory testing with additional metadata',
            tags: ['memory-test', 'performance', 'load-testing'],
            properties: {
              property1: 'value1',
              property2: 'value2',
              property3: 'value3'
            }
          }
        }
      });
    }

    const insertStartTime = Date.now();
    const insertResponse = await helpers.apiRequest('POST', '/agents/batch', {
      agents: heavyInsertData
    });
    const insertTime = Date.now() - insertStartTime;

    CustomAssertions.expectApiResponse(insertResponse, 201);

    // Check resource usage after heavy INSERT operations
    const postInsertResourcesResponse = await helpers.apiRequest('GET', '/admin/database/resource-usage');
    const postInsertResources = postInsertResourcesResponse.data;
    const insertMemoryIncrease = postInsertResources.memory_usage_bytes - baselineMemory;

    console.log(`After heavy INSERT - Memory increase: ${(insertMemoryIncrease / 1024 / 1024).toFixed(2)}MB`);

    // Test query plan optimization
    const queryPlanResponse = await helpers.apiRequest('POST', '/admin/database/analyze-query-plans', {
      queries: [
        'SELECT * FROM agents WHERE type = $1',
        'SELECT a.*, t.title FROM agents a JOIN tasks t ON a.id = t.assigned_agent_id',
        'SELECT type, COUNT(*) FROM agents GROUP BY type',
        'SELECT * FROM agents WHERE created_at > $1 ORDER BY created_at DESC'
      ]
    });

    CustomAssertions.expectApiResponse(queryPlanResponse, 200);

    const queryPlans = queryPlanResponse.data;
    expect(queryPlans.optimized_plans).toBeGreaterThan(0);
    expect(queryPlans.index_usage_rate).toBeGreaterThan(0.8); // 80% index usage

    // Test buffer cache efficiency
    const cacheEfficiencyResponse = await helpers.apiRequest('GET', '/admin/database/cache-efficiency');
    CustomAssertions.expectApiResponse(cacheEfficiencyResponse, 200);

    const cacheEfficiency = cacheEfficiencyResponse.data;
    expect(cacheEfficiency.hit_ratio).toBeGreaterThan(0.9); // 90% cache hit ratio
    expect(cacheEfficiency.buffer_usage_percent).toBeLessThan(90); // Less than 90% buffer usage

    // Test connection pool efficiency
    const poolEfficiencyResponse = await helpers.apiRequest('GET', '/admin/database/pool-efficiency');
    CustomAssertions.expectApiResponse(poolEfficiencyResponse, 200);

    const poolEfficiency = poolEfficiencyResponse.data;
    expect(poolEfficiency.utilization_rate).toBeLessThan(0.8); // Less than 80% utilization
    expect(poolEfficiency.wait_time_avg_ms).toBeLessThan(100); // Less than 100ms average wait

    // Test vacuum and maintenance operations
    const maintenanceResponse = await helpers.apiRequest('POST', '/admin/database/maintenance', {
      operations: ['analyze', 'vacuum', 'reindex'],
      table_filter: ['agents', 'tasks']
    });

    CustomAssertions.expectApiResponse(maintenanceResponse, 200);

    // Check resource usage after maintenance
    await new Promise(resolve => setTimeout(resolve, 5000)); // Wait for maintenance to complete

    const postMaintenanceResourcesResponse = await helpers.apiRequest('GET', '/admin/database/resource-usage');
    const postMaintenanceResources = postMaintenanceResourcesResponse.data;

    CustomAssertions.expectPerformance(selectTime, 15000); // 15 seconds max for heavy SELECT
    CustomAssertions.expectPerformance(insertTime, 10000); // 10 seconds max for heavy INSERT

    console.log(`Database Resource Optimization Results:
      Heavy SELECT time: ${selectTime}ms
      Heavy INSERT time: ${insertTime}ms
      Memory increases - SELECT: ${(selectMemoryIncrease / 1024 / 1024).toFixed(2)}MB, INSERT: ${(insertMemoryIncrease / 1024 / 1024).toFixed(2)}MB
      Query plan optimization: ${queryPlans.optimized_plans} plans optimized
      Index usage rate: ${(queryPlans.index_usage_rate * 100).toFixed(1)}%
      Cache hit ratio: ${(cacheEfficiency.hit_ratio * 100).toFixed(1)}%
      Pool utilization: ${(poolEfficiency.utilization_rate * 100).toFixed(1)}%
      Average wait time: ${poolEfficiency.wait_time_avg_ms.toFixed(2)}ms`);
  });
});