# Nova Forge Integration Testing & Documentation System

## Overview

This comprehensive integration testing and documentation system provides enterprise-grade testing capabilities for Nova Forge, ensuring all services work seamlessly together while maintaining excellent developer experience through automated documentation generation.

## Features

### 🔄 Integration Testing
- **Cross-Service Testing**: Comprehensive testing across all Nova Forge services
- **API Contract Validation**: Automated OpenAPI contract validation and compatibility checking
- **Multi-Agent Scenarios**: Complex multi-agent workflow testing and coordination
- **Workflow Testing**: End-to-end workflow validation with branching and error handling
- **Failure Scenarios**: Comprehensive failure testing with recovery validation
- **Performance Testing**: Load testing and performance monitoring

### 📚 Documentation Generation
- **Automated OpenAPI Generation**: Auto-generates OpenAPI 3.1 specifications
- **Interactive Documentation**: Live API documentation with testing capabilities
- **Code Examples**: Multi-language code examples and SDK documentation
- **Client Generation**: Automatic client library generation (Python, TypeScript)
- **Multi-Format Output**: HTML, PDF, Markdown documentation formats

### 🛡️ Quality Assurance
- **Service Validation**: Comprehensive service health and functionality validation
- **Contract Compliance**: Ensures all APIs follow OpenAPI standards
- **Mock Service Generation**: Isolated testing with generated mock services
- **Regression Testing**: Automated regression testing for all changes
- **Security Testing**: Authentication, authorization, and security validation

## Architecture

```
automation/
├── integration/                 # Integration testing framework
│   ├── test_orchestrator.py    # Central test orchestration
│   ├── service_validator.py    # Service validation framework
│   ├── api_contract_tester.py  # API contract testing
│   ├── integration_reporter.py # Test reporting
│   ├── api_endpoints.py        # FastAPI integration endpoints
│   └── scenarios/              # Test scenarios
│       ├── multi_agent_scenarios.py
│       ├── workflow_scenarios.py
│       └── failure_scenarios.py
├── contracts/                  # Contract validation
│   ├── contract_validator.py  # Contract validation engine
│   ├── schema_checker.py      # Schema compatibility
│   ├── compatibility_tester.py # Version compatibility
│   └── generators/             # Code generators
│       ├── openapi_generator.py
│       ├── test_generator.py
│       └── mock_generator.py
└── documentation/              # Documentation generation
    ├── doc_generator.py        # Main documentation generator
    ├── api_documenter.py       # API-specific documentation
    ├── example_generator.py    # Code example generation
    ├── doc_publisher.py        # Documentation publishing
    └── templates/              # Documentation templates
```

## Quick Start

### 1. Integration Testing

```python
from automation.integration.test_orchestrator import create_integration_orchestrator

# Create orchestrator
orchestrator = create_integration_orchestrator(
    base_url="http://localhost:8000",
    api_key="your-api-key"
)

# Run full integration tests
results = await orchestrator.run_full_integration_tests()
print(f"Success rate: {results['summary']['overall_success_rate']:.2%}")
```

### 2. API Contract Validation

```python
from automation.contracts.contract_validator import ContractValidator

# Create validator
validator = ContractValidator()

# Validate contract
result = await validator.validate_contract("openapi.json")
print(f"Valid: {result.is_valid}, Issues: {len(result.issues)}")
```

### 3. Documentation Generation

```python
from automation.documentation.doc_generator import create_documentation_generator

# Create generator
generator = create_documentation_generator(
    source_paths=["backend/"],
    output_dir="docs/api"
)

# Generate documentation
docs = await generator.generate_full_documentation()
print(f"Documentation generated: {docs}")
```

### 4. Multi-Agent Scenario Testing

```python
from automation.integration.scenarios.multi_agent_scenarios import MultiAgentScenarios

# Create scenario tester
scenarios = MultiAgentScenarios({"base_url": "http://localhost:8000"})

# Run parallel task processing scenario
result = await scenarios.run_scenario("parallel_task_processing")
print(f"Scenario success: {result.success_criteria_met}")
```

### 5. Failure Scenario Testing

```python
from automation.integration.scenarios.failure_scenarios import FailureScenarios

# Create failure tester
failure_scenarios = FailureScenarios({"base_url": "http://localhost:8000"})

# Test service outage recovery
result = await failure_scenarios.run_failure_scenario("orchestrator_service_outage")
print(f"Recovery successful: {result['recovery_successful']}")
```

## API Integration

Add the integration testing endpoints to your FastAPI application:

```python
from fastapi import FastAPI
from automation.integration.api_endpoints import router as integration_router

app = FastAPI()
app.include_router(integration_router)
```

### Available Endpoints

- `GET /api/integration/health` - Service health check
- `GET /api/integration/status` - Current testing status
- `POST /api/integration/execute` - Execute integration tests
- `POST /api/integration/contracts/validate` - Validate API contracts
- `POST /api/integration/scenarios/execute` - Execute test scenarios
- `GET /api/integration/reports/generate` - Generate test reports
- `GET /api/integration/metrics` - Get testing metrics

## Test Scenarios

### Multi-Agent Scenarios
1. **Parallel Task Processing** - Tests parallel task distribution and processing
2. **Sequential Workflow Coordination** - Tests sequential agent handoffs
3. **Resource Contention** - Tests system behavior under resource pressure

### Workflow Scenarios
1. **Linear Data Processing** - Simple linear workflow validation
2. **Conditional Approval** - Branching workflow with conditions
3. **Parallel Data Pipeline** - Parallel processing workflow
4. **Error Recovery** - Error handling and recovery mechanisms

### Failure Scenarios
1. **Service Outage** - Complete service failure and recovery
2. **Network Timeout** - Network connectivity issues
3. **Database Connection Loss** - Database failure handling
4. **Memory Exhaustion** - Resource exhaustion scenarios
5. **Authentication Failure** - Auth service failure handling
6. **Cascading Failure** - Multi-service failure propagation

## Configuration

### Integration Test Configuration

```python
config = IntegrationTestConfig(
    base_url="http://localhost:8000",
    api_key="your-api-key",
    timeout=300,
    max_retries=3,
    parallel_workers=4,
    enable_performance_tracking=True,
    enable_contract_validation=True,
    enable_failure_scenarios=True
)
```

### Contract Validation Configuration

```python
config = {
    "strict_mode": False,
    "allow_deprecated": True,
    "max_path_depth": 10,
    "validation_rules": {
        "enforce_version": True,
        "require_description": True,
        "check_response_schemas": True
    }
}
```

### Documentation Configuration

```python
config = DocumentationConfig(
    title="Nova Forge API",
    version="1.0.0",
    include_examples=True,
    include_schemas=True,
    generate_postman=True,
    formats=["html", "markdown", "pdf"]
)
```

## Advanced Features

### Custom Test Cases

```python
from automation.integration.test_orchestrator import TestCase, TestCategory

# Create custom test case
test_case = TestCase(
    id="custom_test",
    name="Custom API Test",
    category=TestCategory.INTEGRATION,
    description="Custom integration test",
    endpoint="/api/custom",
    method="POST",
    payload={"test": "data"},
    expected_status=201
)
```

### Custom Validation Rules

```python
def custom_validator(contract_data):
    """Custom validation function."""
    if "custom_field" not in contract_data:
        return ValidationIssue(
            severity=ValidationSeverity.ERROR,
            rule="custom_field_required",
            message="Custom field is required"
        )
    return None

validator.add_custom_validator("custom_rule", custom_validator)
```

### Performance Monitoring

```python
# Performance test configuration
performance_test = TestCase(
    id="performance_test",
    name="API Performance Test",
    category=TestCategory.PERFORMANCE,
    endpoint="/api/endpoint",
    metadata={
        "iterations": 100,
        "concurrent_requests": 10,
        "max_response_time": 1.0,
        "max_error_rate": 0.01
    }
)
```

## Reporting

### Test Reports
- **Comprehensive Coverage**: All tests, scenarios, and validations
- **Performance Metrics**: Response times, throughput, error rates
- **Trend Analysis**: Historical performance tracking
- **Interactive Dashboards**: Real-time test monitoring

### Documentation Reports
- **API Coverage**: Complete API documentation coverage
- **Schema Validation**: Schema completeness and accuracy
- **Example Quality**: Code example validation and testing
- **Multi-Format Output**: HTML, PDF, Markdown reports

## Best Practices

### Test Organization
1. **Logical Grouping**: Group related tests into suites
2. **Dependency Management**: Use test dependencies appropriately
3. **Parallel Execution**: Enable parallel execution for performance
4. **Resource Cleanup**: Always clean up test resources

### Contract Validation
1. **Regular Validation**: Run contract validation on every API change
2. **Backward Compatibility**: Check compatibility with previous versions
3. **Schema Evolution**: Plan schema changes carefully
4. **Documentation Sync**: Keep documentation synchronized with contracts

### Scenario Testing
1. **Real-World Scenarios**: Test realistic user workflows
2. **Edge Cases**: Include edge case and error scenarios
3. **Load Testing**: Test under realistic load conditions
4. **Recovery Testing**: Validate failure recovery mechanisms

## Monitoring & Alerts

### Key Metrics
- **Test Success Rate**: Overall test pass/fail rate
- **Performance Trends**: API response time trends
- **Contract Compliance**: API contract adherence rate
- **Documentation Coverage**: API documentation completeness

### Alerting
- **Test Failures**: Immediate alerts on test failures
- **Performance Degradation**: Alerts on performance regression
- **Contract Violations**: Alerts on contract compliance issues
- **Service Health**: Alerts on service availability issues

## Integration with CI/CD

### GitHub Actions Example

```yaml
name: Integration Tests
on: [push, pull_request]

jobs:
  integration-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Setup Python
        uses: actions/setup-python@v2
        with:
          python-version: 3.11
      - name: Install dependencies
        run: pip install -r requirements.txt
      - name: Run integration tests
        run: python -m automation.integration.test_orchestrator
      - name: Validate contracts
        run: python -m automation.contracts.contract_validator
      - name: Generate documentation
        run: python -m automation.documentation.doc_generator
```

## Troubleshooting

### Common Issues

1. **Connection Timeouts**
   - Check service availability
   - Increase timeout values
   - Verify network connectivity

2. **Contract Validation Failures**
   - Check OpenAPI specification format
   - Validate schema definitions
   - Review breaking changes

3. **Test Execution Failures**
   - Check service dependencies
   - Verify test data setup
   - Review error logs

### Debug Mode

Enable debug logging for detailed troubleshooting:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Contributing

1. **Test Coverage**: Ensure new features have comprehensive tests
2. **Documentation**: Update documentation for API changes
3. **Contract Validation**: Validate contracts before committing
4. **Performance Testing**: Include performance tests for new features

## License

This integration testing and documentation system is part of Nova Forge and follows the same licensing terms.

---

For more information, see the individual module documentation or contact the Nova Forge team.