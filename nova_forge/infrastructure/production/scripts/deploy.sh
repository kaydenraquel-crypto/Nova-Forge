#!/bin/bash
# Nova Forge Production Deployment Script
# Comprehensive deployment automation for production environment

set -euo pipefail

# =============================================================================
# CONFIGURATION
# =============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
TERRAFORM_DIR="${PROJECT_ROOT}/terraform"
ANSIBLE_DIR="${PROJECT_ROOT}/ansible"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
ENVIRONMENT="production"
DRY_RUN=false
SKIP_TERRAFORM=false
SKIP_ANSIBLE=false
FORCE=false
BACKUP_BEFORE_DEPLOY=true

# =============================================================================
# FUNCTIONS
# =============================================================================

log() {
    echo -e "${BLUE}[$(date +'%Y-%m-%d %H:%M:%S')]${NC} $1"
}

success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

error() {
    echo -e "${RED}[ERROR]${NC} $1" >&2
    exit 1
}

usage() {
    cat << EOF
Nova Forge Production Deployment Script

Usage: $0 [OPTIONS]

Options:
    -e, --environment ENV       Deployment environment (default: production)
    -d, --dry-run              Perform a dry run without making changes
    -t, --skip-terraform       Skip Terraform deployment
    -a, --skip-ansible         Skip Ansible configuration
    -f, --force                Force deployment even with warnings
    -n, --no-backup           Skip backup before deployment
    -h, --help                 Show this help message

Examples:
    $0                         # Full production deployment
    $0 --dry-run              # Preview changes without deploying
    $0 --skip-terraform       # Only run Ansible configuration
    $0 --environment staging  # Deploy to staging environment

EOF
}

check_prerequisites() {
    log "Checking prerequisites..."

    # Check required tools
    local required_tools=("terraform" "ansible-playbook" "kubectl" "helm" "aws" "jq")
    for tool in "${required_tools[@]}"; do
        if ! command -v "$tool" &> /dev/null; then
            error "Required tool '$tool' is not installed"
        fi
    done

    # Check AWS credentials
    if ! aws sts get-caller-identity &> /dev/null; then
        error "AWS credentials not configured or invalid"
    fi

    # Check Terraform state
    if [[ ! -f "${TERRAFORM_DIR}/terraform.tfvars" ]]; then
        warning "terraform.tfvars not found. Please ensure variables are properly configured."
    fi

    # Check Ansible inventory
    if [[ ! -f "${ANSIBLE_DIR}/inventory/production" ]]; then
        warning "Ansible production inventory not found. Using localhost."
    fi

    success "Prerequisites check completed"
}

validate_environment() {
    log "Validating environment configuration..."

    # Validate Terraform configuration
    cd "${TERRAFORM_DIR}"
    terraform validate || error "Terraform configuration validation failed"

    # Validate Ansible playbooks
    cd "${ANSIBLE_DIR}"
    ansible-playbook --syntax-check site.yml || error "Ansible playbook syntax validation failed"

    success "Environment validation completed"
}

backup_current_state() {
    if [[ "$BACKUP_BEFORE_DEPLOY" == "true" ]]; then
        log "Creating backup before deployment..."

        local backup_timestamp=$(date +%Y%m%d_%H%M%S)
        local backup_dir="/tmp/nova-forge-backup-${backup_timestamp}"

        mkdir -p "${backup_dir}"

        # Backup Kubernetes resources
        kubectl get all --all-namespaces -o yaml > "${backup_dir}/k8s-resources.yaml" 2>/dev/null || true

        # Backup Terraform state
        cd "${TERRAFORM_DIR}"
        terraform state pull > "${backup_dir}/terraform.tfstate" 2>/dev/null || true

        # Create backup archive
        tar -czf "${backup_dir}.tar.gz" -C "/tmp" "nova-forge-backup-${backup_timestamp}"
        rm -rf "${backup_dir}"

        success "Backup created: ${backup_dir}.tar.gz"
    fi
}

deploy_terraform() {
    if [[ "$SKIP_TERRAFORM" == "true" ]]; then
        log "Skipping Terraform deployment"
        return
    fi

    log "Starting Terraform deployment..."

    cd "${TERRAFORM_DIR}"

    # Initialize Terraform
    log "Initializing Terraform..."
    terraform init -upgrade

    # Plan deployment
    log "Creating Terraform plan..."
    if [[ "$DRY_RUN" == "true" ]]; then
        terraform plan -out=tfplan
        log "Dry run completed. No changes applied."
        return
    else
        terraform plan -out=tfplan
    fi

    # Apply changes
    if [[ "$FORCE" == "true" ]] || confirm "Apply Terraform changes?"; then
        log "Applying Terraform changes..."
        terraform apply tfplan
        rm -f tfplan
        success "Terraform deployment completed"
    else
        warning "Terraform deployment cancelled by user"
        rm -f tfplan
        return 1
    fi
}

configure_kubectl() {
    log "Configuring kubectl access..."

    # Get cluster credentials
    local cluster_name="nova-forge-prod-eks"
    local aws_region="us-east-1"

    aws eks update-kubeconfig --region "${aws_region}" --name "${cluster_name}"

    # Test cluster connectivity
    if kubectl cluster-info &> /dev/null; then
        success "kubectl configured successfully"
    else
        error "Failed to connect to Kubernetes cluster"
    fi
}

deploy_ansible() {
    if [[ "$SKIP_ANSIBLE" == "true" ]]; then
        log "Skipping Ansible deployment"
        return
    fi

    log "Starting Ansible deployment..."

    cd "${ANSIBLE_DIR}"

    # Check Ansible connection
    log "Testing Ansible connectivity..."
    ansible localhost -m ping || error "Ansible connectivity test failed"

    # Run Ansible playbook
    if [[ "$DRY_RUN" == "true" ]]; then
        log "Running Ansible in check mode..."
        ansible-playbook --check --diff site.yml
        log "Ansible dry run completed"
    else
        log "Running Ansible playbook..."
        ansible-playbook site.yml
        success "Ansible deployment completed"
    fi
}

validate_deployment() {
    log "Validating deployment..."

    # Check cluster health
    log "Checking cluster health..."
    kubectl get nodes || error "Cluster nodes check failed"

    # Check application pods
    log "Checking application status..."
    kubectl get pods -n nova-forge-prod || warning "Application namespace not found"

    # Check monitoring stack
    log "Checking monitoring stack..."
    kubectl get pods -n monitoring || warning "Monitoring namespace not found"

    # Test application endpoints
    log "Testing application endpoints..."

    # Get ingress endpoints
    local ingress_ip=$(kubectl get ingress -n nova-forge-prod -o jsonpath='{.items[0].status.loadBalancer.ingress[0].hostname}' 2>/dev/null || echo "")

    if [[ -n "$ingress_ip" ]]; then
        if curl -sf "http://${ingress_ip}/health" &> /dev/null; then
            success "Application health check passed"
        else
            warning "Application health check failed"
        fi
    else
        warning "Ingress endpoint not found"
    fi

    success "Deployment validation completed"
}

post_deployment_tasks() {
    log "Running post-deployment tasks..."

    # Update documentation
    log "Updating deployment documentation..."
    cat > "${PROJECT_ROOT}/docs/last-deployment.md" << EOF
# Last Deployment

- **Date**: $(date)
- **Environment**: ${ENVIRONMENT}
- **Deployed by**: $(whoami)
- **Git commit**: $(git rev-parse HEAD 2>/dev/null || echo "Unknown")

## Deployment Summary

- Terraform: $([ "$SKIP_TERRAFORM" == "true" ] && echo "Skipped" || echo "Deployed")
- Ansible: $([ "$SKIP_ANSIBLE" == "true" ] && echo "Skipped" || echo "Deployed")
- Validation: Completed

## Access Information

- Cluster: \$(aws eks describe-cluster --name nova-forge-prod-eks --query 'cluster.endpoint' --output text)
- Monitoring: https://grafana.novaforge.dev
- Application: https://app.novaforge.dev

EOF

    # Send deployment notification
    if command -v slack-notify &> /dev/null; then
        slack-notify "Nova Forge production deployment completed successfully"
    fi

    success "Post-deployment tasks completed"
}

confirm() {
    local message="$1"
    echo -n "$message (y/N): "
    read -r response
    case "$response" in
        [yY]|[yY][eE][sS]) return 0 ;;
        *) return 1 ;;
    esac
}

cleanup() {
    log "Cleaning up temporary files..."
    cd "${TERRAFORM_DIR}" && rm -f tfplan
    success "Cleanup completed"
}

# =============================================================================
# MAIN EXECUTION
# =============================================================================

main() {
    # Parse command line arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            -e|--environment)
                ENVIRONMENT="$2"
                shift 2
                ;;
            -d|--dry-run)
                DRY_RUN=true
                shift
                ;;
            -t|--skip-terraform)
                SKIP_TERRAFORM=true
                shift
                ;;
            -a|--skip-ansible)
                SKIP_ANSIBLE=true
                shift
                ;;
            -f|--force)
                FORCE=true
                shift
                ;;
            -n|--no-backup)
                BACKUP_BEFORE_DEPLOY=false
                shift
                ;;
            -h|--help)
                usage
                exit 0
                ;;
            *)
                error "Unknown option: $1"
                ;;
        esac
    done

    # Set trap for cleanup
    trap cleanup EXIT

    # Display deployment information
    log "Nova Forge Production Deployment"
    log "================================"
    log "Environment: ${ENVIRONMENT}"
    log "Dry run: ${DRY_RUN}"
    log "Skip Terraform: ${SKIP_TERRAFORM}"
    log "Skip Ansible: ${SKIP_ANSIBLE}"
    log "Force: ${FORCE}"
    log "Backup before deploy: ${BACKUP_BEFORE_DEPLOY}"
    log ""

    # Execute deployment steps
    check_prerequisites
    validate_environment
    backup_current_state
    deploy_terraform
    configure_kubectl
    deploy_ansible
    validate_deployment
    post_deployment_tasks

    success "Nova Forge production deployment completed successfully!"
}

# Run main function
main "$@"