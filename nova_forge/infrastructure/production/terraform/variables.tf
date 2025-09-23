# Nova Forge Production Infrastructure Variables
# Comprehensive variable definitions for multi-cloud deployment

# =============================================================================
# GENERAL CONFIGURATION
# =============================================================================

variable "project_name" {
  description = "Name of the project"
  type        = string
  default     = "nova-forge"
}

variable "project_owner" {
  description = "Owner of the project"
  type        = string
  default     = "Nova Development Team"
}

variable "cost_center" {
  description = "Cost center for billing"
  type        = string
  default     = "engineering"
}

variable "environment" {
  description = "Environment name"
  type        = string
  default     = "production"
}

# =============================================================================
# TERRAFORM STATE CONFIGURATION
# =============================================================================

variable "terraform_state_bucket" {
  description = "S3 bucket for Terraform state"
  type        = string
}

variable "terraform_lock_table" {
  description = "DynamoDB table for Terraform state locking"
  type        = string
}

# =============================================================================
# MULTI-CLOUD DEPLOYMENT FLAGS
# =============================================================================

variable "enable_aws_deployment" {
  description = "Enable AWS infrastructure deployment"
  type        = bool
  default     = true
}

variable "enable_azure_deployment" {
  description = "Enable Azure infrastructure deployment"
  type        = bool
  default     = false
}

variable "enable_gcp_deployment" {
  description = "Enable GCP infrastructure deployment"
  type        = bool
  default     = false
}

# =============================================================================
# AWS CONFIGURATION
# =============================================================================

variable "aws_primary_region" {
  description = "Primary AWS region"
  type        = string
  default     = "us-east-1"
}

variable "aws_secondary_region" {
  description = "Secondary AWS region for disaster recovery"
  type        = string
  default     = "us-west-2"
}

variable "aws_vpc_cidr" {
  description = "CIDR block for AWS VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "aws_availability_zones" {
  description = "Availability zones for AWS deployment"
  type        = list(string)
  default     = ["us-east-1a", "us-east-1b", "us-east-1c"]
}

variable "enable_vpn_gateway" {
  description = "Enable VPN gateway for AWS VPC"
  type        = bool
  default     = false
}

# AWS EKS Configuration
variable "kubernetes_version" {
  description = "Kubernetes version for all clusters"
  type        = string
  default     = "1.27"
}

variable "aws_node_instance_types" {
  description = "Instance types for AWS EKS worker nodes"
  type        = list(string)
  default     = ["m5.large", "m5.xlarge"]
}

variable "aws_node_group_capacity" {
  description = "Node group capacity configuration"
  type = object({
    desired_size = number
    max_size     = number
    min_size     = number
  })
  default = {
    desired_size = 3
    max_size     = 10
    min_size     = 1
  }
}

variable "enable_public_api_access" {
  description = "Enable public API access for EKS cluster"
  type        = bool
  default     = false
}

# AWS RDS Configuration
variable "database_name" {
  description = "Name of the primary database"
  type        = string
  default     = "novaforge"
}

variable "database_username" {
  description = "Username for database master user"
  type        = string
  default     = "novaadmin"
}

variable "aws_db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.r5.large"
}

variable "database_storage_size" {
  description = "Initial database storage size in GB"
  type        = number
  default     = 100
}

variable "backup_retention_days" {
  description = "Number of days to retain database backups"
  type        = number
  default     = 30
}

variable "backup_window" {
  description = "Preferred backup window"
  type        = string
  default     = "03:00-04:00"
}

variable "maintenance_window" {
  description = "Preferred maintenance window"
  type        = string
  default     = "sun:04:00-sun:05:00"
}

variable "create_read_replicas" {
  description = "Create read replicas for database"
  type        = bool
  default     = true
}

variable "read_replica_count" {
  description = "Number of read replicas to create"
  type        = number
  default     = 2
}

# AWS Redis Configuration
variable "aws_redis_node_type" {
  description = "Redis node type"
  type        = string
  default     = "cache.r6g.large"
}

variable "redis_num_nodes" {
  description = "Number of Redis nodes"
  type        = number
  default     = 3
}

variable "redis_backup_retention" {
  description = "Redis backup retention period in days"
  type        = number
  default     = 7
}

# =============================================================================
# AZURE CONFIGURATION
# =============================================================================

variable "azure_primary_region" {
  description = "Primary Azure region"
  type        = string
  default     = "East US"
}

variable "azure_vnet_cidr" {
  description = "CIDR block for Azure VNet"
  type        = string
  default     = "10.1.0.0/16"
}

variable "azure_node_count" {
  description = "Initial number of nodes in AKS cluster"
  type        = number
  default     = 3
}

variable "azure_node_vm_size" {
  description = "VM size for AKS nodes"
  type        = string
  default     = "Standard_D4s_v3"
}

variable "azure_min_nodes" {
  description = "Minimum number of nodes in AKS cluster"
  type        = number
  default     = 1
}

variable "azure_max_nodes" {
  description = "Maximum number of nodes in AKS cluster"
  type        = number
  default     = 10
}

# =============================================================================
# GCP CONFIGURATION
# =============================================================================

variable "gcp_project_id" {
  description = "GCP project ID"
  type        = string
}

variable "gcp_primary_region" {
  description = "Primary GCP region"
  type        = string
  default     = "us-central1"
}

variable "gcp_subnet_cidr" {
  description = "CIDR block for GCP subnet"
  type        = string
  default     = "10.2.0.0/16"
}

variable "gcp_node_count" {
  description = "Number of nodes in GKE cluster"
  type        = number
  default     = 3
}

variable "gcp_machine_type" {
  description = "Machine type for GKE nodes"
  type        = string
  default     = "e2-standard-4"
}

variable "gcp_disk_size" {
  description = "Disk size for GKE nodes in GB"
  type        = number
  default     = 100
}

variable "gcp_master_cidr" {
  description = "CIDR block for GKE master nodes"
  type        = string
  default     = "172.16.0.0/28"
}

# =============================================================================
# MONITORING AND OBSERVABILITY
# =============================================================================

variable "enable_monitoring" {
  description = "Enable monitoring stack (Prometheus/Grafana)"
  type        = bool
  default     = true
}

variable "prometheus_chart_version" {
  description = "Version of Prometheus Operator Helm chart"
  type        = string
  default     = "45.7.1"
}

variable "grafana_chart_version" {
  description = "Version of Grafana Helm chart"
  type        = string
  default     = "6.52.4"
}

variable "enable_log_aggregation" {
  description = "Enable log aggregation with ELK stack"
  type        = bool
  default     = true
}

variable "log_retention_days" {
  description = "Number of days to retain logs"
  type        = number
  default     = 30
}

# =============================================================================
# SECURITY CONFIGURATION
# =============================================================================

variable "enable_security_scanning" {
  description = "Enable security scanning tools"
  type        = bool
  default     = true
}

variable "enable_network_policies" {
  description = "Enable Kubernetes network policies"
  type        = bool
  default     = true
}

variable "enable_pod_security_standards" {
  description = "Enable Pod Security Standards"
  type        = bool
  default     = true
}

variable "enable_admission_controllers" {
  description = "Enable additional admission controllers"
  type        = bool
  default     = true
}

# Certificate management
variable "enable_cert_manager" {
  description = "Enable cert-manager for SSL/TLS certificates"
  type        = bool
  default     = true
}

variable "acme_email" {
  description = "Email address for ACME certificate registration"
  type        = string
}

# =============================================================================
# BACKUP AND DISASTER RECOVERY
# =============================================================================

variable "enable_backup" {
  description = "Enable backup solutions"
  type        = bool
  default     = true
}

variable "velero_chart_version" {
  description = "Version of Velero Helm chart"
  type        = string
  default     = "3.1.6"
}

variable "backup_bucket_name" {
  description = "S3 bucket name for backups"
  type        = string
}

variable "backup_schedule" {
  description = "Cron schedule for automated backups"
  type        = string
  default     = "0 2 * * *"
}

variable "backup_retention_policy" {
  description = "Backup retention policy in days"
  type        = number
  default     = 90
}

# =============================================================================
# COST OPTIMIZATION
# =============================================================================

variable "monthly_budget_limit" {
  description = "Monthly budget limit in USD"
  type        = number
  default     = 5000
}

variable "budget_alert_threshold" {
  description = "Budget alert threshold percentage"
  type        = number
  default     = 80
}

variable "cost_notification_email" {
  description = "Email address for cost notifications"
  type        = string
}

variable "enable_cluster_autoscaler" {
  description = "Enable cluster autoscaler for cost optimization"
  type        = bool
  default     = true
}

variable "cluster_autoscaler_version" {
  description = "Version of cluster autoscaler Helm chart"
  type        = string
  default     = "9.21.0"
}

variable "enable_vertical_pod_autoscaler" {
  description = "Enable vertical pod autoscaler"
  type        = bool
  default     = true
}

variable "enable_spot_instances" {
  description = "Enable spot instances for cost savings"
  type        = bool
  default     = false
}

# =============================================================================
# PERFORMANCE AND SCALING
# =============================================================================

variable "enable_horizontal_pod_autoscaler" {
  description = "Enable horizontal pod autoscaler"
  type        = bool
  default     = true
}

variable "enable_cluster_proportional_autoscaler" {
  description = "Enable cluster proportional autoscaler"
  type        = bool
  default     = true
}

variable "node_group_scaling_config" {
  description = "Node group scaling configuration"
  type = object({
    scale_down_delay_after_add    = string
    scale_down_unneeded_time      = string
    scale_down_utilization_threshold = number
  })
  default = {
    scale_down_delay_after_add       = "10m"
    scale_down_unneeded_time         = "10m"
    scale_down_utilization_threshold = 0.5
  }
}

# =============================================================================
# NETWORKING AND CONNECTIVITY
# =============================================================================

variable "enable_service_mesh" {
  description = "Enable service mesh (Istio)"
  type        = bool
  default     = false
}

variable "enable_ingress_controller" {
  description = "Enable NGINX ingress controller"
  type        = bool
  default     = true
}

variable "enable_external_dns" {
  description = "Enable external DNS for automatic DNS management"
  type        = bool
  default     = true
}

variable "domain_name" {
  description = "Primary domain name for the application"
  type        = string
}

variable "enable_cdn" {
  description = "Enable CDN for static content delivery"
  type        = bool
  default     = true
}

# =============================================================================
# COMPLIANCE AND GOVERNANCE
# =============================================================================

variable "compliance_standards" {
  description = "List of compliance standards to enforce"
  type        = list(string)
  default     = ["SOC2", "PCI-DSS", "GDPR"]
}

variable "enable_audit_logging" {
  description = "Enable audit logging for compliance"
  type        = bool
  default     = true
}

variable "enable_resource_tagging" {
  description = "Enable comprehensive resource tagging"
  type        = bool
  default     = true
}

variable "data_residency_requirements" {
  description = "Data residency requirements by region"
  type = map(object({
    allowed_regions = list(string)
    encryption_required = bool
  }))
  default = {
    "eu" = {
      allowed_regions     = ["eu-west-1", "eu-central-1"]
      encryption_required = true
    }
    "us" = {
      allowed_regions     = ["us-east-1", "us-west-2"]
      encryption_required = true
    }
  }
}