# Nova Forge Testing Infrastructure - Deployment Guide

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Environment Setup](#environment-setup)
3. [Installation Methods](#installation-methods)
4. [Configuration](#configuration)
5. [Verification](#verification)
6. [Troubleshooting](#troubleshooting)
7. [Production Considerations](#production-considerations)

## Prerequisites

### Infrastructure Requirements

- **Kubernetes Cluster**: v1.24 or higher
- **CPU**: Minimum 8 cores total across cluster
- **Memory**: Minimum 16GB RAM total across cluster
- **Storage**: 200GB+ for persistent volumes
- **Network**: Load balancer support (for ingress)

### Software Dependencies

- `kubectl` v1.24+
- `helm` v3.8+
- `docker` v20.10+ (for image building)
- `ansible` v5.0+ (for automated deployment)
- `python` v3.9+ (for scripts)

### Access Requirements

- Kubernetes cluster admin access
- Docker registry push access (if building custom images)
- Redis and PostgreSQL connectivity (if using external services)

## Environment Setup

### 1. Cluster Preparation

```bash
# Verify cluster access
kubectl cluster-info

# Check node resources
kubectl top nodes

# Verify storage classes
kubectl get storageclass

# Check RBAC capabilities
kubectl auth can-i create namespaces
kubectl auth can-i create clusterroles
```

### 2. Namespace Creation

```bash
# Create the main testing namespace
kubectl create namespace nova-forge-testing

# Label the namespace
kubectl label namespace nova-forge-testing \
  component=testing \
  managed-by=nova-forge

# Create test environment namespaces
for i in {1..3}; do
  kubectl create namespace nova-forge-test-env-$i
  kubectl label namespace nova-forge-test-env-$i \
    component=test-environment \
    environment-type=isolated \
    managed-by=nova-forge
done
```

### 3. Storage Setup

```bash
# Apply storage configurations
kubectl apply -f kubernetes/test-storage-pvc.yaml

# Verify PVCs
kubectl get pvc -n nova-forge-testing
```

### 4. RBAC Configuration

```bash
# Apply RBAC configurations
kubectl apply -f kubernetes/test-executor-deployment.yaml
kubectl apply -f kubernetes/test-environment-manager.yaml

# Verify service accounts
kubectl get serviceaccount -n nova-forge-testing
kubectl get clusterrole | grep test-environment-manager
```

## Installation Methods

### Method 1: Helm Installation (Recommended)

#### Basic Installation

```bash
# Add required Helm repositories
helm repo add bitnami https://charts.bitnami.com/bitnami
helm repo update

# Install with default values
helm install test-infrastructure \
  helm/test-infrastructure \
  --namespace nova-forge-testing \
  --create-namespace \
  --wait \
  --timeout 600s
```

#### Custom Configuration

```bash
# Create custom values file
cat > values-production.yaml << EOF
testExecutor:
  replicaCount: 5
  autoscaling:
    maxReplicas: 30
  resources:
    limits:
      cpu: 2000m
      memory: 4Gi

testEnvironmentManager:
  replicaCount: 3

redis:
  master:
    persistence:
      size: 10Gi
    resources:
      limits:
        memory: 2Gi

postgresql:
  primary:
    persistence:
      size: 50Gi
    resources:
      limits:
        memory: 4Gi
EOF

# Install with custom configuration
helm install test-infrastructure \
  helm/test-infrastructure \
  --namespace nova-forge-testing \
  --values values-production.yaml \
  --wait \
  --timeout 600s
```

#### Upgrade Existing Installation

```bash
# Upgrade to new version
helm upgrade test-infrastructure \
  helm/test-infrastructure \
  --namespace nova-forge-testing \
  --values values-production.yaml \
  --wait

# Check upgrade status
helm status test-infrastructure -n nova-forge-testing
```

### Method 2: Ansible Automation

#### Automated Full Deployment

```bash
# Install Ansible dependencies
pip install ansible kubernetes

# Create inventory file
cat > inventory.yml << EOF
all:
  children:
    kubernetes_masters:
      hosts:
        k8s-master:
          ansible_host: your-k8s-master-ip
          ansible_user: ubuntu
EOF

# Run deployment playbook
ansible-playbook \
  -i inventory.yml \
  ansible/test-setup.yml \
  --extra-vars "
    namespace=nova-forge-testing
    helm_chart_path=./helm/test-infrastructure
  "
```

#### Custom Ansible Variables

```bash
# Create variables file
cat > vars.yml << EOF
namespace: nova-forge-testing
test_environments:
  - env-1
  - env-2
  - env-3
  - env-4
  - env-5

helm_values:
  testExecutor:
    replicaCount: 10
  testEnvironmentManager:
    replicaCount: 5
EOF

# Run with custom variables
ansible-playbook \
  -i inventory.yml \
  ansible/test-setup.yml \
  --extra-vars "@vars.yml"
```

### Method 3: Manual Kubernetes Deployment

#### Step-by-Step Manual Deployment

```bash
# 1. Apply namespaces
kubectl apply -f kubernetes/test-environment-namespace.yaml

# 2. Apply storage
kubectl apply -f kubernetes/test-storage-pvc.yaml

# 3. Deploy test executor
kubectl apply -f kubernetes/test-executor-deployment.yaml

# 4. Deploy environment manager
kubectl apply -f kubernetes/test-environment-manager.yaml

# 5. Deploy auto-scaling
kubectl apply -f kubernetes/test-scaling-hpa.yaml

# 6. Wait for deployments
kubectl wait --for=condition=available \
  deployment/test-executor \
  deployment/test-environment-manager \
  --namespace nova-forge-testing \
  --timeout=300s
```

## Configuration

### Environment Variables

Create configuration secrets:

```bash
# Database configuration
kubectl create secret generic test-infrastructure-secrets \
  --namespace nova-forge-testing \
  --from-literal=redis-url="redis://redis-service:6379/0" \
  --from-literal=database-url="postgresql://user:pass@db:5432/testing" \
  --from-literal=secret-key="your-secret-key-here"

# External service configuration
kubectl create secret generic external-services \
  --namespace nova-forge-testing \
  --from-literal=slack-webhook="https://hooks.slack.com/..." \
  --from-literal=sendgrid-api-key="SG...." \
  --from-literal=prometheus-pushgateway="http://pushgateway:9091"
```

### ConfigMap Updates

Update configuration without redeployment:

```bash
# Update test executor configuration
kubectl patch configmap test-executor-config \
  --namespace nova-forge-testing \
  --patch '{"data":{"config.yaml":"testing:\n  executor:\n    max_parallel_tests: 20"}}'

# Restart deployment to pick up changes
kubectl rollout restart deployment/test-executor \
  --namespace nova-forge-testing
```

### Scaling Configuration

Configure auto-scaling parameters:

```bash
# Update HPA configuration
kubectl patch hpa test-executor-hpa \
  --namespace nova-forge-testing \
  --patch '{"spec":{"maxReplicas":50,"targetCPUUtilizationPercentage":60}}'

# Update resource quotas
kubectl patch resourcequota test-env-quota \
  --namespace nova-forge-test-env-1 \
  --patch '{"spec":{"hard":{"requests.cpu":"4","requests.memory":"8Gi"}}}'
```

## Verification

### Deployment Health Check

```bash
# Check all deployments
kubectl get deployments -n nova-forge-testing

# Check pod status
kubectl get pods -n nova-forge-testing

# Check services
kubectl get services -n nova-forge-testing

# Check persistent volume claims
kubectl get pvc -n nova-forge-testing
```

### Functional Testing

```bash
# Test executor health endpoint
kubectl port-forward -n nova-forge-testing \
  svc/test-executor-service 8080:80 &

curl http://localhost:8080/health

# Test environment manager
kubectl port-forward -n nova-forge-testing \
  svc/test-environment-manager-service 8081:80 &

curl http://localhost:8081/health

# Stop port-forwards
pkill -f port-forward
```

### End-to-End Verification

```bash
# Run verification script
python3 << EOF
import requests
import time

# Test environment provisioning
response = requests.post('http://localhost:8081/api/v1/environments', json={
    'test_id': 'verification-test',
    'template': 'standard',
    'ttl': 300
})

if response.status_code == 201:
    env_data = response.json()
    env_id = env_data['environment_id']
    print(f"Environment created: {env_id}")

    # Wait for environment to be ready
    time.sleep(30)

    # Check environment status
    status_response = requests.get(f'http://localhost:8081/api/v1/environments/{env_id}')
    if status_response.status_code == 200:
        status_data = status_response.json()
        print(f"Environment status: {status_data['status']}")

        # Cleanup
        cleanup_response = requests.delete(f'http://localhost:8081/api/v1/environments/{env_id}')
        print(f"Cleanup initiated: {cleanup_response.status_code == 202}")
    else:
        print("Failed to get environment status")
else:
    print("Failed to create environment")
EOF
```

### Monitoring Verification

```bash
# Check metrics endpoints
kubectl exec -n nova-forge-testing \
  deployment/test-executor -- \
  curl -s http://localhost:8090/metrics | head -20

# Check Prometheus ServiceMonitors
kubectl get servicemonitor -n nova-forge-testing

# Verify metrics in Prometheus (if installed)
kubectl port-forward -n monitoring svc/prometheus 9090:9090 &
curl -s "http://localhost:9090/api/v1/query?query=test_executor_active_tests" | jq .
```

## Troubleshooting

### Common Issues

#### Pods Stuck in Pending State

```bash
# Check node resources
kubectl describe nodes

# Check pod events
kubectl describe pod -n nova-forge-testing <pod-name>

# Check storage availability
kubectl get pv
kubectl get storageclass

# Solution: Scale down or add more nodes
kubectl scale deployment test-executor --replicas=2 -n nova-forge-testing
```

#### Database Connection Issues

```bash
# Check PostgreSQL pod
kubectl logs -n nova-forge-testing deployment/postgres

# Test connectivity
kubectl exec -n nova-forge-testing deployment/test-executor -- \
  pg_isready -h postgres-service -p 5432

# Check secrets
kubectl get secret test-infrastructure-secrets -n nova-forge-testing -o yaml

# Solution: Verify database credentials and network policies
```

#### Redis Connection Issues

```bash
# Check Redis pod
kubectl logs -n nova-forge-testing deployment/redis

# Test connectivity
kubectl exec -n nova-forge-testing deployment/test-executor -- \
  redis-cli -h redis-service ping

# Solution: Check Redis configuration and network policies
```

#### Image Pull Errors

```bash
# Check image pull secrets
kubectl get secret -n nova-forge-testing | grep docker

# Describe pod for detailed error
kubectl describe pod -n nova-forge-testing <pod-name>

# Solution: Configure image pull secrets
kubectl create secret docker-registry regcred \
  --docker-server=ghcr.io \
  --docker-username=<username> \
  --docker-password=<token> \
  --namespace nova-forge-testing
```

### Performance Issues

#### High CPU Usage

```bash
# Check resource usage
kubectl top pods -n nova-forge-testing

# Check resource limits
kubectl describe pod -n nova-forge-testing <pod-name>

# Solution: Increase CPU limits or scale horizontally
kubectl patch deployment test-executor \
  --namespace nova-forge-testing \
  --patch '{"spec":{"template":{"spec":{"containers":[{"name":"test-executor","resources":{"limits":{"cpu":"2000m"}}}]}}}}'
```

#### Memory Issues

```bash
# Check memory usage
kubectl top pods -n nova-forge-testing --sort-by=memory

# Check for OOMKilled pods
kubectl get pods -n nova-forge-testing -o wide

# Solution: Increase memory limits
kubectl patch deployment test-executor \
  --namespace nova-forge-testing \
  --patch '{"spec":{"template":{"spec":{"containers":[{"name":"test-executor","resources":{"limits":{"memory":"4Gi"}}}]}}}}'
```

#### Storage Issues

```bash
# Check PVC status
kubectl get pvc -n nova-forge-testing

# Check storage usage
kubectl exec -n nova-forge-testing deployment/test-executor -- df -h

# Solution: Increase PVC size or clean up old data
kubectl patch pvc test-data-pvc \
  --namespace nova-forge-testing \
  --patch '{"spec":{"resources":{"requests":{"storage":"100Gi"}}}}'
```

### Debugging Commands

```bash
# Get all resources in namespace
kubectl get all -n nova-forge-testing

# Check recent events
kubectl get events -n nova-forge-testing --sort-by='.lastTimestamp'

# Check logs for all pods
kubectl logs -n nova-forge-testing -l component=testing --tail=100

# Get detailed pod information
kubectl describe pods -n nova-forge-testing

# Check network policies
kubectl get networkpolicy -n nova-forge-testing

# Check resource quotas
kubectl describe resourcequota -n nova-forge-testing
```

## Production Considerations

### High Availability

```yaml
# Configure for production HA
testExecutor:
  replicaCount: 5
  affinity:
    podAntiAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          labelSelector:
            matchExpressions:
            - key: app
              operator: In
              values: ["test-executor"]
          topologyKey: kubernetes.io/hostname

testEnvironmentManager:
  replicaCount: 3
  affinity:
    podAntiAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        podAffinityTerm:
          labelSelector:
            matchExpressions:
            - key: app
              operator: In
              values: ["test-environment-manager"]
          topologyKey: kubernetes.io/hostname

redis:
  architecture: replication
  sentinel:
    enabled: true

postgresql:
  architecture: replication
```

### Security Hardening

```bash
# Enable Pod Security Standards
kubectl label namespace nova-forge-testing \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/audit=restricted \
  pod-security.kubernetes.io/warn=restricted

# Configure network policies
kubectl apply -f - << EOF
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: nova-forge-testing
spec:
  podSelector: {}
  policyTypes:
  - Ingress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-internal-communication
  namespace: nova-forge-testing
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          name: nova-forge-testing
EOF

# Configure secrets encryption at rest
# (Requires cluster-level configuration)
```

### Backup Strategy

```bash
# Configure automated backups
kubectl apply -f - << EOF
apiVersion: batch/v1
kind: CronJob
metadata:
  name: postgres-backup
  namespace: nova-forge-testing
spec:
  schedule: "0 2 * * *"  # Daily at 2 AM
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: postgres-backup
            image: postgres:15
            command:
            - /bin/bash
            - -c
            - |
              pg_dump -h postgres-service -U postgres -d testing > /backup/backup-$(date +%Y%m%d).sql
              # Upload to cloud storage
            volumeMounts:
            - name: backup-storage
              mountPath: /backup
          volumes:
          - name: backup-storage
            persistentVolumeClaim:
              claimName: backup-pvc
          restartPolicy: OnFailure
EOF
```

### Monitoring and Alerting

```bash
# Configure comprehensive monitoring
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm install monitoring prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace \
  --values - << EOF
prometheus:
  prometheusSpec:
    additionalScrapeConfigs:
    - job_name: 'test-infrastructure'
      kubernetes_sd_configs:
      - role: pod
        namespaces:
          names:
          - nova-forge-testing
      relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: true

alertmanager:
  config:
    route:
      group_by: ['alertname']
      group_wait: 10s
      group_interval: 10s
      repeat_interval: 1h
      receiver: 'web.hook'
    receivers:
    - name: 'web.hook'
      webhook_configs:
      - url: 'http://your-webhook-url'
EOF
```

### Performance Optimization

```yaml
# Production performance configuration
testExecutor:
  resources:
    limits:
      cpu: 4000m
      memory: 8Gi
    requests:
      cpu: 1000m
      memory: 2Gi
  autoscaling:
    minReplicas: 5
    maxReplicas: 100
    targetCPUUtilizationPercentage: 70
    targetMemoryUtilizationPercentage: 80
  nodeSelector:
    node-type: compute-optimized

storage:
  testData:
    storageClassName: "fast-ssd"
    size: 500Gi
  testReports:
    storageClassName: "fast-ssd"
    size: 1Ti

redis:
  master:
    resources:
      limits:
        cpu: 2000m
        memory: 4Gi
    persistence:
      size: 20Gi
      storageClass: "fast-ssd"

postgresql:
  primary:
    resources:
      limits:
        cpu: 4000m
        memory: 8Gi
    persistence:
      size: 100Gi
      storageClass: "fast-ssd"
```

---

This deployment guide provides comprehensive instructions for deploying the Nova Forge Testing Infrastructure in various environments, from development to production. Follow the appropriate sections based on your deployment requirements and environment constraints.