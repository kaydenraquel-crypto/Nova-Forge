# Nova Forge Integration Test Suite

This directory contains comprehensive integration tests for the Nova Forge orchestration system. The tests validate end-to-end functionality, database operations, API endpoints, WebSocket connections, and performance characteristics.

## Test Structure

### Test Categories

1. **Database Integration Tests** (`test_database_operations.py`)
   - Real database operations using testcontainers
   - Tests for both SQLite (dev) and PostgreSQL (prod)
   - CRUD operations, transactions, and data integrity
   - Concurrent access patterns

2. **API Endpoint Tests** (`test_api_endpoints.py`)
   - Comprehensive FastAPI endpoint testing
   - Request/response validation
   - Error handling and edge cases
   - Authentication flows (where applicable)

3. **Orchestration Flow Tests** (`test_orchestration_flows.py`)
   - End-to-end workflow testing
   - Mock agent interactions
   - Task lifecycle management
   - Error recovery and retry mechanisms

4. **WebSocket Integration Tests** (`test_websocket_integration.py`)
   - Real-time feature testing
   - Telemetry streaming
   - Multiple client connections
   - Event ordering and delivery

5. **Performance Benchmarks** (`test_performance_benchmarks.py`)
   - Response time measurements
   - Throughput testing
   - Concurrent load testing
   - Resource usage monitoring

## Prerequisites

### Required Dependencies

Install the testing dependencies:

```bash
cd backend/forge_orchestrator
pip install -r requirements.txt
```

Key testing packages:
- `pytest>=8.2.0` - Test framework
- `pytest-asyncio>=0.23.5` - Async test support
- `testcontainers>=4.0.0` - Database containers
- `httpx>=0.27.0` - HTTP client for API tests
- `websockets>=12.0` - WebSocket client testing

### Docker Requirements

For database integration tests, Docker must be installed and running:
- PostgreSQL testcontainers require Docker
- Tests will automatically skip if Docker is unavailable

### Environment Variables

Configure test behavior with environment variables:

```bash
# Skip PostgreSQL tests if Docker is unavailable
export SKIP_POSTGRES_TESTS=true

# Database configuration for tests
export TEST_DATABASE_URL="sqlite:///:memory:"

# Disable external services for isolated testing
export REDIS_URL=""
export USE_SIMULATED_CONNECTORS=true
```

## Running Tests

### Basic Test Execution

Run all integration tests:
```bash
cd tests
pytest integration/
```

Run specific test categories:
```bash
# Database tests only
pytest integration/test_database_operations.py

# API endpoint tests only
pytest integration/test_api_endpoints.py

# Performance benchmarks only
pytest integration/test_performance_benchmarks.py -m performance
```

### Test Markers

Use markers to selectively run tests:

```bash
# Skip slow tests
pytest integration/ -m "not slow"

# Run only PostgreSQL tests
pytest integration/ -m postgres

# Run performance tests only
pytest integration/ -m performance

# Run WebSocket tests only
pytest integration/ -m websocket
```

### Parallel Execution

Run tests in parallel (if pytest-xdist is installed):
```bash
pytest integration/ -n auto
```

### Verbose Output

Get detailed output:
```bash
pytest integration/ -v --tb=long
```

## Test Configuration

### Pytest Configuration

The test suite uses `pytest.ini` for configuration:
- Async mode enabled automatically
- Custom markers defined
- Timeout settings (5 minutes default)
- Warning filters for clean output

### Fixtures

Common fixtures are defined in `conftest.py`:
- `client` - HTTP client for API testing
- `postgres_container` - PostgreSQL container
- `sample_task_data` - Test data fixtures
- Event loop management for async tests

### Mocking Strategy

Tests use strategic mocking:
- **Unit-level**: Mock external dependencies
- **Integration-level**: Use real databases, mock external services
- **E2E-level**: Minimal mocking, real system interactions

## Database Testing

### TestContainers Integration

Database tests use testcontainers for isolated testing:

```python
@pytest.fixture(scope="session")
def postgres_container():
    with PostgresContainer("postgres:15") as postgres:
        yield postgres
```

Benefits:
- Real database behavior
- Isolated test environment
- Automatic cleanup
- Consistent across environments

### Multi-Database Support

Tests run against both SQLite and PostgreSQL:
- SQLite for fast local development
- PostgreSQL for production parity
- Parameterized fixtures test both

## Performance Testing

### Benchmark Categories

1. **Response Time Tests**
   - Individual endpoint latency
   - 95th percentile measurements
   - Consistency under load

2. **Throughput Tests**
   - Requests per second
   - Concurrent operation handling
   - Sustained load performance

3. **Resource Usage Tests**
   - Memory consumption
   - Database connection efficiency
   - Scaling characteristics

### Performance Thresholds

Current performance targets:
- Health endpoint: <100ms average
- Task creation: <500ms average
- Task listing: <1s for 100 tasks
- Concurrent requests: >5 tasks/second

## WebSocket Testing

### Real-Time Features

WebSocket tests validate:
- Connection establishment
- Event streaming
- Multiple concurrent clients
- Message ordering
- Error handling and recovery

### Telemetry Integration

Tests verify telemetry streaming:
- Event subscription/unsubscription
- Queue management
- Broadcast to multiple clients
- Large event handling

## Troubleshooting

### Common Issues

1. **Docker Connection Errors**
   ```bash
   # Ensure Docker is running
   docker info

   # Skip PostgreSQL tests if needed
   export SKIP_POSTGRES_TESTS=true
   ```

2. **Database Connection Issues**
   ```bash
   # Use SQLite for faster testing
   export TEST_DATABASE_URL="sqlite:///:memory:"
   ```

3. **Timeout Errors**
   ```bash
   # Increase timeout for slow environments
   pytest integration/ --timeout=600
   ```

4. **Import Errors**
   ```bash
   # Ensure proper Python path
   export PYTHONPATH="/path/to/nova_forge/backend/forge_orchestrator:$PYTHONPATH"
   ```

### Debug Mode

Run tests in debug mode:
```bash
pytest integration/ --pdb --capture=no
```

### Test Data Inspection

View test database state:
```bash
pytest integration/ --setup-show
pytest integration/ --fixtures
```

## Continuous Integration

### CI/CD Integration

For CI/CD pipelines:

```yaml
# Example GitHub Actions step
- name: Run Integration Tests
  run: |
    cd tests
    pytest integration/ \
      --junitxml=results.xml \
      --cov=forge_orchestrator \
      --cov-report=xml
  env:
    SKIP_POSTGRES_TESTS: false
    TEST_DATABASE_URL: sqlite:///:memory:
```

### Test Reports

Generate test reports:
```bash
# JUnit XML for CI
pytest integration/ --junitxml=test-results.xml

# HTML coverage report
pytest integration/ --cov=forge_orchestrator --cov-report=html

# Performance benchmarks
pytest integration/ -m performance --benchmark-json=benchmarks.json
```

## Contributing

### Adding New Tests

1. Follow naming conventions (`test_*.py`)
2. Use appropriate markers
3. Include docstrings
4. Mock external dependencies appropriately
5. Add fixtures to `conftest.py` if reusable

### Test Quality Guidelines

- **Isolation**: Tests should not depend on each other
- **Determinism**: Tests should produce consistent results
- **Speed**: Prefer fast tests, mark slow ones appropriately
- **Clarity**: Test names should describe what they validate
- **Coverage**: Aim for high test coverage of critical paths

### Performance Test Guidelines

- Set realistic thresholds
- Test under various load conditions
- Monitor resource usage
- Document performance requirements
- Update thresholds as system evolves

## Monitoring and Metrics

The test suite includes monitoring for:
- Test execution time trends
- Flaky test detection
- Performance regression detection
- Database query performance
- Memory usage patterns

Results can be integrated with monitoring systems for continuous quality assurance.