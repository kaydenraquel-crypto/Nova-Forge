# Nova Forge Helm Chart Best Practices

## Overview

This document outlines best practices for deploying and managing the Nova Forge application using Helm charts in Kubernetes environments.

## Installation

### Prerequisites

- Kubernetes 1.24+
- Helm 3.10+
- kubectl configured to access your cluster
- Sufficient cluster resources (minimum 4 CPU, 8GB RAM recommended)

### Basic Installation

```bash
# Add the Nova Forge Helm repository
helm repo add nova-forge https://charts.nova-forge.io
helm repo update

# Install with default values
helm install nova-forge nova-forge/nova-forge --namespace nova-forge --create-namespace

# Install with custom values file
helm install nova-forge nova-forge/nova-forge \
  --namespace nova-forge \
  --create-namespace \
  --values values.prod.yaml
```

## Environment-Specific Deployments

### Development Environment

```bash
helm install nova-forge ./helm/nova-forge \
  --namespace nova-dev \
  --create-namespace \
  --values helm/nova-forge/values.dev.yaml
```

Key characteristics:
- Single replica for fast iteration
- Debug logging enabled
- No persistence for databases
- Minimal resource requirements
- Security policies disabled for ease of development

### Staging Environment

```bash
helm install nova-forge ./helm/nova-forge \
  --namespace nova-staging \
  --create-namespace \
  --values helm/nova-forge/values.staging.yaml
```

Key characteristics:
- 2 replicas for HA testing
- Monitoring and tracing enabled
- Persistent storage with smaller volumes
- Moderate resource allocation
- Network policies enabled

### Production Environment

```bash
helm install nova-forge ./helm/nova-forge \
  --namespace nova-prod \
  --create-namespace \
  --values helm/nova-forge/values.prod.yaml
```

Key characteristics:
- 3+ replicas with autoscaling
- Strict security policies
- Full monitoring, tracing, and alerting
- Large persistent volumes with encryption
- Optimized resource requests and limits

## Configuration Best Practices

### 1. Secrets Management

**Never commit secrets to version control!**

```bash
# Create secrets separately
kubectl create secret generic nova-forge-secrets \
  --from-literal=jwt-secret-key=$(openssl rand -base64 32) \
  --from-literal=claude-api-key=$CLAUDE_API_KEY \
  --from-literal=codex-api-key=$CODEX_API_KEY \
  --from-literal=gemini-api-key=$GEMINI_API_KEY \
  --namespace nova-forge

# Reference in values.yaml
secrets:
  existingSecret: nova-forge-secrets
```

### 2. Resource Management

```yaml
# Always set resource requests and limits
resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: 2000m
    memory: 2Gi

# Enable HPA for production
autoscaling:
  enabled: true
  minReplicas: 3
  maxReplicas: 20
  targetCPUUtilizationPercentage: 60
```

### 3. High Availability

```yaml
# Pod disruption budget
podDisruptionBudget:
  enabled: true
  minAvailable: 2

# Anti-affinity rules
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchExpressions:
            - key: app.kubernetes.io/name
              operator: In
              values:
                - nova-forge
        topologyKey: kubernetes.io/hostname

# Topology spread constraints
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
```

### 4. Security Hardening

```yaml
# Pod security context
podSecurityContext:
  runAsNonRoot: true
  runAsUser: 1000
  fsGroup: 1000
  seccompProfile:
    type: RuntimeDefault

# Container security context
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
  readOnlyRootFilesystem: true

# Network policies
networkPolicy:
  enabled: true
  policyTypes:
    - Ingress
    - Egress
```

### 5. Monitoring and Observability

```yaml
# Enable Prometheus metrics
monitoring:
  enabled: true
  prometheus:
    serviceMonitor:
      enabled: true
      interval: 15s

# Enable distributed tracing
tracing:
  enabled: true
  jaeger:
    agent:
      host: jaeger-agent.monitoring

# Enable OpenTelemetry
opentelemetry:
  enabled: true
  endpoint: https://otel-collector:4317
```

## Upgrade Strategies

### 1. Blue-Green Deployment

```bash
# Deploy new version to separate namespace
helm install nova-forge-v2 ./helm/nova-forge \
  --namespace nova-forge-v2 \
  --create-namespace \
  --values values.prod.yaml \
  --set image.tag=v2.0.0

# Test new version
kubectl port-forward -n nova-forge-v2 svc/nova-forge 8080:8000

# Switch traffic (update ingress/service selector)
kubectl patch ingress nova-forge -n nova-forge --type='json' \
  -p='[{"op": "replace", "path": "/spec/rules/0/http/paths/0/backend/service/name", "value":"nova-forge-v2"}]'

# Clean up old version after validation
helm uninstall nova-forge -n nova-forge
```

### 2. Rolling Update

```bash
# Update with new image
helm upgrade nova-forge ./helm/nova-forge \
  --namespace nova-forge \
  --values values.prod.yaml \
  --set image.tag=v2.0.0 \
  --wait \
  --timeout 10m

# Rollback if needed
helm rollback nova-forge -n nova-forge
```

### 3. Canary Deployment

```bash
# Install Flagger for canary deployments
kubectl apply -k github.com/fluxcd/flagger//kustomize/istio

# Configure canary analysis
cat <<EOF | kubectl apply -f -
apiVersion: flagger.app/v1beta1
kind: Canary
metadata:
  name: nova-forge
  namespace: nova-forge
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: nova-forge
  progressDeadlineSeconds: 60
  service:
    port: 8000
  analysis:
    interval: 1m
    threshold: 5
    maxWeight: 50
    stepWeight: 10
    metrics:
    - name: request-success-rate
      thresholdRange:
        min: 99
      interval: 30s
EOF
```

## Backup and Recovery

### 1. Database Backups

```yaml
# Configure automated backups
backup:
  enabled: true
  schedule: "0 2 * * *"  # Daily at 2 AM
  retention: 30  # Keep 30 days
  s3:
    bucket: nova-forge-backups
    region: us-east-1
    encryption: true
```

### 2. Manual Backup

```bash
# Backup PostgreSQL
kubectl exec -n nova-forge nova-forge-postgresql-0 -- \
  pg_dump -U nova_prod nova_forge | gzip > backup-$(date +%Y%m%d).sql.gz

# Backup persistent volumes
kubectl get pvc -n nova-forge -o yaml > pvc-backup.yaml
```

### 3. Disaster Recovery

```bash
# Restore from backup
gunzip < backup-20240101.sql.gz | kubectl exec -i -n nova-forge nova-forge-postgresql-0 -- \
  psql -U nova_prod nova_forge

# Restore PVCs
kubectl apply -f pvc-backup.yaml
```

## Troubleshooting

### Common Issues

#### 1. Pod Crashes

```bash
# Check pod status
kubectl get pods -n nova-forge
kubectl describe pod <pod-name> -n nova-forge
kubectl logs <pod-name> -n nova-forge --previous
```

#### 2. Resource Constraints

```bash
# Check resource usage
kubectl top nodes
kubectl top pods -n nova-forge

# Increase resources
helm upgrade nova-forge ./helm/nova-forge \
  --namespace nova-forge \
  --set resources.requests.memory=1Gi \
  --set resources.limits.memory=2Gi
```

#### 3. Network Issues

```bash
# Test connectivity
kubectl run test-pod --image=busybox -it --rm --restart=Never -- \
  wget -O- http://nova-forge.nova-forge.svc.cluster.local:8000/health

# Check network policies
kubectl get networkpolicies -n nova-forge
kubectl describe networkpolicy nova-forge -n nova-forge
```

#### 4. Database Connection

```bash
# Test PostgreSQL connection
kubectl run -it --rm debug --image=postgres:15 --restart=Never -- \
  psql -h nova-forge-postgresql -U nova_prod -d nova_forge

# Check Redis connection
kubectl run -it --rm debug --image=redis:7 --restart=Never -- \
  redis-cli -h nova-forge-redis-master ping
```

## Performance Optimization

### 1. Database Tuning

```yaml
postgresql:
  primary:
    extraEnvVars:
      - name: POSTGRESQL_MAX_CONNECTIONS
        value: "200"
      - name: POSTGRESQL_SHARED_BUFFERS
        value: "256MB"
      - name: POSTGRESQL_EFFECTIVE_CACHE_SIZE
        value: "1GB"
```

### 2. Redis Optimization

```yaml
redis:
  master:
    extraFlags:
      - --maxmemory 2gb
      - --maxmemory-policy allkeys-lru
      - --save ""  # Disable persistence for cache-only usage
```

### 3. Application Tuning

```yaml
config:
  orchestration:
    maxConcurrentTasks: 20
    taskTimeout: 3600
  rateLimit:
    requests: 1000
    window: 60
```

## Compliance and Auditing

### 1. Enable Audit Logging

```yaml
features:
  audit: true

# Configure audit log retention
persistence:
  enabled: true
  size: 50Gi  # Ensure sufficient space for audit logs
```

### 2. Security Scanning

```bash
# Scan for vulnerabilities
helm template nova-forge ./helm/nova-forge | kubectl score -
trivy image nova-forge/orchestrator:latest

# Check RBAC permissions
kubectl auth can-i --list --as system:serviceaccount:nova-forge:nova-forge
```

### 3. Compliance Checks

```bash
# CIS Kubernetes Benchmark
kube-bench run --targets node,master,etcd,policies

# Network Policy validation
kubectl get netpol -A -o yaml | conftest verify -
```

## Maintenance Operations

### 1. Certificate Renewal

```bash
# Check certificate expiration
kubectl get certificate -n nova-forge
kubectl describe certificate nova-forge-tls -n nova-forge

# Force renewal
kubectl delete secret nova-forge-tls -n nova-forge
kubectl annotate certificate nova-forge-tls -n nova-forge \
  cert-manager.io/issue-temporary-certificate="true"
```

### 2. Node Maintenance

```bash
# Drain node for maintenance
kubectl drain <node-name> --ignore-daemonsets --delete-emptydir-data

# Uncordon after maintenance
kubectl uncordon <node-name>
```

### 3. Cleanup Operations

```bash
# Remove completed jobs
kubectl delete jobs -n nova-forge --field-selector status.successful=1

# Clean up evicted pods
kubectl delete pods -n nova-forge --field-selector status.phase=Evicted

# Prune unused images
kubectl get nodes -o json | jq -r '.items[].metadata.name' | \
  xargs -I {} kubectl debug node/{} -it --image=busybox -- \
  sh -c "crictl rmi --prune"
```

## Multi-Cluster Deployment

### 1. GitOps with ArgoCD

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: nova-forge
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/nova-forge/helm-charts
    targetRevision: HEAD
    path: charts/nova-forge
    helm:
      valueFiles:
        - values.prod.yaml
  destination:
    server: https://kubernetes.default.svc
    namespace: nova-forge
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
```

### 2. Multi-Region Setup

```bash
# Deploy to multiple regions
for region in us-east-1 eu-west-1 ap-southeast-1; do
  kubectl config use-context $region
  helm install nova-forge ./helm/nova-forge \
    --namespace nova-forge \
    --create-namespace \
    --values values.prod.yaml \
    --set global.region=$region
done
```

## Cost Optimization

### 1. Spot Instances

```yaml
nodeSelector:
  node.kubernetes.io/lifecycle: spot

tolerations:
  - key: node.kubernetes.io/lifecycle
    operator: Equal
    value: spot
    effect: NoSchedule
```

### 2. Resource Right-Sizing

```bash
# Install VPA
kubectl apply -f https://github.com/kubernetes/autoscaler/releases/latest/download/vpa.yaml

# Create VPA for Nova Forge
cat <<EOF | kubectl apply -f -
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: nova-forge-vpa
  namespace: nova-forge
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: nova-forge
  updatePolicy:
    updateMode: "Auto"
EOF
```

## Conclusion

Following these best practices ensures:
- Reliable and scalable deployments
- Enhanced security posture
- Optimal performance
- Easy maintenance and troubleshooting
- Cost-effective resource utilization

For additional support, consult the [Nova Forge documentation](https://docs.nova-forge.io) or open an issue on [GitHub](https://github.com/nova-forge/nova-forge/issues).