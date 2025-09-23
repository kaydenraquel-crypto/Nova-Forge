#!/bin/bash

# Nova Forge Monitoring Stack - Cleanup Script
# Remove monitoring stack components

set -euo pipefail

# Configuration
NAMESPACE="nova-forge-monitoring"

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

# Confirmation prompt
confirm_cleanup() {
    log_warning "This will delete the entire Nova Forge monitoring stack!"
    log_warning "This action cannot be undone."
    echo
    read -p "Are you sure you want to continue? (yes/no): " confirmation

    if [[ "$confirmation" != "yes" ]]; then
        log_info "Cleanup cancelled."
        exit 0
    fi
}

# Remove Helm releases
remove_helm_releases() {
    log_info "Removing Helm releases..."

    # Remove Jaeger
    if helm list -n "$NAMESPACE" | grep -q jaeger; then
        helm uninstall jaeger -n "$NAMESPACE"
        log_success "Jaeger uninstalled"
    fi

    # Remove Loki
    if helm list -n "$NAMESPACE" | grep -q loki; then
        helm uninstall loki -n "$NAMESPACE"
        log_success "Loki uninstalled"
    fi

    # Remove Alertmanager
    if helm list -n "$NAMESPACE" | grep -q alertmanager; then
        helm uninstall alertmanager -n "$NAMESPACE"
        log_success "Alertmanager uninstalled"
    fi
}

# Remove Kubernetes resources
remove_k8s_resources() {
    log_info "Removing Kubernetes resources..."

    # Remove ingress
    kubectl delete ingress monitoring-ingress -n "$NAMESPACE" --ignore-not-found=true

    # Remove services
    kubectl delete service grafana prometheus nova-forge-metrics-collector -n "$NAMESPACE" --ignore-not-found=true

    # Remove deployments
    kubectl delete deployment grafana prometheus nova-forge-metrics-collector -n "$NAMESPACE" --ignore-not-found=true

    # Remove configmaps
    kubectl delete configmap prometheus-config prometheus-rules grafana-config \
        grafana-datasources grafana-dashboards-config grafana-dashboards \
        loki-config promtail-config jaeger-config alertmanager-config \
        -n "$NAMESPACE" --ignore-not-found=true

    # Remove secrets
    kubectl delete secret grafana-secrets monitoring-tls -n "$NAMESPACE" --ignore-not-found=true

    # Remove PVCs (this will delete all monitoring data!)
    kubectl delete pvc prometheus-storage grafana-storage -n "$NAMESPACE" --ignore-not-found=true

    # Remove service accounts and RBAC
    kubectl delete serviceaccount prometheus -n "$NAMESPACE" --ignore-not-found=true
    kubectl delete clusterrolebinding prometheus --ignore-not-found=true
    kubectl delete clusterrole prometheus --ignore-not-found=true

    log_success "Kubernetes resources removed"
}

# Remove namespace
remove_namespace() {
    log_info "Removing monitoring namespace..."

    kubectl delete namespace "$NAMESPACE" --ignore-not-found=true

    log_success "Namespace removed"
}

# Clean up Docker images (optional)
clean_docker_images() {
    log_info "Cleaning up Docker images..."

    # Remove custom metrics collector image
    if docker images | grep -q nova-forge-metrics; then
        docker rmi nova-forge-metrics:latest --force
        log_success "Custom metrics images removed"
    fi
}

# Main cleanup function
main() {
    log_info "Starting Nova Forge monitoring stack cleanup..."

    confirm_cleanup
    remove_helm_releases
    remove_k8s_resources
    remove_namespace

    # Optional: clean Docker images
    read -p "Do you want to remove Docker images as well? (yes/no): " clean_docker
    if [[ "$clean_docker" == "yes" ]]; then
        clean_docker_images
    fi

    log_success "Nova Forge monitoring stack cleanup completed!"

    cat <<EOF

Cleanup Summary:
- All monitoring services removed
- Persistent volumes deleted (monitoring data lost)
- Namespace removed
- Helm releases uninstalled

Note: If you had custom configurations or data you wanted to keep,
you'll need to restore from backups.

EOF
}

# Run main function
main "$@"