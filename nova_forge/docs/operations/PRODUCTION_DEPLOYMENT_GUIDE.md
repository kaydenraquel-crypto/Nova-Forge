# Nova Forge Production Deployment Guide

## Overview

This guide provides comprehensive instructions for deploying Nova Forge to production with enterprise-grade operational capabilities including PostgreSQL, Redis-backed sessions, monitoring, and security hardening.

## Prerequisites

### Infrastructure Requirements

- **Kubernetes cluster** (1.24+) with:
  - At least 3 worker nodes
  - 16GB RAM and 8 CPU cores minimum per node
  - 100GB persistent storage
  - Load balancer support
- **PostgreSQL** 15+ (managed service recommended)
- **Redis** 7+ (managed service recommended)
- **Docker registry** access (GitHub Container Registry configured)
- **Monitoring stack** (Prometheus, Grafana, AlertManager)

### Security Requirements

- TLS certificates for all endpoints
- Network policies and firewall rules
- Service mesh (optional but recommended)
- Secret management system (Kubernetes secrets or external vault)

### Access Requirements

- Kubernetes cluster admin access
- Database admin credentials
- DNS management access
- Container registry push/pull access

## Phase 1: Database Setup

### PostgreSQL Configuration

1. **Create Production Database**
   ```bash
   # Connect to PostgreSQL as admin
   psql -h your-postgres-host -U postgres

   # Create database and user
   CREATE DATABASE nova_forge_prod;
   CREATE USER nova_forge_user WITH ENCRYPTED PASSWORD 'your-secure-password';
   GRANT ALL PRIVILEGES ON DATABASE nova_forge_prod TO nova_forge_user;
   GRANT ALL ON SCHEMA public TO nova_forge_user;
   ```

2. **Configure Connection Pooling** (if using PgBouncer)
   ```ini
   [databases]
   nova_forge_prod = host=postgres-server port=5432 dbname=nova_forge_prod

   [pgbouncer]
   pool_mode = transaction
   default_pool_size = 20
   max_client_conn = 100
   ```

3. **Run Database Migration**
   ```bash
   cd backend/forge_orchestrator
   python migrate_to_postgresql.py \
     --source sqlite:///./nova_forge.db \
     --target postgresql://nova_forge_user:password@postgres-host:5432/nova_forge_prod
   ```

4. **Seed roles and bootstrap admin (optional):**
   ```bash
   cd backend/forge_orchestrator
   python -m forge_orchestrator.db.seed_roles_admin --auto-migrate --admin-email nova.admin@yourdomain.com --admin-password "super-secure-password"
   ```
   Provide the admin password via a secure secret store in automated pipelines. Omit the `--admin-*` flags to seed only the built-in RBAC roles.

### Redis Configuration

1. **Configure Redis for Sessions**
   ```bash
   # Redis configuration for production
   redis-cli CONFIG SET maxmemory 1gb
   redis-cli CONFIG SET maxmemory-policy allkeys-lru
   redis-cli CONFIG SET save "900 1 300 10 60 10000"
   ```

2. **Set up Redis Authentication**
   ```bash
   redis-cli CONFIG SET requirepass your-redis-password
   ```

## Phase 2: Kubernetes Deployment

### 1. Create Namespace and Secrets

```bash
# Create namespace
kubectl apply -f k8s/production/namespace.yaml

# Create secrets (replace with actual values)
kubectl create secret generic nova-forge-secrets \
  --namespace=nova-forge-prod \
  --from-literal=FORGE_DATABASE_URL="postgresql://nova_forge_user:password@postgres-host:5432/nova_forge_prod" \
  --from-literal=FORGE_REDIS_URL="redis://:redis-password@redis-host:6379/0" \
  --from-literal=JWT_SECRET_KEY="your-32-char-jwt-secret-key-here" \
  --from-literal=JWT_REFRESH_SECRET_KEY="your-32-char-refresh-secret-here" \
  --from-literal=FORGE_BOOTSTRAP_ADMIN_EMAIL="nova.admin@yourdomain.com" \
  --from-literal=FORGE_BOOTSTRAP_ADMIN_USERNAME="nova-admin"
```

Set the bootstrap admin password via your secret manager (for example `FORGE_BOOTSTRAP_ADMIN_PASSWORD`) and reference it from the deployment manifests rather than committing it to git.

# Create container registry secret
kubectl create secret docker-registry github-registry-secret \
  --namespace=nova-forge-prod \
  --docker-server=ghcr.io \
  --docker-username=your-github-username \
  --docker-password=your-github-token
```

### 2. Deploy Application

```bash
# Apply configuration
kubectl apply -f k8s/production/configmap.yaml

# Deploy application
kubectl apply -f k8s/production/deployment.yaml
kubectl apply -f k8s/production/service.yaml
kubectl apply -f k8s/production/hpa.yaml

# Check deployment status
kubectl get pods -n nova-forge-prod
kubectl get services -n nova-forge-prod
```

### 3. Configure Ingress

```yaml
# ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: nova-forge-ingress
  namespace: nova-forge-prod
  annotations:
    kubernetes.io/ingress.class: nginx
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
spec:
  tls:
  - hosts:
    - nova-forge.yourdomain.com
    secretName: nova-forge-tls
  rules:
  - host: nova-forge.yourdomain.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: nova-forge-backend-service
            port:
              number: 80
```

```bash
kubectl apply -f ingress.yaml
```

## Phase 3: Monitoring Setup

### 1. Deploy Prometheus Stack

```bash
# Add Helm repositories
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

# Install Prometheus Operator
helm install prometheus prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace \
  --values infrastructure/monitoring/prometheus-values.yaml
```

### 2. Configure Grafana Dashboards

```bash
# Import Nova Forge dashboards
kubectl create configmap nova-forge-dashboard \
  --namespace monitoring \
  --from-file=infrastructure/monitoring/stack/grafana/dashboards/nova-forge-overview.json

# Label for auto-discovery
kubectl label configmap nova-forge-dashboard \
  --namespace monitoring \
  grafana_dashboard=1
```

### 3. Set up AlertManager

```yaml
# alertmanager-config.yaml
global:
  smtp_smarthost: 'smtp.yourdomain.com:587'
  smtp_from: 'nova-forge-alerts@yourdomain.com'

route:
  group_by: ['alertname']
  group_wait: 10s
  group_interval: 10s
  repeat_interval: 1h
  receiver: 'web.hook'

receivers:
- name: 'web.hook'
  email_configs:
  - to: 'ops-team@yourdomain.com'
    subject: 'Nova Forge Alert: {{ .GroupLabels.alertname }}'
    body: |
      {{ range .Alerts }}
      Alert: {{ .Annotations.summary }}
      Description: {{ .Annotations.description }}
      {{ end }}
```

## Phase 4: Security Hardening

### 1. Network Policies

```yaml
# network-policy.yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: nova-forge-network-policy
  namespace: nova-forge-prod
spec:
  podSelector:
    matchLabels:
      app: nova-forge-backend
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          name: ingress-nginx
    ports:
    - protocol: TCP
      port: 8000
  egress:
  - to: []
    ports:
    - protocol: TCP
      port: 5432  # PostgreSQL
    - protocol: TCP
      port: 6379  # Redis
    - protocol: TCP
      port: 443   # HTTPS
    - protocol: TCP
      port: 53    # DNS
    - protocol: UDP
      port: 53    # DNS
```

### 2. Pod Security Standards

```yaml
# pod-security-policy.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: nova-forge-prod
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

## Phase 5: Backup and Disaster Recovery

### 1. Database Backups

```bash
# Create backup script
cat > backup-database.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/backups/postgres"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="nova_forge_backup_${TIMESTAMP}.sql"

pg_dump -h postgres-host -U nova_forge_user nova_forge_prod > "${BACKUP_DIR}/${BACKUP_FILE}"
gzip "${BACKUP_DIR}/${BACKUP_FILE}"

# Keep only last 7 days of backups
find "${BACKUP_DIR}" -name "nova_forge_backup_*.sql.gz" -mtime +7 -delete
EOF

# Schedule via cron
0 2 * * * /usr/local/bin/backup-database.sh
```

### 2. Redis Persistence

```bash
# Configure Redis persistence
redis-cli CONFIG SET save "900 1 300 10 60 10000"
redis-cli CONFIG SET appendonly yes
redis-cli CONFIG SET appendfsync everysec
```

### 3. Application State Backup

```bash
# Backup Kubernetes resources
kubectl get all -n nova-forge-prod -o yaml > nova-forge-k8s-backup.yaml
kubectl get secrets -n nova-forge-prod -o yaml > nova-forge-secrets-backup.yaml
kubectl get configmaps -n nova-forge-prod -o yaml > nova-forge-config-backup.yaml
```

## Phase 6: Validation and Testing

### 1. Health Checks

```bash
# Check all services are running
kubectl get pods -n nova-forge-prod
kubectl get services -n nova-forge-prod
kubectl get ingress -n nova-forge-prod

# Test application endpoints
curl -f https://nova-forge.yourdomain.com/health
curl -f https://nova-forge.yourdomain.com/api/health

# Check database connectivity
kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
  python -c "from forge_orchestrator.persistence import create_engine_from_settings; create_engine_from_settings().connect().execute('SELECT 1')"
```

### 2. Load Testing

```bash
# Install load testing tools
pip install locust

# Run load tests
locust -f tests/load/locustfile.py --host=https://nova-forge.yourdomain.com
```

### 3. Security Testing

```bash
# Run security scans
docker run --rm -v $(pwd):/zap/wrk/:rw \
  -t owasp/zap2docker-stable zap-baseline.py \
  -t https://nova-forge.yourdomain.com

# Test authentication
curl -X POST https://nova-forge.yourdomain.com/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"test","password":"invalid"}'
```

## Phase 7: Go-Live Checklist

### Pre-Deployment

- [ ] All infrastructure provisioned and configured
- [ ] Database migration completed successfully
- [ ] Redis cluster operational with persistence
- [ ] SSL certificates valid and configured
- [ ] DNS records pointing to production
- [ ] Monitoring and alerting configured
- [ ] Backup systems tested and operational
- [ ] Security scans passed
- [ ] Load testing completed
- [ ] Disaster recovery procedures documented

### Deployment

- [ ] Deploy application to production namespace
- [ ] Verify all pods are running and healthy
- [ ] Test all application endpoints
- [ ] Verify database connectivity and operations
- [ ] Test authentication and authorization
- [ ] Validate monitoring dashboards showing metrics
- [ ] Confirm alerts are being generated and delivered
- [ ] Test backup and restore procedures

### Post-Deployment

- [ ] Monitor application performance for 24 hours
- [ ] Verify no security violations in logs
- [ ] Confirm all integrations working correctly
- [ ] Document any issues and resolutions
- [ ] Update operational procedures
- [ ] Train operations team on new procedures

## Troubleshooting

### Common Issues

1. **Database Connection Failures**
   ```bash
   # Check database connectivity
   kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     pg_isready -h postgres-host -p 5432

   # Check connection pool
   kubectl logs deploy/nova-forge-backend -n nova-forge-prod | grep -i "database"
   ```

2. **Redis Connection Issues**
   ```bash
   # Test Redis connectivity
   kubectl exec -it deploy/nova-forge-backend -n nova-forge-prod -- \
     redis-cli -h redis-host -p 6379 ping

   # Check session storage
   kubectl logs deploy/nova-forge-backend -n nova-forge-prod | grep -i "redis"
   ```

3. **Authentication Problems**
   ```bash
   # Check JWT configuration
   kubectl get secret nova-forge-secrets -n nova-forge-prod -o yaml

   # Verify token generation
   kubectl logs deploy/nova-forge-backend -n nova-forge-prod | grep -i "jwt"
   ```

4. **Performance Issues**
   ```bash
   # Check resource usage
   kubectl top pods -n nova-forge-prod
   kubectl top nodes

   # Review HPA status
   kubectl get hpa -n nova-forge-prod
   ```

### Emergency Procedures

1. **Scale Down for Maintenance**
   ```bash
   kubectl scale deployment nova-forge-backend --replicas=0 -n nova-forge-prod
   ```

2. **Emergency Rollback**
   ```bash
   kubectl rollout undo deployment/nova-forge-backend -n nova-forge-prod
   kubectl rollout status deployment/nova-forge-backend -n nova-forge-prod
   ```

3. **Database Emergency Restore**
   ```bash
   gunzip -c /backups/postgres/nova_forge_backup_YYYYMMDD_HHMMSS.sql.gz | \
     psql -h postgres-host -U nova_forge_user nova_forge_prod
   ```

## Maintenance Procedures

### Regular Maintenance Tasks

1. **Weekly**
   - Review monitoring dashboards
   - Check backup success
   - Review security logs
   - Update dependencies if needed

2. **Monthly**
   - Rotate secrets and certificates
   - Review and update security policies
   - Performance tuning based on metrics
   - Disaster recovery testing

3. **Quarterly**
   - Security audit and penetration testing
   - Capacity planning review
   - Update disaster recovery procedures
   - Team training on new procedures

## Support and Escalation

### Primary Contacts

- **Operations Team**: ops-team@yourdomain.com
- **Development Team**: dev-team@yourdomain.com
- **Security Team**: security-team@yourdomain.com

### Escalation Matrix

1. **Level 1**: Operations team handles routine issues
2. **Level 2**: Development team for application issues
3. **Level 3**: Architecture team for complex technical issues
4. **Level 4**: External vendor support as needed

### Emergency Contact Procedures

For critical production issues:
1. Immediate notification via on-call system
2. Create incident in ticketing system
3. Initiate incident response procedures
4. Update stakeholders every 30 minutes during active incidents