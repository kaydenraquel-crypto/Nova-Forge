# Nova Forge Monitoring Stack

Comprehensive monitoring, observability, and alerting solution for the Nova Forge multi-agent trading platform.

## Overview

This monitoring stack provides end-to-end observability for Nova Forge, including:

- **Metrics Collection**: Prometheus with custom metrics for trading operations
- **Visualization**: Grafana dashboards for system and business metrics
- **Distributed Tracing**: Jaeger for request flow analysis
- **Log Aggregation**: Loki/Promtail for centralized logging
- **Alerting**: Alertmanager with multi-channel notifications
- **Custom Metrics**: Nova Forge-specific business and technical metrics

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│    Grafana      │    │   Prometheus    │    │   Jaeger UI     │
│   (Dashboard)   │    │   (Metrics)     │    │   (Tracing)     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 │
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│      Loki       │    │  Alertmanager   │    │ Custom Metrics  │
│   (Logging)     │    │   (Alerting)    │    │   Collector     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 │
              ┌─────────────────────────────────┐
              │      Nova Forge Platform        │
              │   (Backend, Frontend, Agents)   │
              └─────────────────────────────────┘
```

## Directory Structure

```
monitoring/stack/
├── grafana/
│   ├── dashboards/          # Pre-built Grafana dashboards
│   │   ├── nova-forge-overview.json
│   │   └── kubernetes-cluster.json
│   └── datasources/         # Datasource configurations
│       └── prometheus.yml
├── prometheus/
│   ├── rules/              # Alerting and recording rules
│   │   ├── nova-forge-alerts.yml
│   │   └── recording-rules.yml
│   └── targets/            # Service discovery targets
│       └── nova-forge-services.yml
├── jaeger/
│   └── config/             # Jaeger configuration
│       ├── jaeger-config.yaml
│       ├── sampling_strategies.json
│       └── jaeger-ui.json
├── loki/
│   └── config/             # Loki and Promtail configuration
│       ├── loki-config.yaml
│       └── promtail-config.yaml
├── alertmanager/
│   └── config/             # Alert routing and notifications
│       └── alertmanager.yml
├── custom-metrics/         # Nova Forge specific metrics
│   ├── nova-forge-metrics.py
│   ├── requirements.txt
│   └── Dockerfile
├── deployments/
│   └── k8s/               # Kubernetes manifests
│       ├── monitoring-namespace.yaml
│       ├── prometheus-deployment.yaml
│       └── grafana-deployment.yaml
└── scripts/               # Deployment automation
    ├── deploy.sh
    └── cleanup.sh
```

## Quick Start

### Prerequisites

- Kubernetes cluster (1.24+)
- kubectl configured
- Helm 3.x
- Docker (for custom metrics)

### Deployment

1. **Deploy the entire stack**:
   ```bash
   cd scripts/
   ./deploy.sh
   ```

2. **Access the monitoring services**:
   - Grafana: https://grafana.novaforge.dev
   - Prometheus: https://prometheus.novaforge.dev
   - Jaeger: https://jaeger.novaforge.dev

3. **Default Grafana credentials**:
   - Username: `admin`
   - Password: `adminpassword` (change immediately!)

### Manual Deployment

If you prefer manual deployment:

```bash
# Create namespace
kubectl apply -f deployments/k8s/monitoring-namespace.yaml

# Create ConfigMaps
kubectl create configmap prometheus-config --from-file=../production/monitoring/prometheus.yml -n nova-forge-monitoring
kubectl create configmap prometheus-rules --from-file=prometheus/rules/ -n nova-forge-monitoring
kubectl create configmap grafana-datasources --from-file=grafana/datasources/ -n nova-forge-monitoring

# Deploy components
kubectl apply -f deployments/k8s/prometheus-deployment.yaml
kubectl apply -f deployments/k8s/grafana-deployment.yaml

# Deploy with Helm
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm repo add jaegertracing https://jaegertracing.github.io/helm-charts

helm install alertmanager prometheus-community/alertmanager -n nova-forge-monitoring
helm install loki grafana/loki-stack -n nova-forge-monitoring
helm install jaeger jaegertracing/jaeger -n nova-forge-monitoring
```

## Configuration

### Environment Variables

The monitoring stack can be configured using environment variables:

```bash
# Database connections
export POSTGRES_HOST=postgres.nova-forge-prod.svc.cluster.local
export POSTGRES_DB=nova_forge
export POSTGRES_USER=nova_forge
export POSTGRES_PASSWORD=your_password

# Redis connection
export REDIS_HOST=redis.nova-forge-prod.svc.cluster.local
export REDIS_PASSWORD=your_redis_password

# Notification settings
export SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
export SMTP_USERNAME=alerts@novaforge.dev
export SMTP_PASSWORD=your_smtp_password
export PAGERDUTY_ROUTING_KEY=your_pagerduty_key
```

### Custom Metrics

The custom metrics collector provides Nova Forge-specific metrics:

- **Trading Metrics**: Active agents, trade rates, portfolio values
- **Business Metrics**: User signups, conversion rates, revenue
- **Technical Metrics**: Database performance, cache hit rates, API latency

### Alerting Rules

Pre-configured alerts for:

- **Infrastructure**: High CPU/memory, disk space, node down
- **Kubernetes**: Pod crashes, deployment issues, resource exhaustion
- **Application**: High error rates, slow responses, service down
- **Trading**: Low active agents, high failure rates, portfolio drops
- **Database**: Connection issues, slow queries, storage problems

### Dashboards

Pre-built Grafana dashboards:

1. **Nova Forge Overview**: Platform-wide metrics and KPIs
2. **Kubernetes Cluster**: Container and node metrics
3. **Trading Performance**: Agent activity and trading metrics
4. **Database Performance**: PostgreSQL and Redis metrics
5. **Business Metrics**: User activity and financial performance

## Monitoring Best Practices

### SLIs and SLOs

The stack implements Service Level Indicators (SLIs) for:

- **Availability**: 99.9% uptime target
- **Latency**: 95% of requests under 500ms
- **Error Rate**: Less than 1% error rate
- **Trading Success**: 95% successful trade execution

### Alert Fatigue Prevention

- **Inhibition Rules**: Prevent cascading alerts
- **Time-based Routing**: Different severity during business hours
- **Escalation Policies**: Critical alerts to PagerDuty, warnings to Slack

### Data Retention

- **Prometheus**: 30 days (configurable)
- **Loki**: 31 days (configurable)
- **Jaeger**: 7 days (configurable)
- **Grafana**: Persistent storage for dashboards and settings

## Troubleshooting

### Common Issues

1. **Pods not starting**:
   ```bash
   kubectl describe pod <pod-name> -n nova-forge-monitoring
   kubectl logs <pod-name> -n nova-forge-monitoring
   ```

2. **Prometheus not scraping targets**:
   - Check service discovery configuration
   - Verify network policies
   - Check target endpoints are accessible

3. **Grafana dashboards not loading**:
   - Verify datasource configuration
   - Check ConfigMap mounting
   - Validate dashboard JSON syntax

4. **Alerts not firing**:
   - Check Prometheus rules syntax
   - Verify Alertmanager configuration
   - Test notification channels

### Log Collection

View logs from monitoring components:

```bash
# Prometheus logs
kubectl logs -f deployment/prometheus -n nova-forge-monitoring

# Grafana logs
kubectl logs -f deployment/grafana -n nova-forge-monitoring

# Custom metrics collector logs
kubectl logs -f deployment/nova-forge-metrics-collector -n nova-forge-monitoring
```

## Maintenance

### Backup

Important data to backup:

- Grafana dashboards and datasources
- Prometheus configuration and rules
- Alertmanager configuration
- Custom metrics collector configuration

### Updates

To update components:

```bash
# Update Helm repositories
helm repo update

# Upgrade releases
helm upgrade alertmanager prometheus-community/alertmanager -n nova-forge-monitoring
helm upgrade loki grafana/loki-stack -n nova-forge-monitoring
helm upgrade jaeger jaegertracing/jaeger -n nova-forge-monitoring

# Update custom components
kubectl set image deployment/prometheus prometheus=prom/prometheus:v2.48.0 -n nova-forge-monitoring
kubectl set image deployment/grafana grafana=grafana/grafana:10.3.0 -n nova-forge-monitoring
```

### Cleanup

To remove the entire monitoring stack:

```bash
cd scripts/
./cleanup.sh
```

**Warning**: This will delete all monitoring data permanently.

## Support

For issues related to the monitoring stack:

1. Check the troubleshooting section above
2. Review logs from affected components
3. Verify network connectivity and permissions
4. Contact the platform team: platform-team@novaforge.dev

## Contributing

To add new dashboards, alerts, or metrics:

1. Create/modify configuration files
2. Test changes in development environment
3. Update documentation
4. Submit pull request

For custom metrics, update the `custom-metrics/nova-forge-metrics.py` collector.

## License

This monitoring stack is part of the Nova Forge platform and is subject to the same licensing terms.