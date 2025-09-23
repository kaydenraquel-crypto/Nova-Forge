# Nova Forge Security Framework - Environment Setup Guide

**Security Engineering Agent - Critical Security Fixes Phase 3 Prep**

This document provides comprehensive instructions for setting up the Nova Forge security framework, including all security hardening components, monitoring systems, and compliance tools.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Security Infrastructure Setup](#security-infrastructure-setup)
3. [HashiCorp Vault Deployment](#hashicorp-vault-deployment)
4. [Container Security Hardening](#container-security-hardening)
5. [Network Security Implementation](#network-security-implementation)
6. [Runtime Security Monitoring](#runtime-security-monitoring)
7. [Credential Management](#credential-management)
8. [Security Validation](#security-validation)
9. [Monitoring and Alerting](#monitoring-and-alerting)
10. [Compliance and Audit](#compliance-and-audit)
11. [Troubleshooting](#troubleshooting)

## Prerequisites

### Required Tools and Dependencies

```bash
# Kubernetes cluster with version 1.24+
kubectl version --client

# Helm 3.x
helm version

# Docker with buildkit support
docker version

# Security scanning tools
docker pull aquasec/trivy:latest
docker pull owasp/zap2docker-stable

# HashiCorp Vault CLI
vault version

# Falco CLI (for runtime security)
falco --version

# OpenSSL for certificate generation
openssl version
```

### Cluster Requirements

- **Kubernetes Version**: 1.24 or higher
- **Pod Security Standards**: Enabled
- **Network Policies**: Supported CNI (Calico, Cilium, or similar)
- **Storage**: Dynamic provisioning with encryption support
- **RBAC**: Enabled
- **Admission Controllers**: ValidatingAdmissionWebhook, MutatingAdmissionWebhook

### Resource Requirements

| Component | CPU | Memory | Storage |
|-----------|-----|--------|---------|
| Vault Cluster (3 nodes) | 1.5 CPU | 3 Gi | 30 Gi |
| Falco DaemonSet | 0.5 CPU | 1 Gi | 5 Gi |
| Security Scanners | 2 CPU | 4 Gi | 20 Gi |
| Rate Limiting Service | 1 CPU | 2 Gi | 5 Gi |
| **Total** | **5 CPU** | **10 Gi** | **60 Gi** |

## Security Infrastructure Setup

### 1. Create Security Namespaces

```bash
# Create security-related namespaces
kubectl apply -f - <<EOF
apiVersion: v1
kind: Namespace
metadata:
  name: vault-system
  labels:
    name: vault-system
    security.nova-forge/managed: "true"
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: v1
kind: Namespace
metadata:
  name: security-system
  labels:
    name: security-system
    security.nova-forge/managed: "true"
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: v1
kind: Namespace
metadata:
  name: monitoring-system
  labels:
    name: monitoring-system
    security.nova-forge/managed: "true"
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
EOF
```

### 2. Install Security Controllers

```bash
# Install Gatekeeper for policy enforcement
helm repo add gatekeeper https://open-policy-agent.github.io/gatekeeper/charts
helm install gatekeeper gatekeeper/gatekeeper \
  --namespace gatekeeper-system \
  --create-namespace \
  --set replicas=3 \
  --set audit.replicas=2

# Install cert-manager for certificate management
helm repo add jetstack https://charts.jetstack.io
helm install cert-manager jetstack/cert-manager \
  --namespace cert-manager \
  --create-namespace \
  --version v1.13.0 \
  --set installCRDs=true
```

## HashiCorp Vault Deployment

### 1. Install Vault Operator

```bash
# Add HashiCorp Helm repository
helm repo add hashicorp https://helm.releases.hashicorp.com
helm repo update

# Install Vault with high availability
helm install vault hashicorp/vault \
  --namespace vault-system \
  --create-namespace \
  --values - <<EOF
server:
  ha:
    enabled: true
    replicas: 3
    raft:
      enabled: true
  ingress:
    enabled: true
    hosts:
    - host: vault.nova-forge.local
  ui:
    enabled: true
    serviceType: ClusterIP
injector:
  enabled: true
  image:
    repository: hashicorp/vault-k8s
    tag: 1.3.1
EOF
```

### 2. Initialize and Configure Vault

```bash
# Initialize Vault
kubectl exec -n vault-system vault-0 -- vault operator init \
  -key-shares=5 \
  -key-threshold=3 \
  -format=json > vault-init-keys.json

# Unseal Vault (repeat for all pods)
for i in {0..2}; do
  kubectl exec -n vault-system vault-$i -- vault operator unseal $(jq -r .unseal_keys_b64[0] vault-init-keys.json)
  kubectl exec -n vault-system vault-$i -- vault operator unseal $(jq -r .unseal_keys_b64[1] vault-init-keys.json)
  kubectl exec -n vault-system vault-$i -- vault operator unseal $(jq -r .unseal_keys_b64[2] vault-init-keys.json)
done

# Configure Vault for Nova Forge
export VAULT_ADDR="https://vault.nova-forge.local"
export VAULT_TOKEN=$(jq -r .root_token vault-init-keys.json)

# Enable audit logging
vault audit enable file file_path=/vault/audit/audit.log

# Enable secret engines
vault secrets enable -path=nova-forge kv-v2
vault secrets enable -path=database database
vault secrets enable transit
vault secrets enable pki

# Configure authentication methods
vault auth enable kubernetes
vault auth enable ldap
```

### 3. Apply Vault Policies

```bash
# Apply the comprehensive Vault policies
kubectl apply -f security/hardening/vault/vault_policies.hcl
```

## Container Security Hardening

### 1. Apply Pod Security Standards

```bash
# Apply Pod Security Standards configuration
kubectl apply -f security/hardening/container/pod_security_standards.yaml

# Verify Pod Security Standards are enforced
kubectl get namespace nova-forge -o yaml | grep pod-security
```

### 2. Deploy Security Contexts

```bash
# Apply security context templates
kubectl apply -f security/hardening/container/security_contexts.yaml

# Validate security contexts
kubectl get pods -A -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.securityContext.runAsUser}{"\n"}{end}' | grep -v "<no value>"
```

### 3. Install Falco for Runtime Security

```bash
# Add Falco Helm repository
helm repo add falcosecurity https://falcosecurity.github.io/charts
helm repo update

# Install Falco with custom rules
helm install falco falcosecurity/falco \
  --namespace security-system \
  --create-namespace \
  --set falco.grpc.enabled=true \
  --set falco.grpcOutput.enabled=true \
  --set auditLog.enabled=true \
  --set customRules.nova-forge-rules.yaml="$(cat security/hardening/container/falco_rules.yaml)"

# Verify Falco is running
kubectl get pods -n security-system -l app.kubernetes.io/name=falco
```

## Network Security Implementation

### 1. Apply Network Policies

```bash
# Apply comprehensive network policies
kubectl apply -f security/hardening/network/network_policies.yaml

# Verify network policies are created
kubectl get networkpolicies -A
```

### 2. Deploy Rate Limiting

```bash
# Apply rate limiting configuration
kubectl apply -f security/hardening/network/rate_limiting.yaml

# Verify rate limiting service is running
kubectl get pods -n nova-forge -l app.kubernetes.io/name=rate-limit-service
```

### 3. Configure API Security Headers

```bash
# Deploy the API security headers middleware
# This is integrated into your application deployment

# Example deployment with security headers
kubectl apply -f - <<EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nova-forge-backend-secure
  namespace: nova-forge
spec:
  replicas: 3
  selector:
    matchLabels:
      app: nova-forge-backend
  template:
    metadata:
      labels:
        app: nova-forge-backend
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 1001
        fsGroup: 1001
      containers:
      - name: backend
        image: nova-forge/backend:latest
        env:
        - name: SECURITY_HEADERS_ENABLED
          value: "true"
        - name: RATE_LIMITING_ENABLED
          value: "true"
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop: ["ALL"]
EOF
```

## Runtime Security Monitoring

### 1. Configure Security Monitoring

```bash
# Deploy security monitoring stack
kubectl apply -f - <<EOF
apiVersion: v1
kind: ConfigMap
metadata:
  name: security-monitoring-config
  namespace: monitoring-system
data:
  prometheus.yml: |
    global:
      scrape_interval: 15s
    rule_files:
      - "/etc/prometheus/rules/*.yml"
    scrape_configs:
    - job_name: 'falco'
      static_configs:
      - targets: ['falco.security-system:8765']
    - job_name: 'vault'
      static_configs:
      - targets: ['vault.vault-system:8200']
    - job_name: 'rate-limiter'
      static_configs:
      - targets: ['rate-limit-service.nova-forge:6070']
EOF
```

### 2. Set Up Security Alerts

```bash
# Apply security alerting rules
kubectl apply -f - <<EOF
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: security-alerts
  namespace: monitoring-system
spec:
  groups:
  - name: security
    rules:
    - alert: SecurityViolation
      expr: increase(falco_events_total[5m]) > 0
      for: 0m
      labels:
        severity: critical
      annotations:
        summary: "Security violation detected by Falco"
    - alert: VaultSealed
      expr: vault_core_unsealed == 0
      for: 1m
      labels:
        severity: critical
      annotations:
        summary: "Vault is sealed"
    - alert: HighRateLimitHits
      expr: rate(rate_limit_total[5m]) > 10
      for: 2m
      labels:
        severity: warning
      annotations:
        summary: "High rate of rate limit violations"
EOF
```

## Credential Management

### 1. Create Secret Management Templates

```bash
# Create a secret template for database credentials
kubectl apply -f - <<EOF
apiVersion: v1
kind: Secret
metadata:
  name: database-credentials-template
  namespace: nova-forge
  annotations:
    vault.hashicorp.com/agent-inject: "true"
    vault.hashicorp.com/role: "nova-forge-backend"
    vault.hashicorp.com/agent-inject-secret-database: "database/creds/nova-forge-backend"
type: Opaque
stringData:
  username: ""
  password: ""
  host: "nova-forge-database"
  port: "5432"
  database: "nova_forge"
EOF
```

### 2. Run Credential Removal Script

```bash
# Execute the credential removal automation
chmod +x security/automation/credential_removal_script.sh
./security/automation/credential_removal_script.sh

# Review the scan results
cat security/reports/credential_scan_summary.txt
```

## Security Validation

### 1. Run Security Validation Scanner

```bash
# Execute comprehensive security validation
python3 security/automation/security_validation.py /path/to/nova-forge \
  --output security/reports/security_validation_results.json \
  --format json

# Review security findings
jq '.statistics' security/reports/security_validation_results.json
```

### 2. Perform Container Security Scans

```bash
# Scan container images for vulnerabilities
for image in $(kubectl get pods -A -o jsonpath='{range .items[*]}{.spec.containers[*].image}{"\n"}{end}' | sort -u); do
  echo "Scanning $image"
  trivy image --severity HIGH,CRITICAL $image
done

# Generate security report
trivy image --format json --output security/reports/container_scan_results.json nova-forge/backend:latest
```

## Monitoring and Alerting

### 1. Deploy Security Dashboard

```bash
# Create Grafana dashboard for security metrics
kubectl apply -f - <<EOF
apiVersion: v1
kind: ConfigMap
metadata:
  name: security-dashboard
  namespace: monitoring-system
data:
  security-dashboard.json: |
    {
      "dashboard": {
        "title": "Nova Forge Security Dashboard",
        "panels": [
          {
            "title": "Security Events",
            "type": "graph",
            "targets": [
              {
                "expr": "rate(falco_events_total[5m])",
                "legendFormat": "{{priority}}"
              }
            ]
          },
          {
            "title": "Rate Limiting",
            "type": "graph",
            "targets": [
              {
                "expr": "rate(rate_limit_total[5m])",
                "legendFormat": "Rate Limited Requests"
              }
            ]
          }
        ]
      }
    }
EOF
```

### 2. Configure Alerting Channels

```bash
# Configure alert manager for security alerts
kubectl apply -f - <<EOF
apiVersion: v1
kind: ConfigMap
metadata:
  name: alertmanager-security-config
  namespace: monitoring-system
data:
  alertmanager.yml: |
    global:
      slack_api_url: 'YOUR_SLACK_WEBHOOK_URL'
    route:
      group_by: ['alertname', 'severity']
      group_wait: 10s
      group_interval: 10s
      repeat_interval: 1h
      receiver: 'security-team'
      routes:
      - match:
          severity: critical
        receiver: 'security-team-urgent'
    receivers:
    - name: 'security-team'
      slack_configs:
      - channel: '#security-alerts'
        title: 'Nova Forge Security Alert'
        text: '{{ range .Alerts }}{{ .Annotations.summary }}{{ end }}'
    - name: 'security-team-urgent'
      slack_configs:
      - channel: '#security-critical'
        title: 'URGENT: Nova Forge Security Alert'
        text: '{{ range .Alerts }}{{ .Annotations.summary }}{{ end }}'
EOF
```

## Compliance and Audit

### 1. Enable Audit Logging

```bash
# Configure Kubernetes audit logging
kubectl apply -f - <<EOF
apiVersion: v1
kind: ConfigMap
metadata:
  name: audit-policy
  namespace: kube-system
data:
  audit-policy.yaml: |
    apiVersion: audit.k8s.io/v1
    kind: Policy
    rules:
    - level: Metadata
      namespaces: ["nova-forge", "vault-system", "security-system"]
      resources:
      - group: ""
        resources: ["secrets", "configmaps"]
    - level: RequestResponse
      namespaces: ["nova-forge"]
      resources:
      - group: "apps"
        resources: ["deployments", "statefulsets"]
    - level: Request
      users: ["system:serviceaccount:vault-system:vault"]
      resources:
      - group: ""
        resources: ["secrets"]
EOF
```

### 2. Compliance Reporting

```bash
# Generate compliance report
kubectl apply -f - <<EOF
apiVersion: batch/v1
kind: CronJob
metadata:
  name: compliance-report
  namespace: nova-forge
spec:
  schedule: "0 6 * * 1"  # Weekly on Monday at 6 AM
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: compliance-reporter
            image: nova-forge/compliance-reporter:latest
            command:
            - /bin/sh
            - -c
            - |
              echo "Generating compliance report..."
              python3 /app/generate_compliance_report.py > /reports/compliance-$(date +%Y%m%d).json
              echo "Compliance report generated"
            volumeMounts:
            - name: reports
              mountPath: /reports
          volumes:
          - name: reports
            persistentVolumeClaim:
              claimName: compliance-reports
          restartPolicy: OnFailure
EOF
```

## Troubleshooting

### Common Issues and Solutions

#### 1. Vault Pods Not Starting

```bash
# Check pod status
kubectl get pods -n vault-system

# Check logs
kubectl logs -n vault-system vault-0

# Common fixes:
# - Ensure storage class exists and is default
# - Check RBAC permissions
# - Verify TLS certificates
```

#### 2. Network Policies Blocking Traffic

```bash
# Test network connectivity
kubectl run netshoot --rm -i --tty --image nicolaka/netshoot -- /bin/bash

# Inside the pod, test connectivity
nslookup vault.vault-system.svc.cluster.local
curl -v https://vault.vault-system:8200/v1/sys/health

# Debug network policies
kubectl describe networkpolicy -n nova-forge
```

#### 3. Falco Not Detecting Events

```bash
# Check Falco status
kubectl get pods -n security-system -l app.kubernetes.io/name=falco

# Check Falco logs
kubectl logs -n security-system -l app.kubernetes.io/name=falco

# Test Falco rules
kubectl exec -n security-system falco-xxx -- cat /etc/falco/falco_rules.yaml
```

#### 4. Rate Limiting Not Working

```bash
# Check rate limit service
kubectl get pods -n nova-forge -l app.kubernetes.io/name=rate-limit-service

# Test rate limiting
for i in {1..10}; do curl -w "%{http_code}\n" -o /dev/null -s http://your-api-endpoint/; done

# Check Redis connectivity
kubectl exec -n nova-forge deploy/rate-limit-service -- redis-cli -h nova-forge-redis ping
```

### Security Validation Checklist

- [ ] All hardcoded credentials removed
- [ ] Vault cluster operational and sealed
- [ ] Pod Security Standards enforced
- [ ] Network policies applied and tested
- [ ] Falco runtime monitoring active
- [ ] Rate limiting functional
- [ ] Security headers configured
- [ ] Audit logging enabled
- [ ] Compliance reporting scheduled
- [ ] Security alerts configured
- [ ] Emergency access procedures documented

### Emergency Procedures

#### Break-Glass Access

1. Enable emergency network policy:
   ```bash
   kubectl patch networkpolicy emergency-access-policy -n nova-forge -p '{"metadata":{"labels":{"security.nova-forge/enabled":"true"}}}'
   ```

2. Create emergency pod with elevated privileges:
   ```bash
   kubectl apply -f security/emergency/debug-pod.yaml
   ```

3. Access Vault in emergency:
   ```bash
   vault operator generate-root -init
   vault operator generate-root -nonce=<nonce> <unseal_key>
   ```

For additional support, contact the Security Engineering team or refer to the detailed runbooks in the `security/runbooks/` directory.

## Next Steps

After completing this setup:

1. **Phase 3 Implementation**: Begin advanced threat detection and zero-trust architecture
2. **Security Training**: Conduct team training on new security procedures
3. **Penetration Testing**: Schedule comprehensive security assessment
4. **Documentation**: Update operational runbooks and incident response procedures
5. **Continuous Improvement**: Establish regular security review cycles

This security framework provides enterprise-grade protection for the Nova Forge platform while maintaining operational efficiency and compliance requirements.