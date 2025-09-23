# Nova Forge Advanced Test Automation Framework

A comprehensive test automation framework designed for Nova Forge Phase 3, providing AI-driven test generation, intelligent test selection, advanced analytics, and automated quality assurance.

## Overview

The Nova Forge Test Automation Framework is built to address the critical quality assurance needs of a complex multi-agent orchestration system. It provides:

- **Advanced Test Management**: Comprehensive test case lifecycle management with metadata, categorization, and dependency tracking
- **AI-Driven Test Generation**: Intelligent test case generation based on code analysis and patterns
- **Smart Test Selection**: Intelligent test selection based on code changes, risk analysis, and execution optimization
- **Flakiness Detection**: Advanced algorithms to detect and mitigate test flakiness
- **Execution Orchestration**: Parallel and adaptive test execution with comprehensive monitoring
- **Analytics & Reporting**: Real-time analytics, trend analysis, and automated reporting

## Architecture

```
tests/framework/
├── core.py              # Core framework components (TestCase, TestSuite, TestManager)
├── generators.py        # AI-driven test generation and data factories
├── selectors.py         # Intelligent test selection and optimization
├── analytics.py         # Test execution analytics and flakiness detection
├── orchestration.py     # Test execution orchestration and management
├── conftest.py          # Pytest integration and fixtures
└── README.md           # This documentation
```

## Quick Start

### Basic Usage

```python
from tests.framework import TestFramework, test_case, TestType, TestPriority

# Initialize the framework
framework = TestFramework()

# Register a test using the decorator
@test_case(
    test_type=TestType.UNIT,
    priority=TestPriority.HIGH,
    tags={"api", "authentication"},
    estimated_duration=2.0
)
def test_user_authentication():
    """Test user authentication functionality."""
    # Test implementation
    pass

# Register the test with the framework
framework.register_test(test_user_authentication, test_user_authentication._test_metadata)
```

### Advanced Orchestration

```python
from tests.framework import TestOrchestrator, ExecutionConfig, SelectionCriteria, SelectionStrategy

# Configure execution
config = ExecutionConfig(
    mode=ExecutionMode.ADAPTIVE,
    max_workers=8,
    timeout=300.0,
    generate_reports=True
)

# Create orchestrator
orchestrator = TestOrchestrator(config)

# Define selection criteria
criteria = SelectionCriteria(
    strategy=SelectionStrategy.SMART_SELECTION,
    max_execution_time=600.0,
    include_types={TestType.UNIT, TestType.INTEGRATION}
)

# Execute tests
results = await orchestrator.execute_test_suite(
    suite_name="api_tests",
    selection_criteria=criteria
)
```

## Core Components

### Test Case Management

The framework provides comprehensive test case management with rich metadata:

```python
from tests.framework.core import TestMetadata, TestType, TestPriority

metadata = TestMetadata(
    test_id="test.api.user_creation",
    name="test_user_creation",
    description="Test user creation endpoint with validation",
    test_type=TestType.API,
    priority=TestPriority.CRITICAL,
    tags={"api", "user_management", "validation"},
    requirements=["database", "auth_service"],
    capabilities=["http_client", "database_access"],
    dependencies=["test.setup.database"],
    estimated_duration=5.0,
    author="qa_team",
    version="1.0.0"
)
```

### AI-Driven Test Generation

Generate tests automatically from code analysis:

```python
from tests.framework.generators import AITestGenerator, CodeAnalyzer

# Analyze code for test opportunities
analyzer = CodeAnalyzer()
analysis = analyzer.analyze_file(Path("src/api/users.py"))

# Generate tests
generator = AITestGenerator()
generated_tests = generator.generate_unit_tests(analysis['functions'][0])

# Generate API tests
api_tests = generator.generate_api_tests({
    'path': '/api/users',
    'methods': ['GET', 'POST', 'PUT', 'DELETE']
})
```

### Test Data Generation

Create realistic test data with the built-in factory:

```python
from tests.framework.generators import TestDataFactory, FieldSpec, DataType

factory = TestDataFactory(seed=42)

# Generate structured data
task_data = factory.generate_task_data(count=10)
agent_data = factory.generate_agent_data(count=5)

# Generate custom data schemas
schema = TestDataSchema(
    name="user",
    fields=[
        FieldSpec("email", DataType.EMAIL, required=True),
        FieldSpec("age", DataType.INTEGER, min_value=18, max_value=100),
        FieldSpec("preferences", DataType.JSON, nullable=True)
    ]
)
users = factory.generate_batch(schema, count=20)
```

### Intelligent Test Selection

Select optimal tests based on various criteria:

```python
from tests.framework.selectors import IntelligentTestSelector, SelectionCriteria

selector = IntelligentTestSelector()

# Select tests affected by code changes
criteria = SelectionCriteria(
    strategy=SelectionStrategy.CHANGED_FILES,
    changed_files={"src/api/users.py", "src/models/user.py"}
)
selected_tests = selector.select_tests(all_tests, criteria)

# Smart selection with time constraints
criteria = SelectionCriteria(
    strategy=SelectionStrategy.SMART_SELECTION,
    max_execution_time=300.0,
    include_priorities={TestPriority.CRITICAL, TestPriority.HIGH}
)
optimized_tests = selector.select_tests(all_tests, criteria)
```

### Flakiness Detection

Automatically detect and analyze flaky tests:

```python
from tests.framework.analytics import FlakeDetector

detector = FlakeDetector()
flake_analysis = detector.analyze_test_flakiness("test.api.user_creation", historical_results)

if flake_analysis.flake_score > 0.3:
    print(f"Test is flaky (score: {flake_analysis.flake_score:.2f})")
    print("Recommendations:", flake_analysis.recommended_actions)
```

### Test Analytics

Comprehensive analytics and reporting:

```python
from tests.framework.analytics import TestAnalytics

analytics = TestAnalytics()
analysis = analytics.analyze_execution_results(test_results)

# Check for performance trends
for trend in analysis['performance_analysis']['duration_trends']:
    if trend.direction == TrendDirection.DEGRADING:
        print(f"Performance degradation detected in {trend.metric_name}")

# Generate dashboard data
dashboard_data = analytics.generate_dashboard_data(test_results)
```

## Advanced Features

### Parallel Test Execution

The framework supports multiple execution modes:

- **Sequential**: Tests run one after another (reliable, slower)
- **Parallel**: Tests run concurrently (faster, requires parallel-safe tests)
- **Adaptive**: Intelligent mix of sequential and parallel based on test characteristics
- **Distributed**: Tests distributed across multiple workers (future enhancement)

### Test Retry and Failure Handling

Configurable failure handling strategies:

```python
config = ExecutionConfig(
    failure_strategy=FailureStrategy.RETRY,
    retry_count=3,
    retry_delay=2.0,
    timeout=60.0
)
```

### Real-time Monitoring

Monitor test execution in real-time:

- Execution progress tracking
- Resource usage monitoring
- Performance metrics collection
- Alert generation for anomalies

### Integration with Existing Infrastructure

The framework integrates seamlessly with Nova Forge's existing test infrastructure:

- **Pytest Integration**: Full compatibility with existing pytest tests
- **Docker Support**: Works with existing docker-compose.test.yml
- **CI/CD Integration**: Designed for GitHub Actions and other CI systems
- **Database Testing**: Supports TestContainers for database integration tests

## Configuration

### Framework Configuration

```python
config = {
    'results_dir': 'test_results',
    'enable_analytics': True,
    'enable_monitoring': True,
    'parallel_execution': True,
    'max_workers': 8,
    'default_timeout': 300.0
}

framework = TestFramework(config)
```

### Execution Configuration

```python
execution_config = ExecutionConfig(
    mode=ExecutionMode.ADAPTIVE,
    max_workers=8,
    timeout=300.0,
    failure_strategy=FailureStrategy.CONTINUE,
    retry_count=2,
    collect_artifacts=True,
    generate_reports=True
)
```

## Integration Examples

### With Existing Pytest Tests

```python
# Add framework decorators to existing tests
@test_case(
    test_type=TestType.INTEGRATION,
    priority=TestPriority.HIGH,
    tags={"database", "api"},
    estimated_duration=10.0
)
@pytest.mark.asyncio
async def test_database_operations(client, postgres_container):
    """Existing pytest test with framework metadata."""
    # Existing test implementation
    pass
```

### With FastAPI Applications

```python
# Generate API tests from FastAPI routes
from fastapi import FastAPI
from tests.framework.generators import AITestGenerator

app = FastAPI()

@app.post("/users/")
async def create_user(user: UserCreate):
    # Implementation
    pass

# Generate tests for all routes
generator = AITestGenerator()
api_tests = generator.analyze_fastapi_app(app)
```

### With Database Operations

```python
# Use test data factory for database tests
@test_case(test_type=TestType.INTEGRATION, capabilities=["database"])
async def test_user_crud_operations(test_data_factory, database_session):
    # Generate test users
    users = test_data_factory.generate_batch(user_schema, count=5)

    # Test CRUD operations
    for user_data in users:
        user = await create_user(database_session, user_data)
        assert user.email == user_data['email']
```

## Performance Optimization

### Test Selection Optimization

The framework automatically optimizes test selection:

1. **Code Change Analysis**: Only run tests affected by code changes
2. **Risk-Based Selection**: Prioritize tests based on failure risk
3. **Time-Based Optimization**: Fit maximum tests within time constraints
4. **Dependency Resolution**: Respect test dependencies and ordering

### Execution Optimization

- **Intelligent Parallelization**: Group tests optimally for parallel execution
- **Resource Management**: Monitor and manage system resources
- **Caching**: Cache test results and analysis data
- **Early Termination**: Stop execution early when appropriate

## Reporting and Analytics

### Automated Reports

The framework generates comprehensive reports:

- **JSON Reports**: Machine-readable test results and analysis
- **HTML Reports**: Human-readable test execution summaries
- **Performance Reports**: Detailed performance analysis and trends
- **Flakiness Reports**: Analysis of test stability and recommendations

### Dashboard Integration

Real-time dashboard data for monitoring:

```python
dashboard_data = analytics.generate_dashboard_data(results)
# Includes:
# - Summary metrics
# - Time series charts
# - Performance trends
# - Flakiness heatmaps
# - Alert notifications
```

### Trend Analysis

Automatic trend detection and forecasting:

- Performance regression detection
- Flakiness trend analysis
- Success rate monitoring
- Duration trend analysis

## Best Practices

### Test Design

1. **Use Rich Metadata**: Provide comprehensive test metadata for better selection and analysis
2. **Tag Appropriately**: Use consistent tagging for effective filtering
3. **Estimate Duration**: Accurate duration estimates improve execution planning
4. **Document Dependencies**: Clear dependency specification prevents execution issues

### Framework Usage

1. **Start Small**: Begin with unit tests, gradually add integration tests
2. **Monitor Performance**: Regularly review analytics and performance trends
3. **Address Flakiness**: Actively monitor and fix flaky tests
4. **Optimize Selection**: Use intelligent selection for faster feedback

### CI/CD Integration

1. **Use Adaptive Execution**: Let the framework choose optimal execution strategy
2. **Set Time Limits**: Configure appropriate timeouts for CI environments
3. **Generate Artifacts**: Collect reports and artifacts for debugging
4. **Monitor Trends**: Track performance and stability trends over time

## Troubleshooting

### Common Issues

1. **Test Discovery Problems**: Ensure tests follow naming conventions and have proper metadata
2. **Parallel Execution Failures**: Check for test isolation and shared resource conflicts
3. **Performance Issues**: Monitor resource usage and adjust worker counts
4. **Flaky Tests**: Use the flakiness detector to identify and resolve stability issues

### Debug Mode

Enable detailed logging for troubleshooting:

```python
import logging
logging.basicConfig(level=logging.DEBUG)

# Or use framework logging
orchestrator.logger.setLevel(logging.DEBUG)
```

### Health Checks

Run framework health checks:

```python
health_status = await orchestrator.run_health_check()
print(f"Framework status: {health_status['status']}")
```

## Extending the Framework

### Custom Test Generators

Create custom test generators for specific patterns:

```python
class CustomTestGenerator(AITestGenerator):
    def generate_custom_tests(self, spec):
        # Custom generation logic
        return generated_tests
```

### Custom Analytics

Extend analytics with domain-specific metrics:

```python
class CustomAnalytics(TestAnalytics):
    def analyze_custom_metrics(self, results):
        # Custom analysis logic
        return analysis
```

### Custom Selectors

Implement custom test selection strategies:

```python
class CustomSelector(IntelligentTestSelector):
    def custom_selection_strategy(self, test_cases, criteria):
        # Custom selection logic
        return selected_tests
```

## Migration Guide

### From Existing Pytest Tests

1. **Add Framework Decorators**: Add `@test_case` decorators to existing tests
2. **Configure Integration**: Set up pytest integration in conftest.py
3. **Gradual Adoption**: Start with metadata, then add analytics and selection
4. **Optimize Execution**: Move to orchestrated execution when ready

### Performance Migration

1. **Baseline Current Performance**: Measure existing test execution times
2. **Implement Gradually**: Start with intelligent selection, then parallel execution
3. **Monitor Improvements**: Track performance gains and stability
4. **Optimize Continuously**: Use analytics to identify further optimizations

## Support and Maintenance

### Monitoring

The framework includes built-in monitoring for:

- Test execution performance
- Framework component health
- Resource usage patterns
- Error rates and trends

### Maintenance Tasks

Regular maintenance includes:

- Updating performance baselines
- Reviewing and addressing flaky tests
- Optimizing test selection algorithms
- Updating test generation patterns

### Version Compatibility

The framework is designed to be:

- **Backward Compatible**: Existing tests continue to work
- **Forward Compatible**: Easy to upgrade as framework evolves
- **Pytest Compatible**: Full integration with pytest ecosystem
- **CI/CD Compatible**: Works with existing deployment pipelines

## Contributing

When contributing to the framework:

1. **Follow Patterns**: Use established patterns for consistency
2. **Add Tests**: Include comprehensive tests for new functionality
3. **Update Documentation**: Keep documentation current
4. **Consider Performance**: Optimize for both speed and reliability

## License

This framework is part of the Nova Forge project and follows the same licensing terms.