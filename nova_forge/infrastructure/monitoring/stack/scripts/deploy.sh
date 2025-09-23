#!/bin/bash

# Nova Forge Monitoring Stack - Deployment Script
# Automated deployment of comprehensive monitoring infrastructure

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STACK_DIR="$(dirname "$SCRIPT_DIR")"
NAMESPACE="nova-forge-monitoring"
RELEASE_NAME="nova-forge-monitoring"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."

    # Check if kubectl is installed
    if ! command -v kubectl &> /dev/null; then
        log_error "kubectl is not installed or not in PATH"
        exit 1
    fi

    # Check if helm is installed
    if ! command -v helm &> /dev/null; then
        log_error "helm is not installed or not in PATH"
        exit 1
    fi

    # Check if docker is installed
    if ! command -v docker &> /dev/null; then
        log_error "docker is not installed or not in PATH"
        exit 1
    fi

    # Check kubectl connectivity
    if ! kubectl cluster-info &> /dev/null; then
        log_error "Cannot connect to Kubernetes cluster"
        exit 1
    fi

    log_success "Prerequisites check completed"
}

# Create namespace
create_namespace() {
    log_info "Creating monitoring namespace..."

    kubectl apply -f "$STACK_DIR/deployments/k8s/monitoring-namespace.yaml"

    log_success "Namespace created/updated"
}

# Create ConfigMaps
create_configmaps() {
    log_info "Creating configuration ConfigMaps..."

    # Prometheus configuration
    kubectl create configmap prometheus-config \
        --from-file="$STACK_DIR/../production/monitoring/prometheus.yml" \
        --namespace="$NAMESPACE" \
        --dry-run=client -o yaml | kubectl apply -f -

    # Prometheus rules
    kubectl create configmap prometheus-rules \
        --from-file="$STACK_DIR/prometheus/rules/" \
        --namespace="$NAMESPACE" \
        --dry-run=client -o yaml | kubectl apply -f -

    # Grafana configuration
    kubectl create configmap grafana-config \
        --from-file="$STACK_DIR/../production/monitoring/grafana-config/grafana.ini" \
        --namespace="$NAMESPACE" \
        --dry-run=client -o yaml | kubectl apply -f -

    # Grafana datasources
    kubectl create configmap grafana-datasources \
        --from-file="$STACK_DIR/grafana/datasources/" \
        --namespace="$NAMESPACE" \
        --dry-run=client -o yaml | kubectl apply -f -

    # Grafana dashboards configuration
    cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: ConfigMap
metadata:
  name: grafana-dashboards-config
  namespace: $NAMESPACE
data:
  dashboards.yaml: |
    apiVersion: 1
    providers:
      - name: 'default'
        orgId: 1
        folder: ''
        type: file
        disableDeletion: false
        updateIntervalSeconds: 10
        allowUiUpdates: true
        options:
          path: /var/lib/grafana/dashboards
EOF

    # Grafana dashboards
    kubectl create configmap grafana-dashboards \
        --from-file="$STACK_DIR/grafana/dashboards/" \
        --namespace="$NAMESPACE" \
        --dry-run=client -o yaml | kubectl apply -f -

    # Loki configuration
    kubectl create configmap loki-config \
        --from-file="$STACK_DIR/loki/config/loki-config.yaml" \
        --namespace="$NAMESPACE" \
        --dry-run=client -o yaml | kubectl apply -f -

    # Promtail configuration
    kubectl create configmap promtail-config \
        --from-file="$STACK_DIR/loki/config/promtail-config.yaml" \
        --namespace="$NAMESPACE" \
        --dry-run=client -o yaml | kubectl apply -f -

    # Jaeger configuration
    kubectl create configmap jaeger-config \
        --from-file="$STACK_DIR/jaeger/config/" \
        --namespace="$NAMESPACE" \
        --dry-run=client -o yaml | kubectl apply -f -

    # Alertmanager configuration
    kubectl create configmap alertmanager-config \
        --from-file="$STACK_DIR/alertmanager/config/alertmanager.yml" \
        --namespace="$NAMESPACE" \
        --dry-run=client -o yaml | kubectl apply -f -

    log_success "ConfigMaps created/updated"
}

# Deploy core monitoring components
deploy_monitoring_stack() {
    log_info "Deploying monitoring stack components..."

    # Deploy Prometheus
    log_info "Deploying Prometheus..."
    kubectl apply -f "$STACK_DIR/deployments/k8s/prometheus-deployment.yaml"

    # Deploy Grafana
    log_info "Deploying Grafana..."
    kubectl apply -f "$STACK_DIR/deployments/k8s/grafana-deployment.yaml"

    # Deploy Alertmanager using Helm
    log_info "Deploying Alertmanager..."
    helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
    helm repo update

    helm upgrade --install alertmanager prometheus-community/alertmanager \
        --namespace "$NAMESPACE" \
        --set configmapReload.enabled=true \
        --set persistence.enabled=true \
        --set persistence.size=10Gi \
        --set resources.requests.cpu=100m \
        --set resources.requests.memory=128Mi \
        --set resources.limits.cpu=200m \
        --set resources.limits.memory=256Mi

    # Deploy Loki using Helm
    log_info "Deploying Loki..."
    helm repo add grafana https://grafana.github.io/helm-charts
    helm repo update

    helm upgrade --install loki grafana/loki-stack \
        --namespace "$NAMESPACE" \
        --set loki.enabled=true \
        --set promtail.enabled=true \
        --set grafana.enabled=false \
        --set prometheus.enabled=false \
        --set loki.persistence.enabled=true \
        --set loki.persistence.size=50Gi

    # Deploy Jaeger using Helm
    log_info "Deploying Jaeger..."
    helm repo add jaegertracing https://jaegertracing.github.io/helm-charts
    helm repo update

    helm upgrade --install jaeger jaegertracing/jaeger \
        --namespace "$NAMESPACE" \
        --set storage.type=elasticsearch \
        --set elasticsearch.deploy=true \
        --set elasticsearch.persistence.enabled=true

    log_success "Core monitoring components deployed"
}

# Build and deploy custom metrics collector
deploy_custom_metrics() {
    log_info "Building and deploying custom metrics collector..."

    # Build Docker image
    cd "$STACK_DIR/custom-metrics"
    docker build -t nova-forge-metrics:latest .

    # Tag for registry (assuming ECR or similar)
    # docker tag nova-forge-metrics:latest your-registry/nova-forge-metrics:latest
    # docker push your-registry/nova-forge-metrics:latest

    # Deploy custom metrics collector
    cat <<EOF | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nova-forge-metrics-collector
  namespace: $NAMESPACE
  labels:
    app: nova-forge-metrics-collector
    component: monitoring
spec:
  replicas: 1
  selector:
    matchLabels:
      app: nova-forge-metrics-collector
  template:
    metadata:
      labels:
        app: nova-forge-metrics-collector
        component: monitoring
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "9200"
    spec:
      containers:
      - name: metrics-collector
        image: nova-forge-metrics:latest
        ports:
        - containerPort: 9200
          name: metrics
        env:
        - name: POSTGRES_HOST
          value: "postgres.nova-forge-prod.svc.cluster.local"
        - name: REDIS_HOST
          value: "redis.nova-forge-prod.svc.cluster.local"
        - name: API_BASE_URL
          value: "http://nova-forge-backend.nova-forge-prod.svc.cluster.local:8080"
        resources:
          requests:
            memory: "256Mi"
            cpu: "100m"
          limits:
            memory: "512Mi"
            cpu: "200m"
---
apiVersion: v1
kind: Service
metadata:
  name: nova-forge-metrics-collector
  namespace: $NAMESPACE
  labels:
    app: nova-forge-metrics-collector
  annotations:
    prometheus.io/scrape: "true"
    prometheus.io/port: "9200"
spec:
  type: ClusterIP
  ports:
  - port: 9200
    targetPort: 9200
    name: metrics
  selector:
    app: nova-forge-metrics-collector
EOF

    log_success "Custom metrics collector deployed"
}

# Setup ingress
setup_ingress() {
    log_info "Setting up ingress for monitoring services..."

    cat <<EOF | kubectl apply -f -
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: monitoring-ingress
  namespace: $NAMESPACE
  annotations:
    kubernetes.io/ingress.class: nginx
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/rewrite-target: /
spec:
  tls:
  - hosts:
    - grafana.novaforge.dev
    - prometheus.novaforge.dev
    - jaeger.novaforge.dev
    secretName: monitoring-tls
  rules:
  - host: grafana.novaforge.dev
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: grafana
            port:
              number: 3000
  - host: prometheus.novaforge.dev
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: prometheus
            port:
              number: 9090
  - host: jaeger.novaforge.dev
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: jaeger-query
            port:
              number: 16686
EOF

    log_success "Ingress configured"
}

# Wait for deployments
wait_for_deployments() {
    log_info "Waiting for deployments to be ready..."

    kubectl wait --for=condition=available --timeout=300s deployment/prometheus -n "$NAMESPACE"
    kubectl wait --for=condition=available --timeout=300s deployment/grafana -n "$NAMESPACE"

    log_success "All deployments are ready"
}

# Verify deployment
verify_deployment() {
    log_info "Verifying deployment..."

    # Check if all pods are running
    kubectl get pods -n "$NAMESPACE"

    # Check services
    kubectl get services -n "$NAMESPACE"

    # Check ingress
    kubectl get ingress -n "$NAMESPACE"

    log_success "Deployment verification completed"
}

# Main deployment function
main() {
    log_info "Starting Nova Forge monitoring stack deployment..."

    check_prerequisites
    create_namespace
    create_configmaps
    deploy_monitoring_stack
    deploy_custom_metrics
    setup_ingress
    wait_for_deployments
    verify_deployment

    log_success "Nova Forge monitoring stack deployment completed!"

    cat <<EOF

Monitoring Stack Access URLs:
- Grafana:     https://grafana.novaforge.dev
- Prometheus:  https://prometheus.novaforge.dev
- Jaeger:      https://jaeger.novaforge.dev

Default Grafana Credentials:
- Username: admin
- Password: adminpassword (Please change immediately!)

Next Steps:
1. Change default Grafana admin password
2. Configure notification channels in Alertmanager
3. Import additional dashboards as needed
4. Set up monitoring for your applications

EOF
}

# Run main function
main "$@"