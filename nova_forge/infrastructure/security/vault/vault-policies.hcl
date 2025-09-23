# HashiCorp Vault Policies for Nova Forge
# Part of DEVOPS-001: Security Infrastructure Enhancement

# Nova Forge Application Policy
# Allows applications to read their specific secrets
path "secret/data/nova-forge/app/*" {
  capabilities = ["read"]
}

path "secret/data/nova-forge/database/*" {
  capabilities = ["read"]
}

path "secret/data/nova-forge/external-apis/*" {
  capabilities = ["read"]
}

# Nova Forge Admin Policy
# Full access to Nova Forge secrets for administrative tasks
path "secret/data/nova-forge/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "secret/metadata/nova-forge/*" {
  capabilities = ["list"]
}

# Authentication token management
path "auth/token/lookup-self" {
  capabilities = ["read"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}

path "auth/token/revoke-self" {
  capabilities = ["update"]
}

# Development Environment Policy
# Limited access for development and testing
path "secret/data/nova-forge/dev/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "secret/data/nova-forge/test/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

# Staging Environment Policy
path "secret/data/nova-forge/staging/*" {
  capabilities = ["read"]
}

# Production Environment Policy (most restrictive)
path "secret/data/nova-forge/prod/*" {
  capabilities = ["read"]
}

# Database Credentials Policy
# For database connection secrets
path "database/creds/nova-forge-*" {
  capabilities = ["read"]
}

path "database/config/nova-forge-*" {
  capabilities = ["read", "list"]
}

# Transit Engine for Encryption
# For application-level encryption/decryption
path "transit/encrypt/nova-forge-*" {
  capabilities = ["update"]
}

path "transit/decrypt/nova-forge-*" {
  capabilities = ["update"]
}

# PKI for Certificate Management
path "pki/issue/nova-forge-*" {
  capabilities = ["create", "update"]
}

path "pki/cert/ca" {
  capabilities = ["read"]
}

# Kubernetes Service Account Policy
# For pods to authenticate with Vault
path "auth/kubernetes/login" {
  capabilities = ["create", "update"]
}

# CI/CD Pipeline Policy
# For automated deployments and testing
path "secret/data/nova-forge/ci-cd/*" {
  capabilities = ["read"]
}

path "auth/jwt/login" {
  capabilities = ["create", "update"]
}

# Monitoring and Metrics Policy
# For Prometheus and other monitoring tools
path "sys/metrics" {
  capabilities = ["read"]
}

path "sys/health" {
  capabilities = ["read"]
}

# Audit Log Access (read-only)
path "sys/audit" {
  capabilities = ["read", "list"]
}

# Secret Engine Management (for administrators)
path "sys/mounts/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "sys/auth/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

# Policy Management
path "sys/policies/acl/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

# Token Management for Service Accounts
path "auth/token/create" {
  capabilities = ["create", "update"]
}

path "auth/token/create/nova-forge-*" {
  capabilities = ["create", "update"]
}