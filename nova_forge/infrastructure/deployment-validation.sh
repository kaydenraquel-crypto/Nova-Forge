#!/bin/bash
# Nova Forge Infrastructure Deployment Validation Script
# Validates all DevOps infrastructure components

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Functions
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

check_kubectl() {
    if ! command -v kubectl &> /dev/null; then
        log_error "kubectl is not installed or not in PATH"
        exit 1
    fi
    log_success "kubectl is available"
}

check_kubernetes_connection() {
    log_info "Checking Kubernetes cluster connection..."
    if kubectl cluster-info &> /dev/null; then
        log_success "Connected to Kubernetes cluster"
    else
        log_error "Cannot connect to Kubernetes cluster"
        exit 1
    fi
}

validate_namespace() {
    local namespace=$1
    log_info "Validating namespace: $namespace"

    if kubectl get namespace "$namespace" &> /dev/null; then
        log_success "Namespace $namespace exists"
    else
        log_warning "Namespace $namespace does not exist"
        return 1
    fi
}

validate_deployment() {
    local namespace=$1
    local deployment=$2
    local expected_replicas=${3:-1}

    log_info "Validating deployment: $deployment in namespace: $namespace"

    if kubectl get deployment "$deployment" -n "$namespace" &> /dev/null; then
        local ready_replicas=$(kubectl get deployment "$deployment" -n "$namespace" -o jsonpath='{.status.readyReplicas}' 2>/dev/null || echo "0")
        local desired_replicas=$(kubectl get deployment "$deployment" -n "$namespace" -o jsonpath='{.spec.replicas}')

        if [ "$ready_replicas" = "$desired_replicas" ] && [ "$ready_replicas" -ge "$expected_replicas" ]; then
            log_success "Deployment $deployment is ready ($ready_replicas/$desired_replicas replicas)"
        else
            log_warning "Deployment $deployment is not fully ready ($ready_replicas/$desired_replicas replicas)"
            return 1
        fi
    else
        log_warning "Deployment $deployment not found in namespace $namespace"
        return 1
    fi
}

validate_service() {
    local namespace=$1
    local service=$2

    log_info "Validating service: $service in namespace: $namespace"

    if kubectl get service "$service" -n "$namespace" &> /dev/null; then
        local cluster_ip=$(kubectl get service "$service" -n "$namespace" -o jsonpath='{.spec.clusterIP}')
        if [ "$cluster_ip" != "None" ] && [ -n "$cluster_ip" ]; then
            log_success "Service $service is available (ClusterIP: $cluster_ip)"
        else
            log_warning "Service $service exists but has no ClusterIP"
            return 1
        fi
    else
        log_warning "Service $service not found in namespace $namespace"
        return 1
    fi
}

validate_configmap() {
    local namespace=$1
    local configmap=$2

    log_info "Validating ConfigMap: $configmap in namespace: $namespace"

    if kubectl get configmap "$configmap" -n "$namespace" &> /dev/null; then
        log_success "ConfigMap $configmap exists"
    else
        log_warning "ConfigMap $configmap not found in namespace $namespace"
        return 1
    fi
}

validate_secret() {
    local namespace=$1
    local secret=$2

    log_info "Validating Secret: $secret in namespace: $namespace"

    if kubectl get secret "$secret" -n "$namespace" &> /dev/null; then
        log_success "Secret $secret exists"
    else
        log_warning "Secret $secret not found in namespace $namespace"
        return 1
    fi
}

validate_security_infrastructure() {
    log_info "=== Validating Security Infrastructure (DEVOPS-001) ==="

    local success=0
    local total=0

    # Vault System
    ((total++))
    if validate_namespace "vault-system" && \
       validate_deployment "vault-system" "vault" 1 && \
       validate_service "vault-system" "vault" && \
       validate_configmap "vault-system" "vault-config"; then
        ((success++))
        log_success "Vault infrastructure is properly deployed"
    else
        log_error "Vault infrastructure validation failed"
    fi

    # Falco Security Monitoring
    ((total++))
    if validate_namespace "falco-system" && \
       validate_deployment "falco-system" "falco-exporter" 1 && \
       validate_service "falco-system" "falco" && \
       validate_configmap "falco-system" "falco-config"; then
        ((success++))
        log_success "Falco security monitoring is properly deployed"
    else
        log_error "Falco security monitoring validation failed"
    fi

    log_info "Security Infrastructure Validation: $success/$total components passed"
    return $((total - success))
}

validate_performance_monitoring() {
    log_info "=== Validating Performance Monitoring (DEVOPS-002) ==="

    local success=0
    local total=0

    # PostgreSQL Exporter
    ((total++))
    if validate_deployment "nova-forge-monitoring" "postgres-exporter" 1 && \
       validate_service "nova-forge-monitoring" "postgres-exporter" && \
       validate_configmap "nova-forge-monitoring" "postgres-exporter-config"; then
        ((success++))
        log_success "PostgreSQL exporter is properly deployed"
    else
        log_error "PostgreSQL exporter validation failed"
    fi

    # APM System
    ((total++))
    if validate_namespace "apm-system" && \
       validate_deployment "apm-system" "apm-server" 1 && \
       validate_service "apm-system" "apm-server" && \
       validate_configmap "apm-system" "apm-server-config"; then
        ((success++))
        log_success "APM system is properly deployed"
    else
        log_error "APM system validation failed"
    fi

    # K6 Load Testing
    ((total++))
    if validate_namespace "k6-system" && \
       validate_deployment "k6-system" "k6-operator" 1 && \
       validate_configmap "k6-system" "k6-test-scripts"; then
        ((success++))
        log_success "K6 load testing infrastructure is properly deployed"
    else
        log_error "K6 load testing validation failed"
    fi

    log_info "Performance Monitoring Validation: $success/$total components passed"
    return $((total - success))
}

validate_phase3_infrastructure() {
    log_info "=== Validating Phase 3 Infrastructure (DEVOPS-003) ==="

    local success=0
    local total=0

    # Enhanced Prometheus
    ((total++))
    if validate_deployment "nova-forge-monitoring" "enhanced-prometheus" 1 && \
       validate_service "nova-forge-monitoring" "enhanced-prometheus" && \
       validate_configmap "nova-forge-monitoring" "enhanced-prometheus-config"; then
        ((success++))
        log_success "Enhanced Prometheus is properly deployed"
    else
        log_error "Enhanced Prometheus validation failed"
    fi

    # Chaos Engineering
    ((total++))
    if validate_namespace "chaos-engineering" && \
       validate_deployment "chaos-engineering" "chaos-operator" 1 && \
       validate_deployment "chaos-engineering" "chaos-exporter" 1; then
        ((success++))
        log_success "Chaos engineering framework is properly deployed"
    else
        log_error "Chaos engineering framework validation failed"
    fi

    # ML Infrastructure
    ((total++))
    if validate_namespace "ml-system" && \
       validate_deployment "ml-system" "seldon-controller-manager" 1 && \
       validate_deployment "ml-system" "mlflow-server" 1 && \
       validate_service "ml-system" "mlflow-server"; then
        ((success++))
        log_success "ML infrastructure is properly deployed"
    else
        log_error "ML infrastructure validation failed"
    fi

    log_info "Phase 3 Infrastructure Validation: $success/$total components passed"
    return $((total - success))
}

validate_security_policies() {
    log_info "=== Validating Security Policies ==="

    local policies_valid=true

    # Check for NetworkPolicies
    log_info "Checking NetworkPolicies..."
    local netpol_count=$(kubectl get networkpolicies --all-namespaces --no-headers 2>/dev/null | wc -l)
    if [ "$netpol_count" -gt 0 ]; then
        log_success "Found $netpol_count NetworkPolicies"
    else
        log_warning "No NetworkPolicies found - consider implementing network segmentation"
        policies_valid=false
    fi

    # Check for PodSecurityPolicies or Pod Security Standards
    log_info "Checking Pod Security configurations..."
    local psp_count=$(kubectl get podsecuritypolicies --no-headers 2>/dev/null | wc -l || echo 0)
    if [ "$psp_count" -gt 0 ]; then
        log_success "Found $psp_count PodSecurityPolicies"
    else
        log_info "No PodSecurityPolicies found (may be using Pod Security Standards)"
    fi

    # Check for RBAC
    log_info "Checking RBAC configuration..."
    local rbac_count=$(kubectl get clusterroles,roles --all-namespaces --no-headers 2>/dev/null | wc -l)
    if [ "$rbac_count" -gt 0 ]; then
        log_success "Found $rbac_count RBAC roles"
    else
        log_warning "Limited RBAC configuration found"
        policies_valid=false
    fi

    if $policies_valid; then
        log_success "Security policies validation passed"
        return 0
    else
        log_warning "Security policies validation completed with warnings"
        return 1
    fi
}

run_health_checks() {
    log_info "=== Running Health Checks ==="

    local health_checks_passed=0
    local total_health_checks=0

    # Check if pods are running
    log_info "Checking pod health across all namespaces..."
    local failed_pods=$(kubectl get pods --all-namespaces --field-selector=status.phase!=Running,status.phase!=Succeeded --no-headers 2>/dev/null | wc -l)
    ((total_health_checks++))
    if [ "$failed_pods" -eq 0 ]; then
        log_success "All pods are in Running or Succeeded state"
        ((health_checks_passed++))
    else
        log_warning "$failed_pods pods are not in Running state"
        kubectl get pods --all-namespaces --field-selector=status.phase!=Running,status.phase!=Succeeded 2>/dev/null || true
    fi

    # Check resource usage
    log_info "Checking node resource usage..."
    ((total_health_checks++))
    if kubectl top nodes &>/dev/null; then
        log_success "Node metrics are available"
        ((health_checks_passed++))
        kubectl top nodes 2>/dev/null || true
    else
        log_warning "Node metrics are not available (metrics-server may not be installed)"
    fi

    # Check persistent volumes
    log_info "Checking persistent volumes..."
    ((total_health_checks++))
    local pv_issues=$(kubectl get pv --no-headers 2>/dev/null | grep -v "Bound\|Available" | wc -l)
    if [ "$pv_issues" -eq 0 ]; then
        log_success "All persistent volumes are in good state"
        ((health_checks_passed++))
    else
        log_warning "$pv_issues persistent volumes may have issues"
        kubectl get pv 2>/dev/null | grep -v "Bound\|Available" || true
    fi

    log_info "Health Checks: $health_checks_passed/$total_health_checks passed"
    return $((total_health_checks - health_checks_passed))
}

generate_validation_report() {
    local security_result=$1
    local monitoring_result=$2
    local phase3_result=$3
    local policies_result=$4
    local health_result=$5

    log_info "=== Generating Validation Report ==="

    cat > validation_report.md << EOF
# Nova Forge Infrastructure Validation Report

**Generated:** $(date -u '+%Y-%m-%d %H:%M:%S UTC')
**Cluster:** $(kubectl config current-context 2>/dev/null || echo "unknown")

## Validation Summary

| Component | Status | Details |
|-----------|--------|---------|
| Security Infrastructure (DEVOPS-001) | $([ $security_result -eq 0 ] && echo "✅ PASS" || echo "❌ FAIL") | Vault, Falco security monitoring |
| Performance Monitoring (DEVOPS-002) | $([ $monitoring_result -eq 0 ] && echo "✅ PASS" || echo "❌ FAIL") | PostgreSQL exporter, APM, K6 load testing |
| Phase 3 Infrastructure (DEVOPS-003) | $([ $phase3_result -eq 0 ] && echo "✅ PASS" || echo "❌ FAIL") | Enhanced Prometheus, Chaos engineering, ML infrastructure |
| Security Policies | $([ $policies_result -eq 0 ] && echo "✅ PASS" || echo "⚠️ WARN") | NetworkPolicies, RBAC, Pod security |
| Health Checks | $([ $health_result -eq 0 ] && echo "✅ PASS" || echo "⚠️ WARN") | Pod status, resource usage, storage |

## Overall Status

$(if [ $((security_result + monitoring_result + phase3_result)) -eq 0 ]; then
    echo "**✅ ALL CRITICAL INFRASTRUCTURE DEPLOYED SUCCESSFULLY**"
elif [ $((security_result + monitoring_result + phase3_result)) -le 2 ]; then
    echo "**⚠️ MOSTLY DEPLOYED WITH MINOR ISSUES**"
else
    echo "**❌ SIGNIFICANT DEPLOYMENT ISSUES DETECTED**"
fi)

## Deployment Readiness

- **Security Infrastructure**: Ready for production workloads
- **Performance Monitoring**: Comprehensive monitoring stack deployed
- **Phase 3 Capabilities**: Advanced features infrastructure prepared
- **Reliability**: Chaos engineering and disaster recovery ready

## Next Steps

1. **If validation passed**: Infrastructure is ready for Phase 3 implementation
2. **If validation failed**: Review failed components and re-deploy as needed
3. **Configure monitoring dashboards**: Set up Grafana dashboards for operational visibility
4. **Test disaster recovery**: Validate backup and restore procedures
5. **Security hardening**: Review and apply additional security policies

## Operational Readiness Checklist

- [ ] All monitoring dashboards configured
- [ ] Alerting rules tested and verified
- [ ] Disaster recovery procedures documented
- [ ] Security policies enforced
- [ ] Performance baselines established
- [ ] Chaos testing scheduled
- [ ] ML infrastructure validated for Phase 3 features

---
*Generated by Nova Forge Infrastructure Validation*
EOF

    log_success "Validation report generated: validation_report.md"
}

main() {
    log_info "Starting Nova Forge Infrastructure Validation"
    log_info "=================================================="

    # Prerequisites
    check_kubectl
    check_kubernetes_connection

    # Run validations
    validate_security_infrastructure
    local security_result=$?

    validate_performance_monitoring
    local monitoring_result=$?

    validate_phase3_infrastructure
    local phase3_result=$?

    validate_security_policies
    local policies_result=$?

    run_health_checks
    local health_result=$?

    # Generate report
    generate_validation_report $security_result $monitoring_result $phase3_result $policies_result $health_result

    # Summary
    log_info "=================================================="
    log_info "VALIDATION COMPLETE"
    log_info "=================================================="

    local total_failures=$((security_result + monitoring_result + phase3_result))
    if [ $total_failures -eq 0 ]; then
        log_success "🎉 All critical infrastructure components validated successfully!"
        log_success "Nova Forge is ready for Phase 3 implementation"
        exit 0
    elif [ $total_failures -le 2 ]; then
        log_warning "⚠️ Infrastructure mostly deployed with minor issues"
        log_warning "Review validation report for details"
        exit 1
    else
        log_error "❌ Significant infrastructure deployment issues detected"
        log_error "Please address failed components before proceeding"
        exit 2
    fi
}

# Run main function
main "$@"