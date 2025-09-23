# Nova Forge Testing Infrastructure

## Overview

The Nova Forge Testing Infrastructure provides a comprehensive, scalable, and automated testing environment for Phase 3 Quality & Guardrails implementation. This infrastructure supports parallel test execution, dynamic environment provisioning, intelligent resource management, and advanced analytics.

## Architecture

### Core Components

1. **Test Executor** - Orchestrates and executes tests with parallel processing capabilities
2. **Test Environment Manager** - Provisions and manages isolated test environments
3. **Environment Monitor** - Real-time monitoring and health checking
4. **Usage Analytics** - Advanced analytics for optimization and forecasting
5. **CI/CD Integration** - Enhanced pipeline with intelligent quality gates

### Infrastructure Stack

```
┌─────────────────────────────────────────────────────────────┐
│                    CI/CD Pipeline Layer                     │
├─────────────────────────────────────────────────────────────┤
│  GitHub Actions │ Advanced Testing │ Metrics Collection     │
│  Enhanced CI    │ Parallel Exec    │ Quality Gates         │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│                    Application Layer                        │
├─────────────────────────────────────────────────────────────┤
│  Test Executor  │ Env Manager     │ Monitor    │ Analytics  │
│  FastAPI        │ FastAPI         │ Python     │ ML/Stats   │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│                    Orchestration Layer                      │
├─────────────────────────────────────────────────────────────┤
│  Kubernetes     │ Helm Charts     │ ArgoCD     │ Operators  │
│  Auto-scaling   │ Config Mgmt     │ GitOps     │ CRDs       │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│                    Infrastructure Layer                     │
├─────────────────────────────────────────────────────────────┤
│  Docker         │ Networking      │ Storage    │ Security   │
│  Registry       │ Policies        │ PVCs       │ RBAC       │
└─────────────────────────────────────────────────────────────┘
```

## Features

### Test Execution Infrastructure

- **Parallel Test Execution**: Execute tests in parallel across multiple workers
- **Dynamic Scaling**: Auto-scale based on test queue length and resource utilization
- **Isolation**: Network and resource isolation between test environments
- **Resource Management**: Intelligent resource allocation and optimization
- **Failure Handling**: Automatic retry, circuit breakers, and graceful degradation

### Environment Management

- **Dynamic Provisioning**: Create test environments on-demand
- **Template-Based**: Predefined templates for different test scenarios
- **Lifecycle Management**: Automatic cleanup and resource recycling
- **Health Monitoring**: Real-time health checks and status reporting
- **Cost Optimization**: Resource usage analytics and optimization recommendations

### CI/CD Integration

- **Advanced Testing Pipeline**: Multi-stage testing with intelligent routing
- **Quality Gates**: AI-powered quality assessment and gate evaluation
- **Metrics Collection**: Comprehensive test metrics and reporting
- **Parallel Execution**: Matrix-based parallel test execution strategies
- **Failure Analysis**: Automated failure analysis and notification

### Monitoring & Analytics

- **Real-time Monitoring**: Continuous health and performance monitoring
- **Usage Analytics**: Advanced analytics for pattern recognition and optimization
- **Predictive Forecasting**: ML-based usage forecasting and capacity planning
- **Cost Analysis**: Detailed cost tracking and optimization recommendations
- **Alerting**: Intelligent alerting with multiple notification channels

## Quick Start

### Prerequisites

- Kubernetes cluster (v1.24+)
- Helm 3.8+
- Redis 6.0+
- PostgreSQL 13+
- Prometheus/Grafana (optional, for monitoring)

### Installation

1. **Deploy Base Infrastructure**

```bash
# Create namespace
kubectl apply -f kubernetes/test-environment-namespace.yaml

# Deploy storage
kubectl apply -f kubernetes/test-storage-pvc.yaml

# Deploy test infrastructure
helm install test-infrastructure helm/test-infrastructure \
  --namespace nova-forge-testing \
  --create-namespace \
  --values helm/test-infrastructure/values.yaml
```

2. **Set up CI/CD Integration**

```bash
# Copy GitHub Actions workflows
cp .github/workflows/advanced-testing.yml /path/to/your/repo/.github/workflows/
cp .github/workflows/test-metrics-collection.yml /path/to/your/repo/.github/workflows/
cp .github/workflows/enhanced-ci.yml /path/to/your/repo/.github/workflows/

# Configure secrets (see Configuration section)
```

3. **Deploy Monitoring (Optional)**

```bash
# Apply monitoring configuration
kubectl apply -f kubernetes/monitoring/
```

### Automated Setup

Use the Ansible playbooks for automated deployment:

```bash
# Setup everything
ansible-playbook ansible/test-setup.yml

# Cleanup when needed
ansible-playbook ansible/test-cleanup.yml -e cleanup_mode=selective
```

## Configuration

### Helm Values

Key configuration options in `helm/test-infrastructure/values.yaml`:

```yaml
testExecutor:
  enabled: true
  replicaCount: 3
  autoscaling:
    enabled: true
    minReplicas: 2
    maxReplicas: 20
  config:
    maxParallelTests: 10
    defaultTimeout: 3600

testEnvironmentManager:
  enabled: true
  replicaCount: 2
  config:
    maxEnvironments: 10
    defaultNamespacePrefix: "nova-forge-test-env"

storage:
  testData:
    size: 50Gi
  testReports:
    size: 100Gi

redis:
  enabled: true
  auth:
    enabled: false

postgresql:
  enabled: true
  auth:
    postgresPassword: "testing-password"
```

### Environment Variables

Required environment variables for components:

```bash
# Test Executor
REDIS_URL=redis://redis-service:6379/0
DATABASE_URL=postgresql://user:password@db:5432/testing
TEST_ISOLATION_ENABLED=true
PARALLEL_EXECUTION_LIMIT=10

# Environment Manager
KUBECONFIG_PATH=/var/run/secrets/kubernetes.io/serviceaccount
ENVIRONMENT_TIMEOUT=7200
CLEANUP_INTERVAL=300
MAX_ENVIRONMENTS=10

# Monitor
PROMETHEUS_PUSHGATEWAY=http://pushgateway:9091
SLACK_WEBHOOK_URL=https://hooks.slack.com/...
```

### GitHub Actions Secrets

Required secrets for CI/CD integration:

```bash
KUBECONFIG                    # Kubernetes cluster access
REDIS_URL                     # Redis connection string
TEST_DATABASE_URL             # Test database connection
PROMETHEUS_PUSHGATEWAY_URL    # Metrics push gateway
SLACK_TOKEN                   # Slack notifications
SLACK_CHANNEL_ALERTS          # Slack alert channel
SENDGRID_API_KEY             # Email notifications
TEST_REPORT_RECIPIENTS        # Email recipients
GRAFANA_URL                   # Grafana dashboard URL
GRAFANA_API_KEY              # Grafana API access
```

## Usage

### Running Tests through CI/CD

The infrastructure integrates with your CI/CD pipeline automatically. Tests are triggered on:

- Pull requests to main/develop branches
- Pushes to main/develop branches
- Manual workflow dispatch

```yaml
# Example workflow usage
uses: ./.github/workflows/advanced-testing.yml
with:
  test_environment: ci
  parallel_execution: true
  test_selector: comprehensive
```

### Manual Test Environment Provisioning

Use the environment provisioner for manual testing:

```python
from infrastructure.testing.scripts.environment_provisioner import TestEnvironmentProvisioner

provisioner = TestEnvironmentProvisioner()

# Provision environment
environment = await provisioner.provision_environment(
    test_id="my-test-123",
    template="performance",
    ttl=3600,
    custom_config={
        "services": ["database", "cache", "monitoring"]
    }
)

# Use environment
print(f"Database: {environment['services']['database']['host']}")
print(f"Cache: {environment['services']['cache']['host']}")

# Cleanup when done
await provisioner.cleanup_environment(environment['environment_id'])
```

### Monitoring and Analytics

Access monitoring data through the analytics API:

```python
from infrastructure.testing.scripts.environment_monitor import TestEnvironmentMonitor

monitor = TestEnvironmentMonitor()

# Get environment health
health = await monitor.get_environment_health("test-env-123")

# Get comprehensive metrics
metrics = await monitor.get_environment_metrics("test-env-123")
```

### Usage Analytics

Generate analytics reports:

```python
from infrastructure.testing.scripts.usage_analytics import TestEnvironmentAnalytics

analytics = TestEnvironmentAnalytics()

# Analyze usage patterns
analysis = await analytics.analyze_usage_patterns()

# Generate forecast
forecast = await analytics.forecast_usage(days_ahead=7)

# Daily report
report = await analytics.generate_daily_report()
```

## API Reference

### Test Executor API

Base URL: `http://test-executor-service.nova-forge-testing.svc.cluster.local`

#### Execute Test Suite

```http
POST /api/v1/tests/execute
Content-Type: application/json

{
  "test_suite": "integration",
  "environment_id": "test-env-123",
  "parallel_workers": 4,
  "timeout": 3600,
  "parameters": {
    "browser": "chromium",
    "environment": "staging"
  }
}
```

Response:
```json
{
  "execution_id": "exec-456",
  "status": "queued",
  "estimated_duration": 1800,
  "workers_allocated": 4
}
```

#### Get Test Results

```http
GET /api/v1/tests/results/{execution_id}
```

Response:
```json
{
  "execution_id": "exec-456",
  "status": "completed",
  "start_time": "2024-01-15T10:00:00Z",
  "end_time": "2024-01-15T10:30:00Z",
  "duration": 1800,
  "results": {
    "total": 150,
    "passed": 145,
    "failed": 3,
    "skipped": 2,
    "coverage": 85.2
  },
  "artifacts": [
    "http://artifacts.example.com/exec-456/report.html",
    "http://artifacts.example.com/exec-456/coverage.xml"
  ]
}
```

### Environment Manager API

Base URL: `http://test-environment-manager-service.nova-forge-testing.svc.cluster.local`

#### Provision Environment

```http
POST /api/v1/environments
Content-Type: application/json

{
  "test_id": "test-123",
  "template": "performance",
  "ttl": 3600,
  "custom_config": {
    "services": ["database", "cache"],
    "resources": {
      "cpu_limit": "2000m",
      "memory_limit": "4Gi"
    }
  }
}
```

Response:
```json
{
  "environment_id": "test-env-789",
  "namespace": "nova-forge-test-env-789",
  "status": "provisioning",
  "estimated_ready_time": "2024-01-15T10:05:00Z",
  "services": {
    "database": {
      "host": "test-db.nova-forge-test-env-789.svc.cluster.local",
      "port": 5432
    },
    "cache": {
      "host": "test-cache.nova-forge-test-env-789.svc.cluster.local",
      "port": 6379
    }
  }
}
```

#### Get Environment Status

```http
GET /api/v1/environments/{environment_id}
```

Response:
```json
{
  "environment_id": "test-env-789",
  "status": "ready",
  "health_score": 95.5,
  "uptime": 3600,
  "resource_usage": {
    "cpu": 45.2,
    "memory": 62.8,
    "storage": 15.3
  },
  "services": {
    "database": {"status": "healthy", "endpoints": 1},
    "cache": {"status": "healthy", "endpoints": 1}
  }
}
```

#### Cleanup Environment

```http
DELETE /api/v1/environments/{environment_id}?force=false
```

Response:
```json
{
  "environment_id": "test-env-789",
  "status": "cleanup_initiated",
  "estimated_cleanup_time": "2024-01-15T11:05:00Z"
}
```

## Monitoring

### Metrics

The infrastructure exposes comprehensive metrics via Prometheus:

#### Test Executor Metrics

- `test_executor_active_tests` - Number of currently executing tests
- `test_executor_queue_length` - Number of tests in queue
- `test_executor_execution_duration_seconds` - Test execution duration
- `test_executor_success_rate` - Test success rate percentage
- `test_executor_worker_utilization` - Worker utilization percentage

#### Environment Manager Metrics

- `test_environment_health_score` - Environment health score (0-100)
- `test_environment_cpu_usage_percent` - CPU usage percentage
- `test_environment_memory_usage_percent` - Memory usage percentage
- `test_environment_uptime_seconds` - Environment uptime
- `test_environment_provisioning_duration_seconds` - Environment provisioning time

#### Resource Metrics

- `test_infrastructure_resource_requests` - Resource requests
- `test_infrastructure_resource_limits` - Resource limits
- `test_infrastructure_resource_utilization` - Resource utilization
- `test_infrastructure_cost_estimation` - Estimated costs

### Grafana Dashboards

Pre-configured Grafana dashboards are available:

1. **Test Infrastructure Overview** - High-level metrics and health status
2. **Environment Management** - Environment provisioning and lifecycle metrics
3. **Resource Utilization** - Detailed resource usage and optimization
4. **Cost Analysis** - Cost tracking and optimization opportunities
5. **Quality Metrics** - Test quality gates and trends

Import dashboards from `monitoring/grafana/dashboards/`.

### Alerting

Configured alerts in Prometheus:

```yaml
# High test failure rate
- alert: HighTestFailureRate
  expr: test_executor_success_rate < 80
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "High test failure rate detected"

# Environment health degraded
- alert: EnvironmentHealthDegraded
  expr: test_environment_health_score < 70
  for: 2m
  labels:
    severity: critical
  annotations:
    summary: "Test environment health degraded"

# Resource utilization high
- alert: HighResourceUtilization
  expr: test_environment_cpu_usage_percent > 90 or test_environment_memory_usage_percent > 90
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "High resource utilization in test environment"
```

## Troubleshooting

### Common Issues

#### Test Executor Not Starting

```bash
# Check pod status
kubectl get pods -n nova-forge-testing -l app=test-executor

# Check logs
kubectl logs -n nova-forge-testing deployment/test-executor

# Check configuration
kubectl describe configmap -n nova-forge-testing test-executor-config
```

#### Environment Provisioning Fails

```bash
# Check environment manager logs
kubectl logs -n nova-forge-testing deployment/test-environment-manager

# Check RBAC permissions
kubectl auth can-i create namespaces --as=system:serviceaccount:nova-forge-testing:test-environment-manager

# Check resource quotas
kubectl describe resourcequota -n nova-forge-testing
```

#### Tests Hanging or Timing Out

```bash
# Check test executor resources
kubectl top pods -n nova-forge-testing

# Check Redis connectivity
kubectl exec -n nova-forge-testing deployment/test-executor -- redis-cli -h redis-service ping

# Check database connectivity
kubectl exec -n nova-forge-testing deployment/test-executor -- pg_isready -h postgres-service
```

#### Metrics Not Appearing

```bash
# Check ServiceMonitor
kubectl get servicemonitor -n nova-forge-testing

# Check Prometheus targets
# Access Prometheus UI and check targets page

# Check pushgateway
curl http://pushgateway-service:9091/metrics
```

### Performance Tuning

#### Optimize Test Execution

1. **Increase Parallel Workers**
   ```yaml
   testExecutor:
     config:
       maxParallelTests: 20  # Increase from default 10
   ```

2. **Tune Auto-scaling**
   ```yaml
   testExecutor:
     autoscaling:
       targetCPUUtilizationPercentage: 60  # Lower threshold for faster scaling
       maxReplicas: 30  # Allow more replicas
   ```

3. **Optimize Resource Allocation**
   ```yaml
   testExecutor:
     resources:
       requests:
         cpu: 500m      # Increase CPU request
         memory: 1Gi    # Increase memory request
   ```

#### Optimize Environment Provisioning

1. **Pre-warm Environments**
   ```bash
   # Create environments in advance during low usage periods
   python scripts/pre_warm_environments.py --count 5 --template standard
   ```

2. **Tune Cleanup Intervals**
   ```yaml
   testEnvironmentManager:
     config:
       cleanupInterval: 180  # More frequent cleanup
   ```

3. **Use Faster Storage**
   ```yaml
   storage:
     testData:
       storageClassName: "fast-ssd"  # Use SSD storage class
   ```

### Debugging

#### Enable Debug Logging

```yaml
# Add to test-executor deployment
env:
- name: LOG_LEVEL
  value: "DEBUG"
- name: VERBOSE_LOGGING
  value: "true"
```

#### Access Component Internals

```bash
# Port-forward to test executor
kubectl port-forward -n nova-forge-testing svc/test-executor-service 8080:80

# Access health endpoint
curl http://localhost:8080/health

# Access metrics endpoint
curl http://localhost:8080/metrics

# Access debug endpoint
curl http://localhost:8080/debug/status
```

#### Database Debugging

```bash
# Connect to test database
kubectl exec -it -n nova-forge-testing deployment/postgres -- psql -U postgres -d testing

# Check test execution records
SELECT * FROM test_executions ORDER BY created_at DESC LIMIT 10;

# Check environment records
SELECT * FROM environments WHERE status = 'active';
```

## Security

### Network Policies

Network isolation is enforced through Kubernetes NetworkPolicies:

```yaml
# Test environments are isolated from each other
# Only test executor and environment manager can access test environments
# External access limited to DNS, HTTP, and HTTPS
```

### RBAC

Least-privilege access controls:

```yaml
# Test executor: Can read/write test data, access Redis/PostgreSQL
# Environment manager: Can create/delete namespaces, manage resources
# Monitor: Read-only access to cluster metrics
```

### Secrets Management

Sensitive data is managed through Kubernetes secrets:

```bash
# Database credentials
kubectl create secret generic test-db-credentials \
  --from-literal=username=testuser \
  --from-literal=password=secure-password

# API keys
kubectl create secret generic external-api-keys \
  --from-literal=slack-token=xoxb-... \
  --from-literal=sendgrid-key=SG...
```

### Image Security

All container images are:
- Built with minimal base images (Alpine/Distroless)
- Scanned for vulnerabilities with Trivy
- Signed with Cosign
- Run as non-root users

## Backup and Recovery

### Data Backup

Critical data is backed up automatically:

```bash
# PostgreSQL backup
kubectl create job --from=cronjob/postgres-backup manual-backup

# Redis snapshot
kubectl exec -n nova-forge-testing deployment/redis -- redis-cli BGSAVE

# Persistent volume snapshots
kubectl get volumesnapshot -n nova-forge-testing
```

### Disaster Recovery

Recovery procedures:

1. **Database Recovery**
   ```bash
   # Restore from backup
   kubectl apply -f backup/postgres-restore-job.yaml
   ```

2. **Redis Recovery**
   ```bash
   # Restore Redis data
   kubectl cp backup/dump.rdb redis-pod:/data/
   kubectl restart deployment/redis
   ```

3. **Configuration Recovery**
   ```bash
   # Restore from Git
   git checkout main
   helm upgrade test-infrastructure helm/test-infrastructure
   ```

## Scaling

### Horizontal Scaling

The infrastructure automatically scales based on demand:

- **Test Executor**: Scales 2-20 replicas based on queue length and CPU usage
- **Environment Manager**: Scales 1-5 replicas based on provisioning requests
- **Database**: Can be configured for read replicas
- **Redis**: Supports clustering for high availability

### Vertical Scaling

Resource limits can be adjusted based on usage patterns:

```yaml
# Increase resources for high-load scenarios
testExecutor:
  resources:
    limits:
      cpu: 2000m     # Increase from 1000m
      memory: 4Gi    # Increase from 2Gi
```

### Regional Scaling

For multi-region deployments:

```bash
# Deploy in multiple regions
helm install test-infrastructure-us-east helm/test-infrastructure \
  --namespace nova-forge-testing-us-east \
  --values values-us-east.yaml

helm install test-infrastructure-eu-west helm/test-infrastructure \
  --namespace nova-forge-testing-eu-west \
  --values values-eu-west.yaml
```

## Contributing

### Development Setup

1. **Clone Repository**
   ```bash
   git clone https://github.com/nova-forge/nova-forge.git
   cd nova-forge/infrastructure/testing
   ```

2. **Install Dependencies**
   ```bash
   pip install -r requirements-dev.txt
   npm install  # For frontend components
   ```

3. **Run Local Tests**
   ```bash
   pytest tests/
   npm test
   ```

4. **Local Development Environment**
   ```bash
   # Start local Kubernetes cluster
   kind create cluster --config kind-config.yaml

   # Deploy development version
   helm install test-infrastructure-dev helm/test-infrastructure \
     --values values-dev.yaml
   ```

### Code Guidelines

- Follow PEP 8 for Python code
- Use TypeScript for frontend components
- Add comprehensive tests for new features
- Document all public APIs
- Include monitoring metrics for new components

### Testing

Run the test suite:

```bash
# Unit tests
pytest tests/unit/

# Integration tests
pytest tests/integration/

# E2E tests
pytest tests/e2e/

# Performance tests
k6 run tests/performance/load-test.js
```

## Changelog

### Version 1.0.0 (Current)

- ✅ Initial release with core testing infrastructure
- ✅ Parallel test execution with auto-scaling
- ✅ Dynamic environment provisioning
- ✅ Real-time monitoring and analytics
- ✅ CI/CD integration with GitHub Actions
- ✅ Cost optimization and resource management

### Planned Features

- 🔄 Multi-cloud support (AWS, GCP, Azure)
- 🔄 Advanced ML-based test optimization
- 🔄 Integration with external testing tools
- 🔄 Enhanced security scanning and compliance
- 🔄 Global test environment federation

## Support

### Documentation

- [API Documentation](api/README.md)
- [Deployment Guide](deployment/README.md)
- [Monitoring Guide](monitoring/README.md)
- [Security Guide](security/README.md)

### Community

- [GitHub Issues](https://github.com/nova-forge/nova-forge/issues)
- [Discussions](https://github.com/nova-forge/nova-forge/discussions)
- [Slack Channel](https://nova-forge.slack.com/channels/testing-infrastructure)

### Commercial Support

For enterprise support and consulting:
- Email: support@nova-forge.io
- Documentation: https://docs.nova-forge.io
- Status Page: https://status.nova-forge.io

---

**Note**: This infrastructure is part of the Nova Forge Phase 3 implementation focused on Quality & Guardrails. It provides the foundation for comprehensive testing, monitoring, and optimization of the entire Nova Forge platform.