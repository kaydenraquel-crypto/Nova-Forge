import { test, expect } from '@playwright/test';
import { TestHelpers, CustomAssertions, TEST_CONSTANTS } from '../../utils/test-helpers';

test.describe('Redis Integration and Pub/Sub Testing', () => {
  let helpers: TestHelpers;

  test.beforeEach(async ({ page, baseURL }) => {
    helpers = new TestHelpers(page, baseURL, process.env.API_URL || 'http://localhost:8000');
  });

  test.afterEach(async () => {
    await helpers.cleanupTestData();
  });

  test('Redis connection and basic operations', async () => {
    test.info().annotations.push({
      type: 'redis-test',
      description: 'Tests Redis connection, basic operations, and health monitoring'
    });

    // Test Redis health status
    const healthResponse = await helpers.apiRequest('GET', '/admin/redis/health');
    CustomAssertions.expectApiResponse(healthResponse, 200);

    const healthStatus = healthResponse.data;
    expect(healthStatus.connected).toBe(true);
    expect(healthStatus.ping_response).toBe('PONG');
    expect(healthStatus.uptime_seconds).toBeGreaterThan(0);

    // Test basic key-value operations
    const setKeyResponse = await helpers.apiRequest('POST', '/admin/redis/set', {
      key: 'test:e2e:basic',
      value: 'Basic Redis Test Value',
      ttl: 3600 // 1 hour
    });
    CustomAssertions.expectApiResponse(setKeyResponse, 200);

    // Test key retrieval
    const getKeyResponse = await helpers.apiRequest('GET', '/admin/redis/get/test:e2e:basic');
    CustomAssertions.expectApiResponse(getKeyResponse, 200);
    expect(getKeyResponse.data.value).toBe('Basic Redis Test Value');

    // Test key existence
    const existsResponse = await helpers.apiRequest('GET', '/admin/redis/exists/test:e2e:basic');
    CustomAssertions.expectApiResponse(existsResponse, 200);
    expect(existsResponse.data.exists).toBe(true);

    // Test key expiration
    const expireResponse = await helpers.apiRequest('POST', '/admin/redis/expire', {
      key: 'test:e2e:basic',
      seconds: 1
    });
    CustomAssertions.expectApiResponse(expireResponse, 200);

    // Wait for expiration and verify
    await new Promise(resolve => setTimeout(resolve, 1100));

    const expiredKeyResponse = await helpers.apiRequest('GET', '/admin/redis/get/test:e2e:basic');
    expect(expiredKeyResponse.status).toBe(404);

    // Test hash operations
    const hashSetResponse = await helpers.apiRequest('POST', '/admin/redis/hset', {
      key: 'test:e2e:hash',
      field: 'agent_id',
      value: 'agent-123'
    });
    CustomAssertions.expectApiResponse(hashSetResponse, 200);

    const hashGetResponse = await helpers.apiRequest('GET', '/admin/redis/hget/test:e2e:hash/agent_id');
    CustomAssertions.expectApiResponse(hashGetResponse, 200);
    expect(hashGetResponse.data.value).toBe('agent-123');

    // Test list operations
    const listPushResponse = await helpers.apiRequest('POST', '/admin/redis/lpush', {
      key: 'test:e2e:list',
      values: ['item1', 'item2', 'item3']
    });
    CustomAssertions.expectApiResponse(listPushResponse, 200);

    const listLengthResponse = await helpers.apiRequest('GET', '/admin/redis/llen/test:e2e:list');
    CustomAssertions.expectApiResponse(listLengthResponse, 200);
    expect(listLengthResponse.data.length).toBe(3);

    // Cleanup test keys
    await helpers.apiRequest('DELETE', '/admin/redis/delete', {
      keys: ['test:e2e:hash', 'test:e2e:list']
    });
  });

  test('Redis pub/sub messaging system', async () => {
    test.info().annotations.push({
      type: 'redis-test',
      description: 'Tests Redis pub/sub messaging for real-time communication'
    });

    // Test pub/sub subscription
    const subscribeResponse = await helpers.apiRequest('POST', '/admin/redis/subscribe', {
      channels: ['test:e2e:events', 'test:e2e:notifications'],
      client_id: 'e2e-test-client'
    });
    CustomAssertions.expectApiResponse(subscribeResponse, 200);

    const subscriptionId = subscribeResponse.data.subscription_id;
    expect(subscriptionId).toBeDefined();

    // Wait a moment for subscription to be established
    await new Promise(resolve => setTimeout(resolve, 500));

    // Test message publishing
    const publishResponse = await helpers.apiRequest('POST', '/admin/redis/publish', {
      channel: 'test:e2e:events',
      message: {
        type: 'agent_created',
        data: {
          agent_id: 'test-agent-123',
          name: 'Test Agent',
          timestamp: new Date().toISOString()
        }
      }
    });
    CustomAssertions.expectApiResponse(publishResponse, 200);
    expect(publishResponse.data.subscribers_notified).toBeGreaterThan(0);

    // Test message retrieval
    await new Promise(resolve => setTimeout(resolve, 500));

    const messagesResponse = await helpers.apiRequest('GET', `/admin/redis/messages/${subscriptionId}`);
    CustomAssertions.expectApiResponse(messagesResponse, 200);

    const messages = messagesResponse.data.messages;
    expect(messages.length).toBeGreaterThan(0);

    const testMessage = messages.find(msg => msg.channel === 'test:e2e:events');
    expect(testMessage).toBeDefined();
    expect(testMessage.message.type).toBe('agent_created');
    expect(testMessage.message.data.agent_id).toBe('test-agent-123');

    // Test pattern subscription
    const patternSubscribeResponse = await helpers.apiRequest('POST', '/admin/redis/psubscribe', {
      patterns: ['test:e2e:*'],
      client_id: 'e2e-pattern-client'
    });
    CustomAssertions.expectApiResponse(patternSubscribeResponse, 200);

    const patternSubscriptionId = patternSubscribeResponse.data.subscription_id;

    // Publish to pattern-matched channel
    await helpers.apiRequest('POST', '/admin/redis/publish', {
      channel: 'test:e2e:pattern-test',
      message: {
        type: 'pattern_message',
        data: { test: true }
      }
    });

    await new Promise(resolve => setTimeout(resolve, 500));

    const patternMessagesResponse = await helpers.apiRequest('GET', `/admin/redis/messages/${patternSubscriptionId}`);
    CustomAssertions.expectApiResponse(patternMessagesResponse, 200);

    const patternMessages = patternMessagesResponse.data.messages;
    expect(patternMessages.length).toBeGreaterThan(0);

    // Test unsubscription
    const unsubscribeResponse = await helpers.apiRequest('POST', '/admin/redis/unsubscribe', {
      subscription_id: subscriptionId
    });
    CustomAssertions.expectApiResponse(unsubscribeResponse, 200);

    const patternUnsubscribeResponse = await helpers.apiRequest('POST', '/admin/redis/unsubscribe', {
      subscription_id: patternSubscriptionId
    });
    CustomAssertions.expectApiResponse(patternUnsubscribeResponse, 200);
  });

  test('Redis caching functionality', async () => {
    test.info().annotations.push({
      type: 'redis-test',
      description: 'Tests Redis caching functionality and cache invalidation'
    });

    // Create test agent for caching
    const testAgent = await helpers.createTestAgent({
      name: 'Cache Test Agent',
      type: 'execution',
      capabilities: ['execution']
    });

    // Test cache miss (first request)
    const cacheMissStartTime = Date.now();
    const firstResponse = await helpers.apiRequest('GET', `/agents/${testAgent.data.id}?use_cache=true`);
    const cacheMissTime = Date.now() - cacheMissStartTime;

    CustomAssertions.expectApiResponse(firstResponse, 200);
    expect(firstResponse.data.name).toBe('Cache Test Agent');

    // Test cache hit (second request)
    const cacheHitStartTime = Date.now();
    const secondResponse = await helpers.apiRequest('GET', `/agents/${testAgent.data.id}?use_cache=true`);
    const cacheHitTime = Date.now() - cacheHitStartTime;

    CustomAssertions.expectApiResponse(secondResponse, 200);
    expect(secondResponse.data.name).toBe('Cache Test Agent');

    // Cache hit should be significantly faster
    expect(cacheHitTime).toBeLessThan(cacheMissTime / 2);

    // Test cache invalidation
    const updateResponse = await helpers.apiRequest('PUT', `/agents/${testAgent.data.id}`, {
      name: 'Updated Cache Test Agent',
      description: 'Agent updated to test cache invalidation'
    });
    CustomAssertions.expectApiResponse(updateResponse, 200);

    // Verify cache was invalidated
    const afterUpdateResponse = await helpers.apiRequest('GET', `/agents/${testAgent.data.id}?use_cache=true`);
    CustomAssertions.expectApiResponse(afterUpdateResponse, 200);
    expect(afterUpdateResponse.data.name).toBe('Updated Cache Test Agent');

    // Test cache statistics
    const cacheStatsResponse = await helpers.apiRequest('GET', '/admin/redis/cache-stats');
    CustomAssertions.expectApiResponse(cacheStatsResponse, 200);

    const cacheStats = cacheStatsResponse.data;
    expect(cacheStats.total_requests).toBeGreaterThan(0);
    expect(cacheStats.cache_hits).toBeGreaterThan(0);
    expect(cacheStats.cache_misses).toBeGreaterThan(0);
    expect(cacheStats.hit_ratio).toBeGreaterThan(0);

    // Test cache key patterns
    const cacheKeysResponse = await helpers.apiRequest('GET', '/admin/redis/cache-keys?pattern=agent:*');
    CustomAssertions.expectApiResponse(cacheKeysResponse, 200);

    const cacheKeys = cacheKeysResponse.data.keys;
    expect(Array.isArray(cacheKeys)).toBe(true);

    // Test cache eviction
    const evictionResponse = await helpers.apiRequest('POST', '/admin/redis/cache-evict', {
      pattern: 'agent:*',
      type: 'pattern'
    });
    CustomAssertions.expectApiResponse(evictionResponse, 200);
    expect(evictionResponse.data.keys_evicted).toBeGreaterThan(0);

    console.log(`Redis Caching Performance:
      Cache miss time: ${cacheMissTime}ms
      Cache hit time: ${cacheHitTime}ms
      Performance improvement: ${((cacheMissTime - cacheHitTime) / cacheMissTime * 100).toFixed(1)}%
      Hit ratio: ${(cacheStats.hit_ratio * 100).toFixed(1)}%`);
  });

  test('Redis session management', async () => {
    test.info().annotations.push({
      type: 'redis-test',
      description: 'Tests Redis-based session management and storage'
    });

    // Create a session
    const sessionResponse = await helpers.apiRequest('POST', '/admin/redis/sessions', {
      user_id: 'test-user-123',
      session_data: {
        username: 'testuser',
        role: 'admin',
        permissions: ['read', 'write', 'admin'],
        login_time: new Date().toISOString()
      },
      ttl: 3600 // 1 hour
    });
    CustomAssertions.expectApiResponse(sessionResponse, 200);

    const sessionId = sessionResponse.data.session_id;
    expect(sessionId).toBeDefined();

    // Retrieve session
    const getSessionResponse = await helpers.apiRequest('GET', `/admin/redis/sessions/${sessionId}`);
    CustomAssertions.expectApiResponse(getSessionResponse, 200);

    const sessionData = getSessionResponse.data;
    expect(sessionData.user_id).toBe('test-user-123');
    expect(sessionData.username).toBe('testuser');
    expect(sessionData.role).toBe('admin');

    // Update session
    const updateSessionResponse = await helpers.apiRequest('PUT', `/admin/redis/sessions/${sessionId}`, {
      last_activity: new Date().toISOString(),
      current_page: '/dashboard',
      activity_count: 1
    });
    CustomAssertions.expectApiResponse(updateSessionResponse, 200);

    // Verify session update
    const updatedSessionResponse = await helpers.apiRequest('GET', `/admin/redis/sessions/${sessionId}`);
    CustomAssertions.expectApiResponse(updatedSessionResponse, 200);
    expect(updatedSessionResponse.data.current_page).toBe('/dashboard');
    expect(updatedSessionResponse.data.activity_count).toBe(1);

    // Test session expiration extension
    const extendSessionResponse = await helpers.apiRequest('POST', `/admin/redis/sessions/${sessionId}/extend`, {
      additional_seconds: 1800 // 30 minutes
    });
    CustomAssertions.expectApiResponse(extendSessionResponse, 200);

    // Test session listing by user
    const userSessionsResponse = await helpers.apiRequest('GET', '/admin/redis/sessions?user_id=test-user-123');
    CustomAssertions.expectApiResponse(userSessionsResponse, 200);

    const userSessions = userSessionsResponse.data.sessions;
    expect(userSessions.length).toBeGreaterThan(0);
    expect(userSessions.some(session => session.session_id === sessionId)).toBe(true);

    // Test active sessions count
    const activeSessionsResponse = await helpers.apiRequest('GET', '/admin/redis/sessions/active-count');
    CustomAssertions.expectApiResponse(activeSessionsResponse, 200);
    expect(activeSessionsResponse.data.active_sessions).toBeGreaterThan(0);

    // Test session cleanup
    const cleanupResponse = await helpers.apiRequest('POST', '/admin/redis/sessions/cleanup', {
      remove_expired: true,
      remove_inactive_older_than: '24h'
    });
    CustomAssertions.expectApiResponse(cleanupResponse, 200);

    // Delete session
    const deleteSessionResponse = await helpers.apiRequest('DELETE', `/admin/redis/sessions/${sessionId}`);
    CustomAssertions.expectApiResponse(deleteSessionResponse, 200);

    // Verify session deletion
    const deletedSessionResponse = await helpers.apiRequest('GET', `/admin/redis/sessions/${sessionId}`);
    expect(deletedSessionResponse.status).toBe(404);
  });

  test('Redis rate limiting and throttling', async () => {
    test.info().annotations.push({
      type: 'redis-test',
      description: 'Tests Redis-based rate limiting and request throttling'
    });

    const testKey = 'test:rate-limit:e2e';
    const rateLimitConfig = {
      key: testKey,
      window_seconds: 60,
      max_requests: 10
    };

    // Setup rate limiting rule
    const setupResponse = await helpers.apiRequest('POST', '/admin/redis/rate-limit/setup', rateLimitConfig);
    CustomAssertions.expectApiResponse(setupResponse, 200);

    // Test rate limiting under normal load
    const normalRequests = [];
    for (let i = 0; i < 5; i++) {
      normalRequests.push(
        helpers.apiRequest('POST', '/admin/redis/rate-limit/check', {
          key: testKey,
          identifier: 'test-client-1'
        })
      );
    }

    const normalResults = await Promise.all(normalRequests);
    normalResults.forEach(result => {
      CustomAssertions.expectApiResponse(result, 200);
      expect(result.data.allowed).toBe(true);
      expect(result.data.remaining_requests).toBeGreaterThanOrEqual(0);
    });

    // Test rate limiting under excessive load
    const excessiveRequests = [];
    for (let i = 0; i < 15; i++) {
      excessiveRequests.push(
        helpers.apiRequest('POST', '/admin/redis/rate-limit/check', {
          key: testKey,
          identifier: 'test-client-2'
        }).catch(error => ({ error: true, status: error.response?.status }))
      );
    }

    const excessiveResults = await Promise.all(excessiveRequests);

    const allowedRequests = excessiveResults.filter(result => !result.error && result.data.allowed).length;
    const blockedRequests = excessiveResults.filter(result => result.error && result.status === 429).length;

    expect(allowedRequests).toBeLessThanOrEqual(10);
    expect(blockedRequests).toBeGreaterThan(0);

    // Test rate limit status
    const statusResponse = await helpers.apiRequest('GET', `/admin/redis/rate-limit/status/${testKey}/test-client-2`);
    CustomAssertions.expectApiResponse(statusResponse, 200);

    const status = statusResponse.data;
    expect(status.requests_made).toBe(10); // Should be capped at limit
    expect(status.window_remaining_seconds).toBeGreaterThan(0);

    // Test sliding window rate limiting
    const slidingWindowConfig = {
      key: 'test:sliding-window:e2e',
      window_seconds: 10,
      max_requests: 5,
      type: 'sliding_window'
    };

    const slidingSetupResponse = await helpers.apiRequest('POST', '/admin/redis/rate-limit/setup', slidingWindowConfig);
    CustomAssertions.expectApiResponse(slidingSetupResponse, 200);

    // Test sliding window behavior
    const slidingRequests = [];
    for (let i = 0; i < 3; i++) {
      slidingRequests.push(
        helpers.apiRequest('POST', '/admin/redis/rate-limit/check', {
          key: 'test:sliding-window:e2e',
          identifier: 'sliding-client'
        })
      );
    }

    await Promise.all(slidingRequests);

    // Wait partial window and make more requests
    await new Promise(resolve => setTimeout(resolve, 5000));

    const additionalSlidingRequests = [];
    for (let i = 0; i < 3; i++) {
      additionalSlidingRequests.push(
        helpers.apiRequest('POST', '/admin/redis/rate-limit/check', {
          key: 'test:sliding-window:e2e',
          identifier: 'sliding-client'
        }).catch(error => ({ error: true, status: error.response?.status }))
      );
    }

    const additionalResults = await Promise.all(additionalSlidingRequests);
    const additionalAllowed = additionalResults.filter(result => !result.error).length;

    expect(additionalAllowed).toBeGreaterThan(0); // Some should be allowed due to sliding window

    console.log(`Redis Rate Limiting Results:
      Normal load: 5/5 requests allowed
      Excessive load: ${allowedRequests}/15 requests allowed, ${blockedRequests} blocked
      Sliding window: ${additionalAllowed}/3 additional requests allowed after partial window`);
  });

  test('Redis distributed locking', async () => {
    test.info().annotations.push({
      type: 'redis-test',
      description: 'Tests Redis-based distributed locking mechanism'
    });

    const lockKey = 'test:lock:critical-resource';
    const lockTimeout = 5000; // 5 seconds

    // Test lock acquisition
    const acquireLockResponse = await helpers.apiRequest('POST', '/admin/redis/locks/acquire', {
      key: lockKey,
      timeout_ms: lockTimeout,
      owner: 'test-process-1'
    });
    CustomAssertions.expectApiResponse(acquireLockResponse, 200);

    const lockToken = acquireLockResponse.data.lock_token;
    expect(lockToken).toBeDefined();
    expect(acquireLockResponse.data.acquired).toBe(true);

    // Test lock contention (second process trying to acquire same lock)
    const contentionResponse = await helpers.apiRequest('POST', '/admin/redis/locks/acquire', {
      key: lockKey,
      timeout_ms: 1000, // Short timeout
      owner: 'test-process-2'
    });

    expect(contentionResponse.status).toBe(423); // Locked
    expect(contentionResponse.data.acquired).toBe(false);

    // Test lock status
    const statusResponse = await helpers.apiRequest('GET', `/admin/redis/locks/status/${lockKey}`);
    CustomAssertions.expectApiResponse(statusResponse, 200);

    const lockStatus = statusResponse.data;
    expect(lockStatus.locked).toBe(true);
    expect(lockStatus.owner).toBe('test-process-1');
    expect(lockStatus.remaining_ms).toBeLessThanOrEqual(lockTimeout);

    // Test lock renewal
    const renewResponse = await helpers.apiRequest('POST', '/admin/redis/locks/renew', {
      key: lockKey,
      lock_token: lockToken,
      additional_ms: 3000
    });
    CustomAssertions.expectApiResponse(renewResponse, 200);
    expect(renewResponse.data.renewed).toBe(true);

    // Test lock release
    const releaseResponse = await helpers.apiRequest('POST', '/admin/redis/locks/release', {
      key: lockKey,
      lock_token: lockToken
    });
    CustomAssertions.expectApiResponse(releaseResponse, 200);
    expect(releaseResponse.data.released).toBe(true);

    // Verify lock is released
    const releasedStatusResponse = await helpers.apiRequest('GET', `/admin/redis/locks/status/${lockKey}`);
    CustomAssertions.expectApiResponse(releasedStatusResponse, 200);
    expect(releasedStatusResponse.data.locked).toBe(false);

    // Test automatic lock expiration
    const expirationTestResponse = await helpers.apiRequest('POST', '/admin/redis/locks/acquire', {
      key: 'test:lock:expiration',
      timeout_ms: 1000, // 1 second
      owner: 'test-process-expiration'
    });
    CustomAssertions.expectApiResponse(expirationTestResponse, 200);

    // Wait for expiration
    await new Promise(resolve => setTimeout(resolve, 1200));

    const expiredStatusResponse = await helpers.apiRequest('GET', '/admin/redis/locks/status/test:lock:expiration');
    CustomAssertions.expectApiResponse(expiredStatusResponse, 200);
    expect(expiredStatusResponse.data.locked).toBe(false);

    // Test concurrent lock attempts
    const concurrentPromises = [];
    for (let i = 0; i < 5; i++) {
      concurrentPromises.push(
        helpers.apiRequest('POST', '/admin/redis/locks/acquire', {
          key: 'test:lock:concurrent',
          timeout_ms: 10000,
          owner: `test-process-${i}`
        }).catch(error => ({ error: true, status: error.response?.status }))
      );
    }

    const concurrentResults = await Promise.all(concurrentPromises);
    const successfulAcquisitions = concurrentResults.filter(result => !result.error && result.data.acquired).length;
    const failedAcquisitions = concurrentResults.filter(result => result.error || !result.data.acquired).length;

    expect(successfulAcquisitions).toBe(1); // Only one should succeed
    expect(failedAcquisitions).toBe(4); // Four should fail

    console.log(`Redis Distributed Locking Results:
      Lock acquisition: successful
      Lock contention: handled correctly
      Automatic expiration: working
      Concurrent acquisitions: ${successfulAcquisitions}/5 successful (expected: 1)`);
  });

  test('Redis performance under load', async () => {
    test.info().annotations.push({
      type: 'performance',
      description: 'Tests Redis performance under various load conditions'
    });

    // Test SET/GET performance
    const setGetTestCount = 1000;
    const setGetStartTime = Date.now();

    const setPromises = [];
    for (let i = 0; i < setGetTestCount; i++) {
      setPromises.push(
        helpers.apiRequest('POST', '/admin/redis/set', {
          key: `perf:test:${i}`,
          value: `Performance test value ${i}`,
          ttl: 3600
        })
      );
    }

    await Promise.all(setPromises);
    const setTime = Date.now() - setGetStartTime;

    const getStartTime = Date.now();
    const getPromises = [];
    for (let i = 0; i < setGetTestCount; i++) {
      getPromises.push(
        helpers.apiRequest('GET', `/admin/redis/get/perf:test:${i}`)
      );
    }

    const getResults = await Promise.all(getPromises);
    const getTime = Date.now() - getStartTime;

    // Verify all operations succeeded
    expect(getResults.filter(result => result.status === 200).length).toBe(setGetTestCount);

    // Test pipeline operations
    const pipelineStartTime = Date.now();
    const pipelineResponse = await helpers.apiRequest('POST', '/admin/redis/pipeline', {
      operations: Array.from({ length: 100 }, (_, i) => ({
        command: 'SET',
        key: `pipeline:test:${i}`,
        value: `Pipeline value ${i}`,
        ttl: 3600
      }))
    });
    const pipelineTime = Date.now() - pipelineStartTime;

    CustomAssertions.expectApiResponse(pipelineResponse, 200);
    expect(pipelineResponse.data.successful_operations).toBe(100);

    // Test pub/sub performance
    const pubSubMessages = 500;
    const pubSubStartTime = Date.now();

    const subscribeResponse = await helpers.apiRequest('POST', '/admin/redis/subscribe', {
      channels: ['perf:test:channel'],
      client_id: 'perf-test-client'
    });
    const subscriptionId = subscribeResponse.data.subscription_id;

    const publishPromises = [];
    for (let i = 0; i < pubSubMessages; i++) {
      publishPromises.push(
        helpers.apiRequest('POST', '/admin/redis/publish', {
          channel: 'perf:test:channel',
          message: { id: i, data: `Message ${i}` }
        })
      );
    }

    await Promise.all(publishPromises);
    const pubSubTime = Date.now() - pubSubStartTime;

    // Wait for message processing
    await new Promise(resolve => setTimeout(resolve, 2000));

    const messagesResponse = await helpers.apiRequest('GET', `/admin/redis/messages/${subscriptionId}`);
    const receivedMessages = messagesResponse.data.messages.length;

    // Test connection pool performance
    const connectionPoolStartTime = Date.now();
    const connectionPromises = [];

    for (let i = 0; i < 50; i++) {
      connectionPromises.push(
        helpers.apiRequest('GET', '/admin/redis/health')
      );
    }

    await Promise.all(connectionPromises);
    const connectionPoolTime = Date.now() - connectionPoolStartTime;

    // Performance expectations
    CustomAssertions.expectPerformance(setTime, 10000); // 10 seconds for 1000 SETs
    CustomAssertions.expectPerformance(getTime, 5000); // 5 seconds for 1000 GETs
    CustomAssertions.expectPerformance(pipelineTime, 2000); // 2 seconds for 100 pipeline operations
    CustomAssertions.expectPerformance(pubSubTime, 5000); // 5 seconds for 500 pub/sub messages
    CustomAssertions.expectPerformance(connectionPoolTime, 3000); // 3 seconds for 50 connection tests

    // Cleanup performance test keys
    await helpers.apiRequest('POST', '/admin/redis/flush-pattern', {
      pattern: 'perf:test:*'
    });

    await helpers.apiRequest('POST', '/admin/redis/flush-pattern', {
      pattern: 'pipeline:test:*'
    });

    await helpers.apiRequest('POST', '/admin/redis/unsubscribe', {
      subscription_id: subscriptionId
    });

    console.log(`Redis Performance Results:
      SET operations: ${setTime}ms for ${setGetTestCount} keys (${(setTime / setGetTestCount).toFixed(2)}ms avg)
      GET operations: ${getTime}ms for ${setGetTestCount} keys (${(getTime / setGetTestCount).toFixed(2)}ms avg)
      Pipeline operations: ${pipelineTime}ms for 100 operations
      Pub/Sub messaging: ${pubSubTime}ms for ${pubSubMessages} messages (${receivedMessages} received)
      Connection pool: ${connectionPoolTime}ms for 50 concurrent connections`);
  });
});