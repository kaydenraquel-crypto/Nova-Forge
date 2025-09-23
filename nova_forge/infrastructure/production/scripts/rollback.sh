#!/bin/bash
# Nova Forge Production Rollback Script
# Emergency rollback procedures for production environment

set -euo pipefail

# =============================================================================
# CONFIGURATION
# =============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
TERRAFORM_DIR="${PROJECT_ROOT}/terraform"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
ROLLBACK_TYPE="application"
BACKUP_TIMESTAMP=""
CONFIRM_ROLLBACK=true
DRY_RUN=false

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
Nova Forge Production Rollback Script

Usage: $0 [OPTIONS]

Options:
    -t, --type TYPE           Rollback type: application, infrastructure, database
    -b, --backup TIMESTAMP    Backup timestamp to restore from
    -y, --yes                 Skip confirmation prompts
    -d, --dry-run            Perform a dry run without making changes
    -h, --help               Show this help message

Rollback Types:
    application    - Rollback application deployment only
    infrastructure - Rollback entire infrastructure (Terraform)
    database       - Rollback database to previous backup
    full          - Complete system rollback

Examples:
    $0 --type application                    # Rollback application only
    $0 --type infrastructure --dry-run      # Preview infrastructure rollback
    $0 --type database --backup 20240922    # Rollback database to specific backup
    $0 --type full --yes                    # Emergency full rollback

EOF
}

confirm() {
    if [[ "$CONFIRM_ROLLBACK" == "false" ]]; then
        return 0
    fi

    local message="$1"
    echo -e "${RED}WARNING:${NC} This will perform a rollback operation!"
    echo -n "$message (type 'ROLLBACK' to confirm): "
    read -r response
    if [[ "$response" != "ROLLBACK" ]]; then
        log "Rollback cancelled by user"
        exit 0
    fi
}

check_prerequisites() {
    log "Checking rollback prerequisites..."

    # Check required tools
    local required_tools=("kubectl" "helm" "aws" "velero")
    for tool in "${required_tools[@]}"; do
        if ! command -v "$tool" &> /dev/null; then
            error "Required tool '$tool' is not installed"
        fi
    done

    # Check cluster connectivity
    if ! kubectl cluster-info &> /dev/null; then
        error "Cannot connect to Kubernetes cluster"
    fi

    # Check Velero installation
    if ! kubectl get namespace velero-system &> /dev/null; then
        error "Velero is not installed in the cluster"
    fi

    success "Prerequisites check completed"
}

list_available_backups() {
    log "Available backups:"
    echo ""

    # List Velero backups
    echo "Kubernetes Backups (Velero):"
    kubectl get backups -n velero-system --sort-by=.metadata.creationTimestamp

    echo ""
    echo "Database Backups:"
    aws s3 ls s3://nova-forge-prod-backups/database-backups/ | tail -10

    echo ""
    echo "Infrastructure Backups:"
    aws s3 ls s3://nova-forge-prod-backups/terraform-state/ | tail -5
}

rollback_application() {
    log "Starting application rollback..."

    if [[ "$DRY_RUN" == "true" ]]; then
        log "DRY RUN: Would rollback application to previous version"
        return
    fi

    confirm "Rollback application to previous version?"

    # Get current deployment
    local current_deployment=$(kubectl get deployment nova-forge-backend -n nova-forge-prod -o jsonpath='{.spec.template.spec.containers[0].image}')
    log "Current deployment: $current_deployment"

    # Rollback using kubectl
    log "Rolling back backend deployment..."
    kubectl rollout undo deployment/nova-forge-backend -n nova-forge-prod

    log "Rolling back frontend deployment..."
    kubectl rollout undo deployment/nova-forge-frontend -n nova-forge-prod

    # Wait for rollback to complete
    log "Waiting for rollback to complete..."
    kubectl rollout status deployment/nova-forge-backend -n nova-forge-prod --timeout=300s
    kubectl rollout status deployment/nova-forge-frontend -n nova-forge-prod --timeout=300s

    # Verify application health
    verify_application_health

    success "Application rollback completed"
}

rollback_infrastructure() {
    log "Starting infrastructure rollback..."

    if [[ "$DRY_RUN" == "true" ]]; then
        log "DRY RUN: Would rollback infrastructure using Terraform"
        return
    fi

    confirm "Rollback entire infrastructure? This may cause downtime!"

    cd "${TERRAFORM_DIR}"

    # List available state backups
    if [[ -z "$BACKUP_TIMESTAMP" ]]; then
        log "Available Terraform state backups:"
        aws s3 ls s3://nova-forge-prod-backups/terraform-state/

        echo -n "Enter backup timestamp to restore: "
        read -r BACKUP_TIMESTAMP
    fi

    if [[ -n "$BACKUP_TIMESTAMP" ]]; then
        # Download and restore state backup
        log "Restoring Terraform state from backup: $BACKUP_TIMESTAMP"
        aws s3 cp "s3://nova-forge-prod-backups/terraform-state/terraform-${BACKUP_TIMESTAMP}.tfstate" ./terraform.tfstate.backup

        # Create restoration plan
        log "Creating restoration plan..."
        terraform plan -state=terraform.tfstate.backup -out=rollback.tfplan

        # Apply rollback
        log "Applying infrastructure rollback..."
        terraform apply rollback.tfplan

        rm -f rollback.tfplan
    else
        error "No backup timestamp specified"
    fi

    success "Infrastructure rollback completed"
}

rollback_database() {
    log "Starting database rollback..."

    if [[ "$DRY_RUN" == "true" ]]; then
        log "DRY RUN: Would restore database from backup"
        return
    fi

    confirm "Rollback database? This will overwrite current data!"

    # List available database backups
    if [[ -z "$BACKUP_TIMESTAMP" ]]; then
        log "Available database backups:"
        aws s3 ls s3://nova-forge-prod-backups/database-backups/ | tail -10

        echo -n "Enter backup filename to restore: "
        read -r backup_filename
    else
        backup_filename="novaforge-db-${BACKUP_TIMESTAMP}.sql.gz"
    fi

    # Verify backup exists
    if ! aws s3 head-object --bucket nova-forge-prod-backups --key "database-backups/$backup_filename" &> /dev/null; then
        error "Backup file not found: $backup_filename"
    fi

    # Stop application to prevent data corruption
    log "Scaling down application..."
    kubectl scale deployment nova-forge-backend -n nova-forge-prod --replicas=0

    # Create restore job
    log "Creating database restore job..."
    kubectl apply -f - <<EOF
apiVersion: batch/v1
kind: Job
metadata:
  name: database-restore-$(date +%s)
  namespace: nova-forge-prod
spec:
  template:
    spec:
      serviceAccountName: backup-sa
      containers:
      - name: postgres-restore
        image: postgres:15-alpine
        env:
        - name: PGPASSWORD
          valueFrom:
            secretKeyRef:
              name: postgres-credentials
              key: password
        - name: PGUSER
          valueFrom:
            secretKeyRef:
              name: postgres-credentials
              key: username
        - name: PGHOST
          value: postgres
        - name: PGDATABASE
          value: novaforge
        - name: AWS_ACCESS_KEY_ID
          valueFrom:
            secretKeyRef:
              name: backup-credentials
              key: access-key-id
        - name: AWS_SECRET_ACCESS_KEY
          valueFrom:
            secretKeyRef:
              name: backup-credentials
              key: secret-access-key
        command:
        - /bin/bash
        - -c
        - |
          echo "Downloading backup: $backup_filename"
          aws s3 cp s3://nova-forge-prod-backups/database-backups/$backup_filename /tmp/

          echo "Dropping existing database..."
          dropdb -h \$PGHOST -U \$PGUSER \$PGDATABASE || true

          echo "Creating new database..."
          createdb -h \$PGHOST -U \$PGUSER \$PGDATABASE

          echo "Restoring database..."
          gunzip -c /tmp/$backup_filename | psql -h \$PGHOST -U \$PGUSER -d \$PGDATABASE

          echo "Database restore completed"
      restartPolicy: OnFailure
      backoffLimit: 1
EOF

    # Wait for restore to complete
    log "Waiting for database restore to complete..."
    kubectl wait --for=condition=complete job -l job-name=database-restore -n nova-forge-prod --timeout=1800s

    # Scale application back up
    log "Scaling application back up..."
    kubectl scale deployment nova-forge-backend -n nova-forge-prod --replicas=3

    # Verify application health
    verify_application_health

    success "Database rollback completed"
}

rollback_full() {
    log "Starting full system rollback..."

    if [[ "$DRY_RUN" == "true" ]]; then
        log "DRY RUN: Would perform full system rollback"
        return
    fi

    confirm "Perform FULL SYSTEM ROLLBACK? This will rollback everything!"

    # Rollback in reverse order
    rollback_database
    rollback_application
    # Note: Infrastructure rollback skipped in full rollback to maintain cluster

    success "Full system rollback completed"
}

verify_application_health() {
    log "Verifying application health..."

    # Wait for pods to be ready
    log "Waiting for pods to be ready..."
    kubectl wait --for=condition=ready pod -l app=nova-forge-backend -n nova-forge-prod --timeout=300s
    kubectl wait --for=condition=ready pod -l app=nova-forge-frontend -n nova-forge-prod --timeout=300s

    # Check application endpoints
    local ingress_ip=$(kubectl get ingress -n nova-forge-prod -o jsonpath='{.items[0].status.loadBalancer.ingress[0].hostname}' 2>/dev/null || echo "")

    if [[ -n "$ingress_ip" ]]; then
        log "Testing application health endpoint..."
        local retry_count=0
        while [[ $retry_count -lt 10 ]]; do
            if curl -sf "http://${ingress_ip}/health" &> /dev/null; then
                success "Application health check passed"
                return 0
            else
                warning "Health check failed, retrying... ($((retry_count + 1))/10)"
                sleep 30
                ((retry_count++))
            fi
        done
        error "Application health check failed after 10 attempts"
    else
        warning "Cannot determine ingress endpoint for health check"
    fi
}

restore_from_velero_backup() {
    local backup_name="$1"

    log "Restoring from Velero backup: $backup_name"

    if [[ "$DRY_RUN" == "true" ]]; then
        log "DRY RUN: Would restore from Velero backup"
        return
    fi

    # Create restore
    local restore_name="rollback-restore-$(date +%s)"
    velero restore create "$restore_name" --from-backup "$backup_name" --wait

    # Check restore status
    local restore_status=$(velero restore get "$restore_name" -o jsonpath='{.status.phase}')
    if [[ "$restore_status" == "Completed" ]]; then
        success "Velero restore completed successfully"
    else
        error "Velero restore failed with status: $restore_status"
    fi
}

send_rollback_notification() {
    local rollback_type="$1"
    local status="$2"

    log "Sending rollback notification..."

    # Send Slack notification if webhook is configured
    if [[ -n "${SLACK_WEBHOOK_URL:-}" ]]; then
        curl -X POST -H 'Content-type: application/json' \
            --data "{\"text\":\"🚨 Nova Forge Production Rollback\\n**Type:** $rollback_type\\n**Status:** $status\\n**Time:** $(date)\\n**Operator:** $(whoami)\"}" \
            "$SLACK_WEBHOOK_URL" || true
    fi

    # Log to audit trail
    echo "$(date): Rollback performed - Type: $rollback_type, Status: $status, Operator: $(whoami)" >> /var/log/nova-forge-rollback.log
}

# =============================================================================
# MAIN EXECUTION
# =============================================================================

main() {
    # Parse command line arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            -t|--type)
                ROLLBACK_TYPE="$2"
                shift 2
                ;;
            -b|--backup)
                BACKUP_TIMESTAMP="$2"
                shift 2
                ;;
            -y|--yes)
                CONFIRM_ROLLBACK=false
                shift
                ;;
            -d|--dry-run)
                DRY_RUN=true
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

    # Display rollback information
    log "Nova Forge Production Rollback"
    log "=============================="
    log "Rollback type: ${ROLLBACK_TYPE}"
    log "Backup timestamp: ${BACKUP_TIMESTAMP:-'Auto-select latest'}"
    log "Dry run: ${DRY_RUN}"
    log ""

    # Execute rollback based on type
    check_prerequisites

    case "$ROLLBACK_TYPE" in
        "application")
            rollback_application
            send_rollback_notification "application" "completed"
            ;;
        "infrastructure")
            rollback_infrastructure
            send_rollback_notification "infrastructure" "completed"
            ;;
        "database")
            rollback_database
            send_rollback_notification "database" "completed"
            ;;
        "full")
            rollback_full
            send_rollback_notification "full" "completed"
            ;;
        "list")
            list_available_backups
            ;;
        *)
            error "Invalid rollback type: $ROLLBACK_TYPE"
            ;;
    esac

    success "Rollback operation completed successfully!"
}

# Run main function
main "$@"