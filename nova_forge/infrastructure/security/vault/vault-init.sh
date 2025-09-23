#!/bin/bash
# Vault Initialization Script for Nova Forge
# Part of DEVOPS-001: Security Infrastructure Enhancement

set -e

VAULT_ADDR=${VAULT_ADDR:-"http://vault.vault-system.svc.cluster.local:8200"}
VAULT_NAMESPACE=${VAULT_NAMESPACE:-"vault-system"}

echo "🔒 Initializing HashiCorp Vault for Nova Forge..."

# Wait for Vault to be ready
echo "⏳ Waiting for Vault to be ready..."
until curl -s "$VAULT_ADDR/v1/sys/health" > /dev/null; do
  echo "Waiting for Vault to start..."
  sleep 5
done

# Check if Vault is already initialized
if curl -s "$VAULT_ADDR/v1/sys/init" | grep -q '"initialized":true'; then
  echo "✅ Vault is already initialized"
else
  echo "🚀 Initializing Vault..."

  # Initialize Vault
  INIT_OUTPUT=$(curl -s -X PUT -d '{"secret_shares": 5, "secret_threshold": 3}' "$VAULT_ADDR/v1/sys/init")

  # Extract keys and root token
  echo "$INIT_OUTPUT" > /tmp/vault-init.json

  # Store unseal keys and root token securely
  echo "🔑 Vault initialization complete!"
  echo "⚠️  IMPORTANT: Store the following keys securely!"
  echo "Root Token: $(echo $INIT_OUTPUT | jq -r '.root_token')"
  echo "Unseal Keys:"
  echo "$INIT_OUTPUT" | jq -r '.keys[]'

  # Unseal Vault with first 3 keys
  KEYS=($(echo "$INIT_OUTPUT" | jq -r '.keys[]'))
  for i in {0..2}; do
    curl -s -X PUT -d "{\"key\": \"${KEYS[$i]}\"}" "$VAULT_ADDR/v1/sys/unseal"
  done

  # Set root token for subsequent operations
  ROOT_TOKEN=$(echo $INIT_OUTPUT | jq -r '.root_token')
  export VAULT_TOKEN=$ROOT_TOKEN
fi

# Check if Vault is unsealed
if curl -s "$VAULT_ADDR/v1/sys/seal-status" | grep -q '"sealed":false'; then
  echo "✅ Vault is unsealed and ready"
else
  echo "❌ Vault is still sealed. Manual unseal required."
  exit 1
fi

# Enable secret engines
echo "🔧 Configuring Vault secret engines..."

# Enable KV v2 secret engine
curl -s -X POST -H "X-Vault-Token: $VAULT_TOKEN" \
  -d '{"type": "kv", "options": {"version": "2"}}' \
  "$VAULT_ADDR/v1/sys/mounts/secret"

# Enable database secret engine
curl -s -X POST -H "X-Vault-Token: $VAULT_TOKEN" \
  -d '{"type": "database"}' \
  "$VAULT_ADDR/v1/sys/mounts/database"

# Enable transit engine for encryption
curl -s -X POST -H "X-Vault-Token: $VAULT_TOKEN" \
  -d '{"type": "transit"}' \
  "$VAULT_ADDR/v1/sys/mounts/transit"

# Enable PKI engine for certificates
curl -s -X POST -H "X-Vault-Token: $VAULT_TOKEN" \
  -d '{"type": "pki"}' \
  "$VAULT_ADDR/v1/sys/mounts/pki"

# Configure Kubernetes auth method
echo "🔧 Configuring Kubernetes authentication..."

# Enable Kubernetes auth
curl -s -X POST -H "X-Vault-Token: $VAULT_TOKEN" \
  -d '{"type": "kubernetes"}' \
  "$VAULT_ADDR/v1/sys/auth/kubernetes"

# Get Kubernetes service account token
K8S_HOST="https://kubernetes.default.svc"
K8S_CACERT=$(cat /var/run/secrets/kubernetes.io/serviceaccount/ca.crt | base64 -w 0)
TOKEN_REVIEWER_JWT=$(cat /var/run/secrets/kubernetes.io/serviceaccount/token)

# Configure Kubernetes auth
curl -s -X POST -H "X-Vault-Token: $VAULT_TOKEN" \
  -d "{
    \"kubernetes_host\": \"$K8S_HOST\",
    \"kubernetes_ca_cert\": \"$(echo $K8S_CACERT | base64 -d)\",
    \"token_reviewer_jwt\": \"$TOKEN_REVIEWER_JWT\"
  }" \
  "$VAULT_ADDR/v1/auth/kubernetes/config"

# Create policies
echo "📋 Creating Vault policies..."

# Nova Forge Application Policy
curl -s -X PUT -H "X-Vault-Token: $VAULT_TOKEN" \
  -d '{"policy": "path \"secret/data/nova-forge/app/*\" { capabilities = [\"read\"] } path \"secret/data/nova-forge/database/*\" { capabilities = [\"read\"] }"}' \
  "$VAULT_ADDR/v1/sys/policies/acl/nova-forge-app"

# Nova Forge Admin Policy
curl -s -X PUT -H "X-Vault-Token: $VAULT_TOKEN" \
  -d '{"policy": "path \"secret/data/nova-forge/*\" { capabilities = [\"create\", \"read\", \"update\", \"delete\", \"list\"] }"}' \
  "$VAULT_ADDR/v1/sys/policies/acl/nova-forge-admin"

# Create Kubernetes role for Nova Forge
curl -s -X POST -H "X-Vault-Token: $VAULT_TOKEN" \
  -d '{
    "bound_service_account_names": ["nova-forge", "nova-forge-api"],
    "bound_service_account_namespaces": ["nova-forge", "nova-forge-dev", "nova-forge-staging", "nova-forge-prod"],
    "policies": ["nova-forge-app"],
    "ttl": "24h"
  }' \
  "$VAULT_ADDR/v1/auth/kubernetes/role/nova-forge"

# Create some initial secrets for Nova Forge
echo "🔐 Creating initial secrets..."

# Database connection secrets
curl -s -X POST -H "X-Vault-Token: $VAULT_TOKEN" \
  -d '{
    "data": {
      "username": "nova_forge_user",
      "password": "CHANGE_ME_IN_PRODUCTION",
      "host": "postgres.nova-forge.svc.cluster.local",
      "port": "5432",
      "database": "nova_forge"
    }
  }' \
  "$VAULT_ADDR/v1/secret/data/nova-forge/database/postgres"

# API keys and tokens
curl -s -X POST -H "X-Vault-Token: $VAULT_TOKEN" \
  -d '{
    "data": {
      "secret_key": "CHANGE_ME_IN_PRODUCTION",
      "jwt_secret": "CHANGE_ME_IN_PRODUCTION",
      "encryption_key": "CHANGE_ME_IN_PRODUCTION"
    }
  }' \
  "$VAULT_ADDR/v1/secret/data/nova-forge/app/api-keys"

# External service credentials
curl -s -X POST -H "X-Vault-Token: $VAULT_TOKEN" \
  -d '{
    "data": {
      "github_token": "CHANGE_ME_IN_PRODUCTION",
      "slack_webhook": "CHANGE_ME_IN_PRODUCTION",
      "monitoring_api_key": "CHANGE_ME_IN_PRODUCTION"
    }
  }' \
  "$VAULT_ADDR/v1/secret/data/nova-forge/external-apis/tokens"

# Create transit encryption key
curl -s -X POST -H "X-Vault-Token: $VAULT_TOKEN" \
  "$VAULT_ADDR/v1/transit/keys/nova-forge-encryption"

echo "✅ Vault initialization complete!"
echo "🔒 Vault is ready for Nova Forge applications"
echo ""
echo "Next steps:"
echo "1. Store the root token and unseal keys securely"
echo "2. Configure applications to use Vault for secrets"
echo "3. Set up backup and recovery procedures"
echo "4. Configure monitoring and alerting"
echo ""
echo "Vault UI available at: $VAULT_ADDR/ui"