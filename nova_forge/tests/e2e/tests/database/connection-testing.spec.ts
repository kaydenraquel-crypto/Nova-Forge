import { test, expect } from '@playwright/test';
import { TestHelpers, CustomAssertions, TEST_CONSTANTS } from '../../utils/test-helpers';

test.describe('Database Connection and Transaction Testing', () => {
  let helpers: TestHelpers;

  test.beforeEach(async ({ page, baseURL }) => {
    helpers = new TestHelpers(page, baseURL, process.env.API_URL || 'http://localhost:8000');
  });

  test.afterEach(async () => {
    await helpers.cleanupTestData();
  });

  test('Database connection pool management', async () => {
    test.info().annotations.push({
      type: 'database-test',
      description: 'Tests database connection pool creation, management, and cleanup'
    });

    // Test connection pool status
    const poolStatusResponse = await helpers.apiRequest('GET', '/admin/database/pool-status');
    CustomAssertions.expectApiResponse(poolStatusResponse, 200);

    const poolStatus = poolStatusResponse.data;
    expect(poolStatus.total_connections).toBeGreaterThan(0);
    expect(poolStatus.active_connections).toBeGreaterThanOrEqual(0);
    expect(poolStatus.idle_connections).toBeGreaterThanOrEqual(0);
    expect(poolStatus.pool_size).toBeDefined();

    // Test connection acquisition under load
    const concurrentQueries = 20;
    const queryPromises = [];

    const startTime = Date.now();

    for (let i = 0; i < concurrentQueries; i++) {
      const queryPromise = helpers.apiRequest('GET', '/agents?limit=1');
      queryPromises.push(queryPromise);
    }

    const responses = await Promise.all(queryPromises);
    const queryTime = Date.now() - startTime;

    // Verify all queries succeeded
    responses.forEach(response => {
      CustomAssertions.expectApiResponse(response, 200);
    });

    // Verify performance
    CustomAssertions.expectPerformance(queryTime, 5000); // 5 seconds max for 20 concurrent queries

    // Check pool status after load test
    const postLoadPoolStatus = await helpers.apiRequest('GET', '/admin/database/pool-status');
    expect(postLoadPoolStatus.data.active_connections).toBeLessThanOrEqual(poolStatus.pool_size);

    console.log(`Connection pool performance:
      Concurrent queries: ${concurrentQueries}
      Total time: ${queryTime}ms
      Average per query: ${(queryTime / concurrentQueries).toFixed(2)}ms
      Pool utilization: ${postLoadPoolStatus.data.active_connections}/${poolStatus.pool_size}`);
  });

  test('ACID transaction compliance', async () => {
    test.info().annotations.push({
      type: 'database-test',
      description: 'Tests ACID (Atomicity, Consistency, Isolation, Durability) transaction properties'
    });

    // Test Atomicity - All operations in transaction succeed or all fail
    const atomicityTestResponse = await helpers.apiRequest('POST', '/admin/database/test-transaction', {
      operations: [
        {
          type: 'create_agent',
          data: {
            name: 'Atomicity Test Agent 1',
            type: 'execution',
            capabilities: ['execution']
          }
        },
        {
          type: 'create_agent',
          data: {
            name: 'Atomicity Test Agent 2',
            type: 'monitoring',
            capabilities: ['monitoring']
          }
        },
        {
          type: 'create_task',
          data: {
            title: 'Atomicity Test Task',
            description: 'Task for atomicity testing',
            priority: 'medium'
          }
        }
      ],
      should_fail: false
    });

    CustomAssertions.expectApiResponse(atomicityTestResponse, 200);
    expect(atomicityTestResponse.data.transaction_success).toBe(true);
    expect(atomicityTestResponse.data.operations_completed).toBe(3);

    // Test Atomicity with failure - All operations should be rolled back
    const atomicityFailureResponse = await helpers.apiRequest('POST', '/admin/database/test-transaction', {
      operations: [
        {
          type: 'create_agent',
          data: {
            name: 'Atomicity Fail Test Agent 1',
            type: 'execution',
            capabilities: ['execution']
          }
        },
        {
          type: 'create_agent',
          data: {
            name: '', // Invalid name to cause failure
            type: 'monitoring',
            capabilities: ['monitoring']
          }
        },
        {
          type: 'create_task',
          data: {
            title: 'Atomicity Fail Test Task',
            description: 'This should not be created',
            priority: 'medium'
          }
        }
      ],
      should_fail: true
    });

    // Transaction should fail and rollback all operations
    expect(atomicityFailureResponse.status).toBe(400);
    expect(atomicityFailureResponse.data.transaction_success).toBe(false);
    expect(atomicityFailureResponse.data.rollback_completed).toBe(true);

    // Verify no data was persisted
    const agentsResponse = await helpers.apiRequest('GET', '/agents?name=Atomicity Fail Test Agent 1');
    expect(agentsResponse.data.length).toBe(0);

    // Test Consistency - Database constraints are enforced
    const consistencyTestResponse = await helpers.apiRequest('POST', '/admin/database/test-constraints', {
      test_cases: [
        'foreign_key_constraints',
        'unique_constraints',
        'check_constraints',
        'not_null_constraints'
      ]
    });

    CustomAssertions.expectApiResponse(consistencyTestResponse, 200);
    expect(consistencyTestResponse.data.all_constraints_passed).toBe(true);

    // Test Isolation - Concurrent transactions don't interfere
    const isolationTestResponse = await helpers.apiRequest('POST', '/admin/database/test-isolation', {
      concurrent_transactions: 5,
      operations_per_transaction: 3
    });

    CustomAssertions.expectApiResponse(isolationTestResponse, 200);
    expect(isolationTestResponse.data.isolation_maintained).toBe(true);
    expect(isolationTestResponse.data.no_dirty_reads).toBe(true);
    expect(isolationTestResponse.data.no_phantom_reads).toBe(true);

    // Test Durability - Committed data survives system restart simulation
    const durabilityTestAgent = await helpers.createTestAgent({
      name: 'Durability Test Agent',
      type: 'execution',
      capabilities: ['execution']
    });

    // Simulate system restart by forcing connection pool reset
    await helpers.apiRequest('POST', '/admin/database/simulate-restart');

    // Verify data persists after restart
    const persistedAgentResponse = await helpers.apiRequest('GET', `/agents/${durabilityTestAgent.data.id}`);
    CustomAssertions.expectApiResponse(persistedAgentResponse, 200);
    expect(persistedAgentResponse.data.name).toBe('Durability Test Agent');
  });

  test('Database migration and schema validation', async () => {
    test.info().annotations.push({
      type: 'database-test',
      description: 'Tests database migration execution and schema validation'
    });

    // Check current migration status
    const migrationStatusResponse = await helpers.apiRequest('GET', '/admin/database/migration-status');
    CustomAssertions.expectApiResponse(migrationStatusResponse, 200);

    const migrationStatus = migrationStatusResponse.data;
    expect(migrationStatus.current_version).toBeDefined();
    expect(migrationStatus.pending_migrations).toBeDefined();
    expect(Array.isArray(migrationStatus.applied_migrations)).toBe(true);

    // Validate database schema
    const schemaValidationResponse = await helpers.apiRequest('POST', '/admin/database/validate-schema');
    CustomAssertions.expectApiResponse(schemaValidationResponse, 200);

    const schemaValidation = schemaValidationResponse.data;
    expect(schemaValidation.schema_valid).toBe(true);
    expect(schemaValidation.validation_errors.length).toBe(0);

    // Test table structure validation
    const expectedTables = [
      'agents',
      'tasks',
      'workflows',
      'workflow_executions',
      'audit_logs',
      'metrics',
      'alerts',
      'policies',
      'users'
    ];

    for (const tableName of expectedTables) {
      const tableInfoResponse = await helpers.apiRequest('GET', `/admin/database/table-info/${tableName}`);
      CustomAssertions.expectApiResponse(tableInfoResponse, 200);

      const tableInfo = tableInfoResponse.data;
      expect(tableInfo.table_exists).toBe(true);
      expect(tableInfo.columns.length).toBeGreaterThan(0);
      expect(tableInfo.indexes.length).toBeGreaterThan(0);
    }

    // Test foreign key relationships
    const relationshipResponse = await helpers.apiRequest('GET', '/admin/database/relationships');
    CustomAssertions.expectApiResponse(relationshipResponse, 200);

    const relationships = relationshipResponse.data;
    expect(relationships.foreign_keys.length).toBeGreaterThan(0);
    expect(relationships.integrity_check).toBe(true);

    // Test migration rollback capability (if supported)
    const rollbackTestResponse = await helpers.apiRequest('POST', '/admin/database/test-rollback', {
      test_migration: true,
      dry_run: true
    });

    CustomAssertions.expectApiResponse(rollbackTestResponse, 200);
    expect(rollbackTestResponse.data.rollback_possible).toBe(true);
  });

  test('Database backup and recovery procedures', async () => {
    test.info().annotations.push({
      type: 'database-test',
      description: 'Tests database backup creation and recovery procedures'
    });

    // Create test data for backup
    const backupTestAgents = [];
    for (let i = 0; i < 5; i++) {
      const agent = await helpers.createTestAgent({
        name: `Backup Test Agent ${i + 1}`,
        type: 'execution',
        capabilities: ['execution']
      });
      backupTestAgents.push(agent.data);
    }

    // Create test tasks
    const backupTestTasks = [];
    for (let i = 0; i < 10; i++) {
      const task = await helpers.createTestTask({
        title: `Backup Test Task ${i + 1}`,
        assignedAgent: backupTestAgents[i % 5].id
      });
      backupTestTasks.push(task.data);
    }

    // Create database backup
    const backupResponse = await helpers.apiRequest('POST', '/admin/database/backup', {
      backup_type: 'full',
      compression: true,
      include_blob_data: true,
      description: 'E2E test backup'
    });

    CustomAssertions.expectApiResponse(backupResponse, 201);

    const backup = backupResponse.data;
    expect(backup.backup_id).toBeDefined();
    expect(backup.status).toBe('started');

    // Monitor backup progress
    let backupStatus = 'started';
    let attempts = 0;
    while (backupStatus !== 'completed' && backupStatus !== 'failed' && attempts < 20) {
      await new Promise(resolve => setTimeout(resolve, 2000));

      const statusResponse = await helpers.apiRequest('GET', `/admin/database/backup/${backup.backup_id}/status`);
      CustomAssertions.expectApiResponse(statusResponse, 200);

      backupStatus = statusResponse.data.status;
      attempts++;
    }

    expect(backupStatus).toBe('completed');

    // Verify backup details
    const backupDetailsResponse = await helpers.apiRequest('GET', `/admin/database/backup/${backup.backup_id}`);
    CustomAssertions.expectApiResponse(backupDetailsResponse, 200);

    const backupDetails = backupDetailsResponse.data;
    expect(backupDetails.size_bytes).toBeGreaterThan(0);
    expect(backupDetails.table_count).toBeGreaterThan(0);
    expect(backupDetails.record_count).toBeGreaterThan(0);

    // Test backup verification
    const verificationResponse = await helpers.apiRequest('POST', `/admin/database/backup/${backup.backup_id}/verify`);
    CustomAssertions.expectApiResponse(verificationResponse, 200);

    expect(verificationResponse.data.verification_passed).toBe(true);
    expect(verificationResponse.data.integrity_check).toBe(true);

    // Test point-in-time recovery simulation
    const recoveryTestResponse = await helpers.apiRequest('POST', '/admin/database/test-recovery', {
      backup_id: backup.backup_id,
      test_mode: true,
      target_timestamp: new Date().toISOString()
    });

    CustomAssertions.expectApiResponse(recoveryTestResponse, 200);
    expect(recoveryTestResponse.data.recovery_feasible).toBe(true);
    expect(recoveryTestResponse.data.estimated_recovery_time).toBeDefined();

    // Test backup cleanup
    const oldBackupsResponse = await helpers.apiRequest('GET', '/admin/database/backups?older_than=30d');
    CustomAssertions.expectApiResponse(oldBackupsResponse, 200);

    if (oldBackupsResponse.data.length > 0) {
      const cleanupResponse = await helpers.apiRequest('DELETE', '/admin/database/backups/cleanup', {
        retention_days: 30,
        keep_minimum: 5,
        dry_run: true
      });

      CustomAssertions.expectApiResponse(cleanupResponse, 200);
      expect(cleanupResponse.data.backups_to_delete).toBeDefined();
    }
  });

  test('Database performance optimization and indexing', async () => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests database performance optimization and index effectiveness'
    });

    // Test query performance analysis
    const performanceAnalysisResponse = await helpers.apiRequest('POST', '/admin/database/analyze-performance', {
      include_slow_queries: true,
      include_index_usage: true,
      time_range: '1h'
    });

    CustomAssertions.expectApiResponse(performanceAnalysisResponse, 200);

    const performanceData = performanceAnalysisResponse.data;
    expect(performanceData.slow_queries).toBeDefined();
    expect(performanceData.index_usage).toBeDefined();
    expect(performanceData.table_stats).toBeDefined();

    // Test index effectiveness
    const indexAnalysisResponse = await helpers.apiRequest('GET', '/admin/database/index-analysis');
    CustomAssertions.expectApiResponse(indexAnalysisResponse, 200);

    const indexAnalysis = indexAnalysisResponse.data;
    expect(indexAnalysis.total_indexes).toBeGreaterThan(0);
    expect(indexAnalysis.unused_indexes).toBeDefined();
    expect(indexAnalysis.missing_indexes).toBeDefined();

    // Performance test with large dataset
    const largeBatch = [];
    for (let i = 0; i < 100; i++) {
      largeBatch.push({
        name: `Performance Test Agent ${i}`,
        type: 'execution',
        capabilities: ['execution']
      });
    }

    const batchStartTime = Date.now();
    const batchCreateResponse = await helpers.apiRequest('POST', '/agents/batch', {
      agents: largeBatch
    });
    const batchCreateTime = Date.now() - batchStartTime;

    CustomAssertions.expectApiResponse(batchCreateResponse, 201);
    CustomAssertions.expectPerformance(batchCreateTime, 10000); // 10 seconds max for 100 records

    // Test query performance with larger dataset
    const queryPerformanceTests = [
      {
        name: 'Simple SELECT',
        query: '/agents?limit=10',
        maxTime: 100
      },
      {
        name: 'Filtered SELECT',
        query: '/agents?type=execution&limit=50',
        maxTime: 200
      },
      {
        name: 'Complex JOIN',
        query: '/tasks?include_agent=true&status=pending&limit=20',
        maxTime: 500
      },
      {
        name: 'Aggregation Query',
        query: '/admin/database/stats/agent-summary',
        maxTime: 1000
      }
    ];

    const performanceResults = [];

    for (const test of queryPerformanceTests) {
      const testStartTime = Date.now();
      const response = await helpers.apiRequest('GET', test.query);
      const queryTime = Date.now() - testStartTime;

      CustomAssertions.expectApiResponse(response, 200);
      CustomAssertions.expectPerformance(queryTime, test.maxTime);

      performanceResults.push({
        name: test.name,
        time: queryTime,
        maxTime: test.maxTime
      });
    }

    // Test connection pool under sustained load
    const sustainedLoadStartTime = Date.now();
    const sustainedQueries = [];

    for (let i = 0; i < 50; i++) {
      sustainedQueries.push(
        helpers.apiRequest('GET', `/agents?offset=${i * 2}&limit=2`)
      );
    }

    const sustainedResponses = await Promise.all(sustainedQueries);
    const sustainedLoadTime = Date.now() - sustainedLoadStartTime;

    sustainedResponses.forEach(response => {
      CustomAssertions.expectApiResponse(response, 200);
    });

    CustomAssertions.expectPerformance(sustainedLoadTime, 15000); // 15 seconds max

    console.log(`Database Performance Results:
      Batch insert (100 records): ${batchCreateTime}ms
      Query performance:
        ${performanceResults.map(r => `${r.name}: ${r.time}ms (max: ${r.maxTime}ms)`).join('\n        ')}
      Sustained load (50 queries): ${sustainedLoadTime}ms`);

    // Test database statistics and maintenance
    const statsResponse = await helpers.apiRequest('GET', '/admin/database/statistics');
    CustomAssertions.expectApiResponse(statsResponse, 200);

    const stats = statsResponse.data;
    expect(stats.total_size_bytes).toBeGreaterThan(0);
    expect(stats.table_sizes).toBeDefined();
    expect(stats.index_sizes).toBeDefined();

    // Test database maintenance operations
    const maintenanceResponse = await helpers.apiRequest('POST', '/admin/database/maintenance', {
      operations: ['analyze_tables', 'update_statistics'],
      dry_run: false
    });

    CustomAssertions.expectApiResponse(maintenanceResponse, 200);
    expect(maintenanceResponse.data.operations_completed).toBeGreaterThan(0);
  });

  test('Database security and access control', async () => {
    test.info().annotations.push({
      type: 'security',
      description: 'Tests database security, access control, and audit logging'
    });

    // Test database user permissions
    const permissionsResponse = await helpers.apiRequest('GET', '/admin/database/permissions');
    CustomAssertions.expectApiResponse(permissionsResponse, 200);

    const permissions = permissionsResponse.data;
    expect(permissions.application_user).toBeDefined();
    expect(permissions.read_only_user).toBeDefined();
    expect(permissions.admin_user).toBeDefined();

    // Test SQL injection prevention
    const injectionTestCases = [
      "'; DROP TABLE agents; --",
      "' OR '1'='1",
      "' UNION SELECT * FROM users --",
      "'; INSERT INTO agents VALUES ('malicious'); --"
    ];

    for (const injectionCase of injectionTestCases) {
      const injectionResponse = await helpers.apiRequest('GET', `/agents?name=${encodeURIComponent(injectionCase)}`);

      // Should return empty results, not cause errors or unauthorized data access
      CustomAssertions.expectApiResponse(injectionResponse, 200);
      expect(injectionResponse.data.length).toBe(0);
    }

    // Test audit logging
    const auditTestResponse = await helpers.apiRequest('POST', '/admin/database/test-audit', {
      operations: [
        'create_agent',
        'update_agent',
        'delete_agent',
        'read_sensitive_data'
      ]
    });

    CustomAssertions.expectApiResponse(auditTestResponse, 200);

    // Verify audit logs were created
    const auditLogsResponse = await helpers.apiRequest('GET', '/security/audit-logs?source=database&limit=10');
    CustomAssertions.expectApiResponse(auditLogsResponse, 200);

    const auditLogs = auditLogsResponse.data;
    expect(auditLogs.length).toBeGreaterThan(0);

    const testAuditLog = auditLogs.find(log => log.operation === 'create_agent');
    expect(testAuditLog).toBeDefined();
    expect(testAuditLog.timestamp).toBeDefined();
    expect(testAuditLog.user_id).toBeDefined();

    // Test data encryption at rest
    const encryptionStatusResponse = await helpers.apiRequest('GET', '/admin/database/encryption-status');
    CustomAssertions.expectApiResponse(encryptionStatusResponse, 200);

    const encryptionStatus = encryptionStatusResponse.data;
    expect(encryptionStatus.encryption_enabled).toBe(true);
    expect(encryptionStatus.encrypted_tables).toBeDefined();

    // Test sensitive data handling
    const sensitiveDataResponse = await helpers.apiRequest('POST', '/admin/database/test-sensitive-data', {
      test_encryption: true,
      test_masking: true,
      test_access_control: true
    });

    CustomAssertions.expectApiResponse(sensitiveDataResponse, 200);
    expect(sensitiveDataResponse.data.encryption_working).toBe(true);
    expect(sensitiveDataResponse.data.masking_working).toBe(true);
    expect(sensitiveDataResponse.data.access_control_working).toBe(true);

    // Test connection security
    const connectionSecurityResponse = await helpers.apiRequest('GET', '/admin/database/connection-security');
    CustomAssertions.expectApiResponse(connectionSecurityResponse, 200);

    const connectionSecurity = connectionSecurityResponse.data;
    expect(connectionSecurity.ssl_enabled).toBe(true);
    expect(connectionSecurity.certificate_valid).toBe(true);
  });
});