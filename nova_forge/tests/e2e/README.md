# Nova Forge End-to-End Testing Framework

This comprehensive E2E testing framework validates Nova Forge's entire system from a user perspective, covering critical workflows, API integrations, database operations, and service integrations.

## Overview

The E2E testing framework uses **Playwright** for browser automation and API testing, providing:

- ✅ **Critical User Workflows**: Agent onboarding, task assignment, policy approval, security scanning, monitoring
- ✅ **API Testing**: REST endpoints, WebSocket real-time communication, authentication flows
- ✅ **Database Integration**: Connection pools, transactions, performance, backup/recovery
- ✅ **Service Integration**: Redis pub/sub, event streaming, external service connectors
- ✅ **Performance Testing**: Load testing, throughput analysis, resource optimization
- ✅ **Security Testing**: Vulnerability scanning, penetration testing, compliance validation

## Test Structure

```
tests/e2e/
├── package.json                 # Dependencies and scripts
├── playwright.config.ts         # Playwright configuration
├── global-setup.ts             # Global test setup
├── global-teardown.ts          # Global test cleanup
├── utils/
│   └── test-helpers.ts          # Common utilities and helpers
├── tests/
│   ├── workflows/               # User workflow tests
│   │   ├── agent-onboarding.spec.ts
│   │   ├── task-assignment.spec.ts
│   │   ├── policy-approval.spec.ts
│   │   ├── security-scanning.spec.ts
│   │   └── monitoring-alerting.spec.ts
│   ├── api/                     # API integration tests
│   │   ├── rest-endpoints.spec.ts
│   │   └── websocket-integration.spec.ts
│   ├── database/                # Database integration tests
│   │   ├── connection-testing.spec.ts
│   │   └── performance-testing.spec.ts
│   └── services/                # Service integration tests
│       ├── redis-integration.spec.ts
│       ├── event-streaming.spec.ts
│       └── external-integrations.spec.ts
├── reports/                     # Test reports and artifacts
└── run-e2e-tests.sh           # Test execution script
```

## Prerequisites

### System Requirements
- Node.js 18+
- npm or yarn
- Nova Forge backend running on http://localhost:8000
- Nova Forge frontend running on http://localhost:3000
- Redis server accessible
- PostgreSQL database accessible

### Optional External Services (for integration tests)
- MinIO or S3-compatible storage
- Message queue system (RabbitMQ/Kafka)
- External monitoring system (Prometheus)

## Installation

1. **Install dependencies:**
   ```bash
   cd tests/e2e
   npm install
   ```

2. **Install Playwright browsers:**
   ```bash
   npx playwright install
   ```

3. **Configure environment:**
   Copy and configure environment variables:
   ```bash
   cp ../../.env.example .env.local
   ```

## Running Tests

### Full Test Suite
```bash
# Run all tests
./run-e2e-tests.sh

# Or using npm
npm test
```

### Specific Test Categories
```bash
# Run only workflow tests
./run-e2e-tests.sh workflows

# Run only API tests
./run-e2e-tests.sh api

# Run only database tests
./run-e2e-tests.sh database

# Run only service integration tests
./run-e2e-tests.sh services

# Run multiple categories
./run-e2e-tests.sh workflows api performance
```

### Individual Test Files
```bash
# Run specific test file
npx playwright test tests/workflows/agent-onboarding.spec.ts

# Run with specific browser
npx playwright test --project=chromium

# Run in headed mode (visible browser)
npx playwright test --headed

# Run with debugging
npx playwright test --debug
```

### Performance and Security Tests
```bash
# Run performance tests only
npm run test:performance

# Run security tests only
npm run test:security

# Run specific performance test
npx playwright test --grep="@performance"
```

## Test Configuration

### Environment Variables
```bash
# API endpoints
API_URL=http://localhost:8000
BASE_URL=http://localhost:3000

# Test database
TEST_DB_URL=postgresql://test:test@localhost:5432/nova_forge_test

# External services
TEST_REDIS_URL=redis://localhost:6379
TEST_S3_ENDPOINT=http://localhost:9000
TEST_S3_ACCESS_KEY=testuser
TEST_S3_SECRET_KEY=testpass123

# Test configuration
TEST_TIMEOUT=30000
PARALLEL_WORKERS=2
BROWSER=chromium
```

### Playwright Configuration
Key configuration options in `playwright.config.ts`:

- **Projects**: Different browser configurations (chromium, firefox, webkit, mobile)
- **Reporters**: HTML, JSON, JUnit output formats
- **Timeouts**: Action and navigation timeouts
- **Screenshots**: Capture on failure
- **Videos**: Record test execution
- **Traces**: Detailed debugging information

## Test Categories

### 1. User Workflow Tests (`tests/workflows/`)

**Agent Onboarding Workflow**
- Complete registration to activation flow
- Permission validation
- Performance benchmarks
- Real-time updates

**Task Assignment Workflow**
- Manual and automatic assignment
- Dependency handling
- Load balancing
- Error scenarios

**Policy Approval Workflow**
- Policy creation and review
- Multi-approver workflows
- Version management
- Compliance monitoring

**Security Scanning Workflow**
- Vulnerability assessments
- Threat detection
- Incident response
- Penetration testing

**Monitoring and Alerting Workflow**
- Real-time metrics
- Alert configuration
- SLA tracking
- Performance monitoring

### 2. API Integration Tests (`tests/api/`)

**REST Endpoints**
- CRUD operations for all entities
- Authentication and authorization
- Rate limiting
- Error handling
- Performance benchmarks

**WebSocket Integration**
- Real-time event streaming
- Connection management
- Message ordering
- Error recovery
- High-frequency messaging

### 3. Database Integration Tests (`tests/database/`)

**Connection Testing**
- Connection pool management
- ACID compliance
- Migration validation
- Backup and recovery

**Performance Testing**
- Write performance under load
- Read optimization
- Connection pool stress
- Deadlock handling
- Resource optimization

### 4. Service Integration Tests (`tests/services/`)

**Redis Integration**
- Pub/sub messaging
- Caching functionality
- Session management
- Rate limiting
- Distributed locking

**Event Streaming**
- Stream management
- Event processing
- Error handling
- Performance testing
- Complex event processing

**External Integrations**
- API connectors
- Service discovery
- Message queues
- Webhook processing
- Storage integration
- Monitoring integration

## Test Data Management

### Test Data Generation
The framework includes utilities for generating realistic test data:

```typescript
// Generate test agents
const agent = helpers.generateTestData('agent');

// Generate test tasks
const task = helpers.generateTestData('task');

// Generate test workflows
const workflow = helpers.generateTestData('workflow');
```

### Test Data Cleanup
Automatic cleanup after each test ensures isolation:

```typescript
test.afterEach(async () => {
    await helpers.cleanupTestData();
});
```

## Performance Testing

### Performance Metrics
The framework tracks and validates:

- **Response Times**: API endpoint response times
- **Throughput**: Requests per second
- **Resource Usage**: Memory and CPU consumption
- **Connection Pool**: Database connection efficiency
- **Cache Performance**: Hit ratios and latency

### Performance Assertions
```typescript
// Assert response time
CustomAssertions.expectPerformance(responseTime, 1000); // 1 second max

// Assert throughput
expect(throughput).toBeGreaterThan(100); // 100 req/sec minimum
```

## Security Testing

### Security Test Coverage
- SQL injection prevention
- Authentication bypass attempts
- Authorization validation
- Data encryption verification
- Audit logging validation
- Penetration testing simulation

### Security Assertions
```typescript
// Test SQL injection prevention
const injectionResult = await helpers.apiRequest('GET', `/agents?name=${injectionPayload}`);
expect(injectionResult.data.length).toBe(0);

// Verify audit logging
const auditLogs = await helpers.apiRequest('GET', '/security/audit-logs');
expect(auditLogs.data.length).toBeGreaterThan(0);
```

## Monitoring and Reporting

### Test Reports
The framework generates multiple report formats:

1. **HTML Report**: Interactive test results with screenshots and videos
2. **JSON Report**: Machine-readable test results for CI/CD
3. **JUnit Report**: Compatible with CI/CD systems
4. **Coverage Report**: Test coverage analysis

### Real-time Monitoring
- Test execution progress
- Performance metrics tracking
- Resource utilization monitoring
- Error rate tracking

### Dashboard Integration
Results can be integrated with monitoring dashboards:
- Test execution trends
- Performance regression tracking
- Error rate analysis
- Coverage tracking

## CI/CD Integration

### GitHub Actions
```yaml
name: E2E Tests
on: [push, pull_request]
jobs:
  e2e-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-node@v3
        with:
          node-version: '18'
      - name: Install dependencies
        run: cd tests/e2e && npm ci
      - name: Run E2E tests
        run: cd tests/e2e && ./run-e2e-tests.sh
      - name: Upload test results
        uses: actions/upload-artifact@v3
        with:
          name: test-results
          path: tests/e2e/reports/
```

### Docker Integration
```dockerfile
FROM mcr.microsoft.com/playwright:v1.40.0-focal

COPY tests/e2e /app/tests/e2e
WORKDIR /app/tests/e2e

RUN npm ci
CMD ["./run-e2e-tests.sh"]
```

## Troubleshooting

### Common Issues

1. **Connection Timeouts**
   - Increase timeout values in configuration
   - Check service availability
   - Verify network connectivity

2. **Test Data Conflicts**
   - Ensure proper cleanup between tests
   - Use unique identifiers
   - Check database isolation

3. **Performance Test Failures**
   - Verify system resources
   - Check for background processes
   - Adjust performance thresholds

4. **Browser Issues**
   - Update Playwright browsers
   - Check browser compatibility
   - Verify display configuration

### Debug Mode
```bash
# Run tests in debug mode
npx playwright test --debug

# Run with trace collection
npx playwright test --trace on

# Show trace viewer
npx playwright show-trace trace.zip
```

### Logging
Enable detailed logging:
```bash
DEBUG=pw:api npx playwright test
```

## Contributing

### Adding New Tests

1. **Create test file** in appropriate category directory
2. **Follow naming convention**: `*.spec.ts`
3. **Use test helpers** for common operations
4. **Include performance assertions** where applicable
5. **Add proper cleanup** in `afterEach` hooks
6. **Update documentation** for new test coverage

### Test Helper Guidelines

```typescript
// Use provided helpers
const helpers = new TestHelpers(page, baseURL, apiURL);

// Create test data
const agent = await helpers.createTestAgent(agentData);

// Make API requests
const response = await helpers.apiRequest('GET', '/agents');

// Assert responses
CustomAssertions.expectApiResponse(response, 200);
```

### Code Quality
- Follow TypeScript best practices
- Use ESLint and Prettier for code formatting
- Write descriptive test names and descriptions
- Include error scenarios and edge cases
- Maintain test independence and isolation

## Support

For issues and questions:
- Check the troubleshooting section
- Review test logs and reports
- Consult the Nova Forge documentation
- Contact the development team

---

This E2E testing framework ensures Nova Forge delivers reliable, performant, and secure multi-agent orchestration capabilities through comprehensive validation of all system components and user workflows.