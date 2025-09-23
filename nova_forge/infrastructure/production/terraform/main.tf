# Nova Forge Production Infrastructure
# Multi-cloud Terraform configuration for production deployment
# Supports AWS, Azure, and GCP with security hardening and monitoring

terraform {
  required_version = ">= 1.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
    google = {
      source  = "hashicorp/google"
      version = "~> 4.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.20"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.10"
    }
  }

  backend "s3" {
    bucket         = var.terraform_state_bucket
    key            = "nova-forge/production/terraform.tfstate"
    region         = var.aws_primary_region
    encrypt        = true
    dynamodb_table = var.terraform_lock_table
  }
}

# Local values for common configurations
locals {
  common_tags = {
    Project     = "Nova Forge"
    Environment = "production"
    ManagedBy   = "Terraform"
    Owner       = var.project_owner
    CostCenter  = var.cost_center
  }

  # Multi-cloud deployment strategy
  deploy_aws   = var.enable_aws_deployment
  deploy_azure = var.enable_azure_deployment
  deploy_gcp   = var.enable_gcp_deployment
}

# =============================================================================
# AWS INFRASTRUCTURE
# =============================================================================

provider "aws" {
  count  = local.deploy_aws ? 1 : 0
  region = var.aws_primary_region

  default_tags {
    tags = local.common_tags
  }
}

# AWS Secondary Region Provider (for disaster recovery)
provider "aws" {
  count  = local.deploy_aws ? 1 : 0
  alias  = "secondary"
  region = var.aws_secondary_region

  default_tags {
    tags = merge(local.common_tags, {
      Region = "secondary"
    })
  }
}

# AWS VPC and Networking
module "aws_vpc" {
  count  = local.deploy_aws ? 1 : 0
  source = "./modules/aws-vpc"

  vpc_cidr             = var.aws_vpc_cidr
  availability_zones   = var.aws_availability_zones
  enable_nat_gateway   = true
  enable_vpn_gateway   = var.enable_vpn_gateway
  enable_flow_logs     = true

  tags = local.common_tags
}

# AWS EKS Cluster
module "aws_eks" {
  count  = local.deploy_aws ? 1 : 0
  source = "./modules/aws-eks"

  cluster_name          = "${var.project_name}-prod-eks"
  cluster_version       = var.kubernetes_version
  vpc_id               = module.aws_vpc[0].vpc_id
  subnet_ids           = module.aws_vpc[0].private_subnets
  node_group_instances = var.aws_node_instance_types
  node_group_capacity  = var.aws_node_group_capacity

  # Security configurations
  enable_irsa                    = true
  enable_cluster_encryption      = true
  enable_endpoint_private_access = true
  enable_endpoint_public_access  = var.enable_public_api_access

  tags = local.common_tags
}

# AWS RDS (Multi-AZ with read replicas)
module "aws_rds" {
  count  = local.deploy_aws ? 1 : 0
  source = "./modules/aws-rds"

  db_name               = var.database_name
  db_username           = var.database_username
  db_instance_class     = var.aws_db_instance_class
  allocated_storage     = var.database_storage_size
  vpc_id               = module.aws_vpc[0].vpc_id
  subnet_ids           = module.aws_vpc[0].database_subnets

  # High availability and security
  multi_az               = true
  backup_retention_days  = var.backup_retention_days
  backup_window         = var.backup_window
  maintenance_window    = var.maintenance_window
  deletion_protection   = true
  encrypt_storage       = true

  # Read replicas for scaling
  create_read_replica    = var.create_read_replicas
  read_replica_count     = var.read_replica_count

  tags = local.common_tags
}

# AWS Redis for caching
module "aws_redis" {
  count  = local.deploy_aws ? 1 : 0
  source = "./modules/aws-redis"

  cluster_id           = "${var.project_name}-prod-redis"
  node_type           = var.aws_redis_node_type
  num_cache_nodes     = var.redis_num_nodes
  vpc_id              = module.aws_vpc[0].vpc_id
  subnet_ids          = module.aws_vpc[0].private_subnets

  # Security and backup
  at_rest_encryption  = true
  transit_encryption  = true
  auth_token_enabled  = true
  backup_retention    = var.redis_backup_retention

  tags = local.common_tags
}

# =============================================================================
# AZURE INFRASTRUCTURE
# =============================================================================

provider "azurerm" {
  count = local.deploy_azure ? 1 : 0
  features {
    resource_group {
      prevent_deletion_if_contains_resources = false
    }
    key_vault {
      purge_soft_delete_on_destroy = true
    }
  }
}

# Azure Resource Group
resource "azurerm_resource_group" "main" {
  count    = local.deploy_azure ? 1 : 0
  name     = "${var.project_name}-prod-rg"
  location = var.azure_primary_region

  tags = local.common_tags
}

# Azure Virtual Network
module "azure_vnet" {
  count  = local.deploy_azure ? 1 : 0
  source = "./modules/azure-vnet"

  resource_group_name = azurerm_resource_group.main[0].name
  location           = azurerm_resource_group.main[0].location
  vnet_cidr          = var.azure_vnet_cidr

  tags = local.common_tags
}

# Azure AKS Cluster
module "azure_aks" {
  count  = local.deploy_azure ? 1 : 0
  source = "./modules/azure-aks"

  cluster_name        = "${var.project_name}-prod-aks"
  resource_group_name = azurerm_resource_group.main[0].name
  location           = azurerm_resource_group.main[0].location
  kubernetes_version = var.kubernetes_version
  subnet_id          = module.azure_vnet[0].subnet_ids["aks"]

  # Node pool configuration
  node_count         = var.azure_node_count
  node_vm_size       = var.azure_node_vm_size
  enable_auto_scaling = true
  min_count          = var.azure_min_nodes
  max_count          = var.azure_max_nodes

  tags = local.common_tags
}

# =============================================================================
# GCP INFRASTRUCTURE
# =============================================================================

provider "google" {
  count   = local.deploy_gcp ? 1 : 0
  project = var.gcp_project_id
  region  = var.gcp_primary_region
}

# GCP VPC Network
module "gcp_vpc" {
  count  = local.deploy_gcp ? 1 : 0
  source = "./modules/gcp-vpc"

  project_id      = var.gcp_project_id
  network_name    = "${var.project_name}-prod-vpc"
  subnet_cidr     = var.gcp_subnet_cidr
  region         = var.gcp_primary_region

  # Security configurations
  enable_private_google_access = true
  enable_flow_logs            = true
}

# GCP GKE Cluster
module "gcp_gke" {
  count  = local.deploy_gcp ? 1 : 0
  source = "./modules/gcp-gke"

  project_id         = var.gcp_project_id
  cluster_name       = "${var.project_name}-prod-gke"
  region            = var.gcp_primary_region
  network           = module.gcp_vpc[0].network_name
  subnetwork        = module.gcp_vpc[0].subnet_name

  # Node pool configuration
  node_count         = var.gcp_node_count
  machine_type       = var.gcp_machine_type
  disk_size_gb       = var.gcp_disk_size

  # Security features
  enable_network_policy     = true
  enable_private_nodes      = true
  master_ipv4_cidr_block   = var.gcp_master_cidr
}

# =============================================================================
# MONITORING AND OBSERVABILITY
# =============================================================================

# Prometheus Operator (deployed via Helm)
resource "helm_release" "prometheus_operator" {
  count = var.enable_monitoring ? 1 : 0

  name       = "prometheus-operator"
  repository = "https://prometheus-community.github.io/helm-charts"
  chart      = "kube-prometheus-stack"
  namespace  = "monitoring"
  version    = var.prometheus_chart_version

  create_namespace = true

  values = [
    file("${path.module}/../monitoring/prometheus-values.yaml")
  ]

  depends_on = [
    module.aws_eks,
    module.azure_aks,
    module.gcp_gke
  ]
}

# Grafana configuration
resource "helm_release" "grafana" {
  count = var.enable_monitoring ? 1 : 0

  name       = "grafana"
  repository = "https://grafana.github.io/helm-charts"
  chart      = "grafana"
  namespace  = "monitoring"
  version    = var.grafana_chart_version

  values = [
    file("${path.module}/../monitoring/grafana-values.yaml")
  ]

  depends_on = [helm_release.prometheus_operator]
}

# =============================================================================
# SECURITY AND COMPLIANCE
# =============================================================================

# Security scanning and compliance
module "security_scanning" {
  count  = var.enable_security_scanning ? 1 : 0
  source = "./modules/security"

  enable_falco           = true
  enable_opa_gatekeeper  = true
  enable_network_policies = true
  enable_pod_security    = true

  depends_on = [
    module.aws_eks,
    module.azure_aks,
    module.gcp_gke
  ]
}

# =============================================================================
# BACKUP AND DISASTER RECOVERY
# =============================================================================

# Velero for Kubernetes backup
resource "helm_release" "velero" {
  count = var.enable_backup ? 1 : 0

  name       = "velero"
  repository = "https://vmware-tanzu.github.io/helm-charts"
  chart      = "velero"
  namespace  = "velero-system"
  version    = var.velero_chart_version

  create_namespace = true

  values = [
    templatefile("${path.module}/../monitoring/velero-values.yaml", {
      backup_bucket = var.backup_bucket_name
      aws_region   = var.aws_primary_region
    })
  ]

  depends_on = [
    module.aws_eks,
    module.azure_aks,
    module.gcp_gke
  ]
}

# =============================================================================
# COST OPTIMIZATION
# =============================================================================

# AWS Cost budgets and alerts
module "aws_cost_management" {
  count  = local.deploy_aws ? 1 : 0
  source = "./modules/aws-cost"

  budget_limit           = var.monthly_budget_limit
  budget_alert_threshold = var.budget_alert_threshold
  notification_email     = var.cost_notification_email

  tags = local.common_tags
}

# Cluster autoscaler for cost optimization
resource "helm_release" "cluster_autoscaler" {
  count = var.enable_cluster_autoscaler ? 1 : 0

  name       = "cluster-autoscaler"
  repository = "https://kubernetes.github.io/autoscaler"
  chart      = "cluster-autoscaler"
  namespace  = "kube-system"
  version    = var.cluster_autoscaler_version

  values = [
    templatefile("${path.module}/../monitoring/cluster-autoscaler-values.yaml", {
      cluster_name = var.project_name
    })
  ]

  depends_on = [
    module.aws_eks,
    module.azure_aks,
    module.gcp_gke
  ]
}