# Nova Forge Performance Testing Suite

Comprehensive performance testing framework for Nova Forge with realistic load patterns, benchmarking, and automated reporting.

## Overview

This performance testing suite provides:

- **Load Testing**: Realistic multi-agent scenarios with 1-50 concurrent agents
- **Benchmarking**: Latency, throughput, and resource usage measurements with baseline comparisons
- **Stress Testing**: Workflow stress testing with gradual load increases
- **Monitoring**: Real-time resource monitoring during tests
- **Reporting**: Automated performance reporting with trend analysis
- **CI/CD Integration**: Continuous performance validation

## Quick Start

### Prerequisites

```bash
# Install dependencies
pip install -r backend/forge_orchestrator/requirements.txt
pip install pytest-benchmark locust matplotlib seaborn pandas scikit-learn

# Start Nova Forge service
cd backend/forge_orchestrator
python -m uvicorn demo_workflow_engine:app --host 0.0.0.0 --port 8100
```

### Running Tests

```bash
# Run all performance tests
python scripts/run_performance_tests.py --suite standard

# Run specific test types
python scripts/run_performance_tests.py --tests latency throughput

# Run quick tests for development
python scripts/run_performance_tests.py --suite quick

# Run comprehensive tests for CI/CD
python scripts/run_performance_tests.py --suite comprehensive
```

### Using Pytest

```bash
# Run latency benchmarks
python -m pytest tests/performance/benchmarks/latency_benchmark.py -v

# Run load tests
python -m pytest tests/performance/load_tests/ -v

# Run with custom markers
python -m pytest tests/performance/ -m "not slow" -v

# Generate HTML reports
python -m pytest tests/performance/ --html=performance_report.html
```

## Test Structure

```
tests/performance/
├── load_tests/
│   ├── api_load_test.py          # API load testing with realistic patterns
│   ├── agent_concurrency_test.py # Multi-agent concurrency testing
│   └── workflow_stress_test.py   # Workflow stress testing
├── benchmarks/
│   ├── latency_benchmark.py      # Latency benchmarking with baselines
│   ├── throughput_benchmark.py   # Throughput benchmarking
│   └── resource_usage_benchmark.py # Resource usage monitoring
├── reports/
│   ├── performance_report.py     # Comprehensive reporting
│   └── trend_analysis.py         # Trend analysis and forecasting
├── conftest.py                   # Pytest configuration
├── __init__.py                   # Package initialization
└── README.md                     # This file
```

## Test Scenarios

### Load Testing

#### API Load Tests (`api_load_test.py`)
- **Light Load**: 1-10 concurrent agents, 5-minute duration
- **Medium Load**: 10-25 concurrent agents, 10-minute duration
- **Heavy Load**: 25-50 concurrent agents, 15-minute duration
- **Spike Test**: Sudden load increases to test resilience
- **Endurance Test**: Extended 1-hour test for stability

#### Agent Concurrency Tests (`agent_concurrency_test.py`)
- **Independent Processing**: Agents working independently
- **Collaborative Workflow**: Hierarchical agent coordination
- **Parallel Execution**: Synchronized parallel processing
- **Sequential Pipeline**: Agent processing pipeline
- **High Concurrency Stress**: Maximum concurrent agents

#### Workflow Stress Tests (`workflow_stress_test.py`)
- **Gradual Stress**: Linear load increase over time
- **Spike Stress**: Sudden load spikes
- **Endurance Stress**: Extended stress testing
- **Complex Workflows**: Multi-step workflow stress testing

### Benchmarking

#### Latency Benchmarks (`latency_benchmark.py`)
- Health check endpoint latency
- Task creation latency
- Workflow creation latency
- Agent connection latency
- Database query latency
- System metrics retrieval latency

#### Throughput Benchmarks (`throughput_benchmark.py`)
- Health check throughput
- Task listing throughput
- Task creation throughput
- Metrics endpoint throughput
- Mixed workload throughput

#### Resource Usage Benchmarks (`resource_usage_benchmark.py`)
- Idle resource usage baseline
- CPU-intensive workload monitoring
- Memory-intensive workload monitoring
- I/O-intensive workload monitoring

## Configuration

### Environment Variables

```bash
# Service configuration
export NOVA_FORGE_URL="http://localhost:8100"

# Test duration overrides
export TEST_DURATION_MINUTES="10"

# Performance thresholds
export PERFORMANCE_THRESHOLD_P95_MS="2000"
export PERFORMANCE_THRESHOLD_RPS="50"
export PERFORMANCE_THRESHOLD_ERROR_RATE="0.05"
export PERFORMANCE_THRESHOLD_CPU="80"
export PERFORMANCE_THRESHOLD_MEMORY="75"
```

### Test Suites

#### Quick Suite (Development)
- Duration: ~5 minutes
- Tests: Basic latency and throughput
- Use: Development and quick validation

#### Standard Suite (CI/CD)
- Duration: ~15 minutes
- Tests: Load testing, benchmarks, basic stress tests
- Use: Pull request validation

#### Comprehensive Suite (Nightly)
- Duration: ~45 minutes
- Tests: All tests including endurance and heavy load
- Use: Nightly builds and release validation

## Performance Thresholds

### Default Thresholds

| Metric | Threshold | Description |
|--------|-----------|-------------|
| P95 Latency | 2000ms | 95th percentile response time |
| P99 Latency | 5000ms | 99th percentile response time |
| Throughput | 50 RPS | Minimum requests per second |
| Error Rate | 5% | Maximum error rate |
| CPU Usage | 80% | Maximum CPU utilization |
| Memory Usage | 75% | Maximum memory utilization |

### Customizing Thresholds

```python
# In test code
performance_thresholds = {
    "latency_p95_ms": 1500.0,
    "throughput_rps": 100.0,
    "error_rate": 0.02,
}

# Assert thresholds
assert_performance_thresholds(result, performance_thresholds)
```

## Reporting

### Automated Reports

Performance tests automatically generate:

- **HTML Reports**: Comprehensive test results with charts
- **JSON Data**: Raw performance data for analysis
- **Trend Analysis**: Historical performance trends
- **Dashboard**: Real-time performance dashboard
- **Alerts**: Threshold violation notifications

### Report Locations

```
performance_results/
├── reports/
│   ├── performance_report_<id>.json
│   ├── performance_dashboard.html
│   └── charts_<id>/
├── data/
│   └── performance_history.json
├── latency_baselines.json
├── throughput_baselines.json
└── resource_baselines.json
```

### Generating Custom Reports

```python
from tests.performance.reports.performance_report import PerformanceReporter

reporter = PerformanceReporter()
report = reporter.generate_comprehensive_report(
    latency_results=latency_results,
    throughput_results=throughput_results,
    load_test_results=load_test_results
)
```

## Trend Analysis

### Features

- **Statistical Trend Detection**: Linear regression analysis
- **Anomaly Detection**: Statistical and ML-based outlier detection
- **Performance Forecasting**: Time series forecasting
- **Pattern Recognition**: Recurring pattern detection
- **Correlation Analysis**: Metric correlation identification

### Usage

```python
from tests.performance.reports.trend_analysis import TrendAnalyzer

analyzer = TrendAnalyzer()
result = analyzer.analyze_trends()

print(f"Trends detected: {len(result.trends)}")
print(f"Anomalies found: {len(result.anomalies)}")
print(f"Forecasts generated: {len(result.forecasts)}")
```

## CI/CD Integration

### GitHub Actions

The performance testing suite includes GitHub Actions workflows:

- **On Pull Request**: Quick performance validation
- **On Push to Main**: Standard performance testing
- **Nightly**: Comprehensive performance testing
- **Manual Trigger**: Custom test suite selection

### Workflow Features

- Matrix testing across different test types
- Performance threshold validation
- Automatic artifact collection
- Regression detection
- PR comments with results
- Failure notifications

### Local CI Testing

```bash
# Simulate CI environment
export GITHUB_ACTIONS="true"
export PERFORMANCE_THRESHOLD_P95_MS="2000"

# Run CI-style tests
python scripts/run_performance_tests.py --suite standard --skip-health-check
```

## Best Practices

### Test Design

1. **Realistic Scenarios**: Use actual API endpoints and workflows
2. **Gradual Load**: Implement proper ramp-up and ramp-down phases
3. **Resource Monitoring**: Monitor system resources during tests
4. **Baseline Comparison**: Establish and maintain performance baselines
5. **Threshold Validation**: Set appropriate performance thresholds

### Test Execution

1. **System Preparation**: Ensure clean system state before testing
2. **Service Health**: Verify service health before test execution
3. **Resource Availability**: Check available system resources
4. **Test Isolation**: Run tests in isolated environments
5. **Data Cleanup**: Clean up test data after execution

### Performance Analysis

1. **Trend Monitoring**: Regularly analyze performance trends
2. **Anomaly Investigation**: Investigate performance anomalies
3. **Threshold Tuning**: Adjust thresholds based on system evolution
4. **Regression Detection**: Implement automated regression detection
5. **Continuous Improvement**: Use results for system optimization

## Troubleshooting

### Common Issues

#### Service Not Available
```bash
# Check service status
curl http://localhost:8100/health

# Start service
cd backend/forge_orchestrator
python -m uvicorn demo_workflow_engine:app --host 0.0.0.0 --port 8100
```

#### High System Load
```bash
# Check system resources
htop
iostat -x 1
sar -r 1

# Reduce test load
python scripts/run_performance_tests.py --suite quick
```

#### Test Failures
```bash
# Run with verbose output
python -m pytest tests/performance/ -v -s

# Check logs
tail -f performance_tests.log

# Run single test
python -m pytest tests/performance/benchmarks/latency_benchmark.py::test_latency_benchmark_health_check -v
```

### Performance Issues

#### High Latency
- Check network connectivity
- Verify service performance
- Monitor database performance
- Check for resource contention

#### Low Throughput
- Increase concurrent connections
- Optimize service configuration
- Check for bottlenecks
- Monitor resource utilization

#### Resource Usage
- Monitor CPU and memory usage
- Check for memory leaks
- Optimize resource-intensive operations
- Scale resources if needed

## Contributing

### Adding New Tests

1. **Create Test File**: Add new test file in appropriate directory
2. **Follow Patterns**: Use existing test patterns and fixtures
3. **Add Documentation**: Document test purpose and configuration
4. **Update CI**: Add test to CI/CD workflows if needed

### Extending Reports

1. **Custom Metrics**: Add new performance metrics
2. **Visualization**: Create custom charts and graphs
3. **Analysis**: Implement new analysis algorithms
4. **Export Formats**: Add new export formats

### Performance Optimization

1. **Profile Tests**: Profile test execution performance
2. **Optimize Queries**: Optimize database and API queries
3. **Resource Efficiency**: Improve resource utilization
4. **Parallel Execution**: Implement parallel test execution

## Support

For questions and support:

- **Documentation**: Check this README and inline documentation
- **Issues**: Create GitHub issues for bugs and feature requests
- **Logs**: Check performance test logs for debugging
- **Monitoring**: Use performance dashboard for real-time monitoring

## Changelog

### Version 1.0.0 (Current)
- Initial release with comprehensive performance testing suite
- Load testing with realistic multi-agent scenarios
- Benchmarking with baseline comparisons
- Stress testing with gradual load increases
- Automated reporting and trend analysis
- CI/CD integration with GitHub Actions