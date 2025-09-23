# Nova Forge Production Infrastructure Outputs
# Comprehensive outputs for all deployed infrastructure components

# =============================================================================
# AWS OUTPUTS
# =============================================================================

# VPC Information
output "aws_vpc_id" {
  description = "ID of the AWS VPC"
  value       = var.enable_aws_deployment ? module.aws_vpc[0].vpc_id : null
}

output "aws_vpc_cidr_block" {
  description = "CIDR block of the AWS VPC"
  value       = var.enable_aws_deployment ? module.aws_vpc[0].vpc_cidr_block : null
}

output "aws_private_subnets" {
  description = "IDs of the AWS private subnets"
  value       = var.enable_aws_deployment ? module.aws_vpc[0].private_subnets : null
}

output "aws_public_subnets" {
  description = "IDs of the AWS public subnets"
  value       = var.enable_aws_deployment ? module.aws_vpc[0].public_subnets : null
}

output "aws_database_subnets" {
  description = "IDs of the AWS database subnets"
  value       = var.enable_aws_deployment ? module.aws_vpc[0].database_subnets : null
}

# EKS Cluster Information
output "aws_eks_cluster_id" {
  description = "ID of the AWS EKS cluster"
  value       = var.enable_aws_deployment ? module.aws_eks[0].cluster_id : null
}

output "aws_eks_cluster_arn" {
  description = "ARN of the AWS EKS cluster"
  value       = var.enable_aws_deployment ? module.aws_eks[0].cluster_arn : null
}

output "aws_eks_cluster_endpoint" {
  description = "Endpoint for AWS EKS control plane"
  value       = var.enable_aws_deployment ? module.aws_eks[0].cluster_endpoint : null
  sensitive   = true
}

output "aws_eks_cluster_version" {
  description = "Version of the AWS EKS cluster"
  value       = var.enable_aws_deployment ? module.aws_eks[0].cluster_version : null
}

output "aws_eks_cluster_security_group_id" {
  description = "Security group ID attached to the EKS cluster"
  value       = var.enable_aws_deployment ? module.aws_eks[0].cluster_security_group_id : null
}

output "aws_eks_node_groups" {
  description = "EKS node group information"
  value       = var.enable_aws_deployment ? module.aws_eks[0].node_groups : null
}

output "aws_eks_oidc_issuer_url" {
  description = "URL of the OIDC issuer for the EKS cluster"
  value       = var.enable_aws_deployment ? module.aws_eks[0].cluster_oidc_issuer_url : null
}

# RDS Database Information
output "aws_rds_cluster_id" {
  description = "ID of the RDS cluster"
  value       = var.enable_aws_deployment ? module.aws_rds[0].cluster_id : null
}

output "aws_rds_cluster_endpoint" {
  description = "RDS cluster endpoint"
  value       = var.enable_aws_deployment ? module.aws_rds[0].cluster_endpoint : null
  sensitive   = true
}

output "aws_rds_cluster_reader_endpoint" {
  description = "RDS cluster reader endpoint"
  value       = var.enable_aws_deployment ? module.aws_rds[0].cluster_reader_endpoint : null
  sensitive   = true
}

output "aws_rds_cluster_port" {
  description = "RDS cluster port"
  value       = var.enable_aws_deployment ? module.aws_rds[0].cluster_port : null
}

output "aws_rds_cluster_database_name" {
  description = "RDS cluster database name"
  value       = var.enable_aws_deployment ? module.aws_rds[0].cluster_database_name : null
}

output "aws_rds_cluster_master_username" {
  description = "RDS cluster master username"
  value       = var.enable_aws_deployment ? module.aws_rds[0].cluster_master_username : null
  sensitive   = true
}

# Redis Information
output "aws_redis_cluster_id" {
  description = "ID of the Redis cluster"
  value       = var.enable_aws_deployment ? module.aws_redis[0].cluster_id : null
}

output "aws_redis_primary_endpoint" {
  description = "Primary endpoint for the Redis cluster"
  value       = var.enable_aws_deployment ? module.aws_redis[0].primary_endpoint : null
  sensitive   = true
}

output "aws_redis_configuration_endpoint" {
  description = "Configuration endpoint for the Redis cluster"
  value       = var.enable_aws_deployment ? module.aws_redis[0].configuration_endpoint : null
  sensitive   = true
}

# =============================================================================
# AZURE OUTPUTS
# =============================================================================

# Resource Group Information
output "azure_resource_group_name" {
  description = "Name of the Azure resource group"
  value       = var.enable_azure_deployment ? azurerm_resource_group.main[0].name : null
}

output "azure_resource_group_location" {
  description = "Location of the Azure resource group"
  value       = var.enable_azure_deployment ? azurerm_resource_group.main[0].location : null
}

# Virtual Network Information
output "azure_vnet_id" {
  description = "ID of the Azure virtual network"
  value       = var.enable_azure_deployment ? module.azure_vnet[0].vnet_id : null
}

output "azure_vnet_name" {
  description = "Name of the Azure virtual network"
  value       = var.enable_azure_deployment ? module.azure_vnet[0].vnet_name : null
}

output "azure_subnet_ids" {
  description = "IDs of the Azure subnets"
  value       = var.enable_azure_deployment ? module.azure_vnet[0].subnet_ids : null
}

# AKS Cluster Information
output "azure_aks_cluster_id" {
  description = "ID of the Azure AKS cluster"
  value       = var.enable_azure_deployment ? module.azure_aks[0].cluster_id : null
}

output "azure_aks_cluster_name" {
  description = "Name of the Azure AKS cluster"
  value       = var.enable_azure_deployment ? module.azure_aks[0].cluster_name : null
}

output "azure_aks_cluster_fqdn" {
  description = "FQDN of the Azure AKS cluster"
  value       = var.enable_azure_deployment ? module.azure_aks[0].cluster_fqdn : null
  sensitive   = true
}

output "azure_aks_kube_config" {
  description = "Kubeconfig for the Azure AKS cluster"
  value       = var.enable_azure_deployment ? module.azure_aks[0].kube_config_raw : null
  sensitive   = true
}

output "azure_aks_client_certificate" {
  description = "Client certificate for the Azure AKS cluster"
  value       = var.enable_azure_deployment ? module.azure_aks[0].client_certificate : null
  sensitive   = true
}

output "azure_aks_client_key" {
  description = "Client key for the Azure AKS cluster"
  value       = var.enable_azure_deployment ? module.azure_aks[0].client_key : null
  sensitive   = true
}

output "azure_aks_cluster_ca_certificate" {
  description = "CA certificate for the Azure AKS cluster"
  value       = var.enable_azure_deployment ? module.azure_aks[0].cluster_ca_certificate : null
  sensitive   = true
}

# =============================================================================
# GCP OUTPUTS
# =============================================================================

# VPC Network Information
output "gcp_network_name" {
  description = "Name of the GCP VPC network"
  value       = var.enable_gcp_deployment ? module.gcp_vpc[0].network_name : null
}

output "gcp_network_self_link" {
  description = "Self link of the GCP VPC network"
  value       = var.enable_gcp_deployment ? module.gcp_vpc[0].network_self_link : null
}

output "gcp_subnet_name" {
  description = "Name of the GCP subnet"
  value       = var.enable_gcp_deployment ? module.gcp_vpc[0].subnet_name : null
}

output "gcp_subnet_self_link" {
  description = "Self link of the GCP subnet"
  value       = var.enable_gcp_deployment ? module.gcp_vpc[0].subnet_self_link : null
}

# GKE Cluster Information
output "gcp_gke_cluster_name" {
  description = "Name of the GCP GKE cluster"
  value       = var.enable_gcp_deployment ? module.gcp_gke[0].cluster_name : null
}

output "gcp_gke_cluster_location" {
  description = "Location of the GCP GKE cluster"
  value       = var.enable_gcp_deployment ? module.gcp_gke[0].cluster_location : null
}

output "gcp_gke_cluster_endpoint" {
  description = "Endpoint of the GCP GKE cluster"
  value       = var.enable_gcp_deployment ? module.gcp_gke[0].cluster_endpoint : null
  sensitive   = true
}

output "gcp_gke_cluster_ca_certificate" {
  description = "CA certificate of the GCP GKE cluster"
  value       = var.enable_gcp_deployment ? module.gcp_gke[0].cluster_ca_certificate : null
  sensitive   = true
}

output "gcp_gke_cluster_master_version" {
  description = "Master version of the GCP GKE cluster"
  value       = var.enable_gcp_deployment ? module.gcp_gke[0].cluster_master_version : null
}

# =============================================================================
# MONITORING OUTPUTS
# =============================================================================

output "prometheus_namespace" {
  description = "Namespace where Prometheus is deployed"
  value       = var.enable_monitoring ? helm_release.prometheus_operator[0].namespace : null
}

output "prometheus_service_name" {
  description = "Service name for Prometheus"
  value       = var.enable_monitoring ? "${helm_release.prometheus_operator[0].name}-prometheus" : null
}

output "grafana_namespace" {
  description = "Namespace where Grafana is deployed"
  value       = var.enable_monitoring ? helm_release.grafana[0].namespace : null
}

output "grafana_service_name" {
  description = "Service name for Grafana"
  value       = var.enable_monitoring ? helm_release.grafana[0].name : null
}

# =============================================================================
# BACKUP OUTPUTS
# =============================================================================

output "velero_namespace" {
  description = "Namespace where Velero is deployed"
  value       = var.enable_backup ? helm_release.velero[0].namespace : null
}

output "backup_bucket_name" {
  description = "Name of the backup bucket"
  value       = var.backup_bucket_name
}

# =============================================================================
# SECURITY OUTPUTS
# =============================================================================

output "security_scanning_enabled" {
  description = "Whether security scanning is enabled"
  value       = var.enable_security_scanning
}

output "network_policies_enabled" {
  description = "Whether network policies are enabled"
  value       = var.enable_network_policies
}

output "pod_security_standards_enabled" {
  description = "Whether Pod Security Standards are enabled"
  value       = var.enable_pod_security_standards
}

# =============================================================================
# COST MANAGEMENT OUTPUTS
# =============================================================================

output "monthly_budget_limit" {
  description = "Monthly budget limit in USD"
  value       = var.monthly_budget_limit
}

output "cost_notification_email" {
  description = "Email address for cost notifications"
  value       = var.cost_notification_email
  sensitive   = true
}

output "cluster_autoscaler_enabled" {
  description = "Whether cluster autoscaler is enabled"
  value       = var.enable_cluster_autoscaler
}

# =============================================================================
# CONNECTIVITY OUTPUTS
# =============================================================================

output "kubectl_config_commands" {
  description = "Commands to configure kubectl for each cluster"
  value = {
    aws   = var.enable_aws_deployment ? "aws eks update-kubeconfig --region ${var.aws_primary_region} --name ${var.project_name}-prod-eks" : null
    azure = var.enable_azure_deployment ? "az aks get-credentials --resource-group ${var.project_name}-prod-rg --name ${var.project_name}-prod-aks" : null
    gcp   = var.enable_gcp_deployment ? "gcloud container clusters get-credentials ${var.project_name}-prod-gke --region ${var.gcp_primary_region} --project ${var.gcp_project_id}" : null
  }
}

# =============================================================================
# ENVIRONMENT INFORMATION
# =============================================================================

output "deployment_timestamp" {
  description = "Timestamp of the deployment"
  value       = timestamp()
}

output "terraform_version" {
  description = "Version of Terraform used for deployment"
  value       = "~> 1.0"
}

output "deployed_clouds" {
  description = "List of clouds where infrastructure is deployed"
  value = compact([
    var.enable_aws_deployment ? "aws" : "",
    var.enable_azure_deployment ? "azure" : "",
    var.enable_gcp_deployment ? "gcp" : ""
  ])
}

output "environment_urls" {
  description = "URLs for accessing the deployed environment"
  value = {
    application = var.domain_name != "" ? "https://${var.domain_name}" : "https://app.${var.project_name}.com"
    monitoring  = var.domain_name != "" ? "https://monitoring.${var.domain_name}" : "https://monitoring.${var.project_name}.com"
    grafana     = var.domain_name != "" ? "https://grafana.${var.domain_name}" : "https://grafana.${var.project_name}.com"
  }
}