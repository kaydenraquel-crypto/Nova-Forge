# HashiCorp Vault Policies for Nova Forge
# Security Engineering Agent - Critical Security Fixes Phase 3 Prep

# =============================================================================
# Nova Forge Application Policies
# =============================================================================

# Policy for Nova Forge Backend Applications
path "nova-forge/data/backend/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "nova-forge/data/backend" {
  capabilities = ["list"]
}

path "nova-forge/metadata/backend/*" {
  capabilities = ["list", "read", "delete"]
}

path "database/creds/nova-forge-backend" {
  capabilities = ["read"]
}

path "pki/issue/nova-forge-backend" {
  capabilities = ["create", "update"]
}

# Policy for Nova Forge UI Applications
path "nova-forge/data/ui/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "nova-forge/data/ui" {
  capabilities = ["list"]
}

path "nova-forge/metadata/ui/*" {
  capabilities = ["list", "read", "delete"]
}

path "pki/issue/nova-forge-ui" {
  capabilities = ["create", "update"]
}

# Policy for Nova Forge Infrastructure
path "nova-forge/data/infrastructure/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "nova-forge/data/infrastructure" {
  capabilities = ["list"]
}

path "nova-forge/metadata/infrastructure/*" {
  capabilities = ["list", "read", "delete"]
}

path "database/creds/nova-forge-infrastructure" {
  capabilities = ["read"]
}

# =============================================================================
# Database Secret Engine Policies
# =============================================================================

# Database credentials for different environments
path "database/creds/nova-forge-prod" {
  capabilities = ["read"]
}

path "database/creds/nova-forge-staging" {
  capabilities = ["read"]
}

path "database/creds/nova-forge-dev" {
  capabilities = ["read"]
}

path "database/creds/nova-forge-test" {
  capabilities = ["read"]
}

# =============================================================================
# AWS Secret Engine Policies
# =============================================================================

# AWS credentials for different services
path "aws/creds/nova-forge-s3" {
  capabilities = ["read"]
}

path "aws/creds/nova-forge-rds" {
  capabilities = ["read"]
}

path "aws/creds/nova-forge-eks" {
  capabilities = ["read"]
}

path "aws/creds/nova-forge-monitoring" {
  capabilities = ["read"]
}

# =============================================================================
# PKI Secret Engine Policies
# =============================================================================

# Certificate issuance for different components
path "pki/issue/nova-forge-backend" {
  capabilities = ["create", "update"]
}

path "pki/issue/nova-forge-ui" {
  capabilities = ["create", "update"]
}

path "pki/issue/nova-forge-internal" {
  capabilities = ["create", "update"]
}

path "pki/cert/ca" {
  capabilities = ["read"]
}

# =============================================================================
# Kubernetes Auth Method Policies
# =============================================================================

# Policy for Kubernetes service accounts
path "auth/kubernetes/role/nova-forge-backend" {
  capabilities = ["read", "update"]
}

path "auth/kubernetes/role/nova-forge-ui" {
  capabilities = ["read", "update"]
}

path "auth/kubernetes/role/nova-forge-infrastructure" {
  capabilities = ["read", "update"]
}

# =============================================================================
# Transit Secret Engine Policies
# =============================================================================

# Encryption/decryption capabilities
path "transit/encrypt/nova-forge-*" {
  capabilities = ["update"]
}

path "transit/decrypt/nova-forge-*" {
  capabilities = ["update"]
}

path "transit/datakey/plaintext/nova-forge-*" {
  capabilities = ["update"]
}

path "transit/datakey/wrapped/nova-forge-*" {
  capabilities = ["update"]
}

# =============================================================================
# Admin Policies
# =============================================================================

# Full administrative access for security team
path "*" {
  capabilities = ["create", "read", "update", "delete", "list", "sudo"]
}

# =============================================================================
# Audit Policies
# =============================================================================

# Audit log access for compliance
path "sys/audit" {
  capabilities = ["read", "list"]
}

path "sys/audit/*" {
  capabilities = ["read", "list"]
}

# =============================================================================
# Identity Secret Engine Policies
# =============================================================================

# Entity and group management
path "identity/entity" {
  capabilities = ["list"]
}

path "identity/entity/*" {
  capabilities = ["create", "read", "update", "delete"]
}

path "identity/group" {
  capabilities = ["list"]
}

path "identity/group/*" {
  capabilities = ["create", "read", "update", "delete"]
}

# =============================================================================
# Environment-Specific Policies
# =============================================================================

# Production environment policy
path "nova-forge/data/prod/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "nova-forge/metadata/prod/*" {
  capabilities = ["list", "read", "delete"]
}

# Staging environment policy
path "nova-forge/data/staging/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "nova-forge/metadata/staging/*" {
  capabilities = ["list", "read", "delete"]
}

# Development environment policy
path "nova-forge/data/dev/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "nova-forge/metadata/dev/*" {
  capabilities = ["list", "read", "delete"]
}

# Testing environment policy
path "nova-forge/data/test/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "nova-forge/metadata/test/*" {
  capabilities = ["list", "read", "delete"]
}

# =============================================================================
# Service-Specific Policies
# =============================================================================

# Monitoring service policy
path "nova-forge/data/monitoring/*" {
  capabilities = ["read", "list"]
}

path "database/creds/nova-forge-monitoring" {
  capabilities = ["read"]
}

# Backup service policy
path "nova-forge/data/backup/*" {
  capabilities = ["create", "read", "list"]
}

path "aws/creds/nova-forge-backup" {
  capabilities = ["read"]
}

# CI/CD service policy
path "nova-forge/data/cicd/*" {
  capabilities = ["read", "list"]
}

path "pki/issue/nova-forge-cicd" {
  capabilities = ["create", "update"]
}

# =============================================================================
# Compliance and Audit Policies
# =============================================================================

# Compliance officer read-only access
path "nova-forge/data/+/compliance/*" {
  capabilities = ["read", "list"]
}

path "nova-forge/metadata/+/compliance/*" {
  capabilities = ["read", "list"]
}

# Audit service policy
path "nova-forge/data/audit/*" {
  capabilities = ["create", "read", "list"]
}

path "sys/audit-hash/*" {
  capabilities = ["update"]
}

# =============================================================================
# Emergency Access Policies
# =============================================================================

# Break-glass emergency access
path "nova-forge/data/emergency/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "database/creds/nova-forge-emergency" {
  capabilities = ["read"]
}

# =============================================================================
# Kubernetes Secret Injection Policies
# =============================================================================

# Policy for secret injection into Kubernetes
path "kubernetes/creds/nova-forge-*" {
  capabilities = ["read"]
}

path "kubernetes/config" {
  capabilities = ["read"]
}

# =============================================================================
# Certificate Authority Policies
# =============================================================================

# Internal CA management
path "pki_int/issue/*" {
  capabilities = ["create", "update"]
}

path "pki_int/cert/ca" {
  capabilities = ["read"]
}

path "pki_int/cert/ca_chain" {
  capabilities = ["read"]
}

# =============================================================================
# LDAP/Active Directory Integration Policies
# =============================================================================

# LDAP authentication and authorization
path "auth/ldap/groups/*" {
  capabilities = ["read"]
}

path "auth/ldap/users/*" {
  capabilities = ["read"]
}

# =============================================================================
# Custom Secret Engine Policies
# =============================================================================

# Nova Forge custom secret engine
path "nova-forge-custom/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

# API key management
path "api-keys/nova-forge/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

# SSH certificate authority
path "ssh-client-signer/sign/nova-forge-*" {
  capabilities = ["create", "update"]
}

path "ssh-host-signer/sign/nova-forge-*" {
  capabilities = ["create", "update"]
}