# Nova Forge Secrets Management Guide

This guide describes how to supply production secrets via a managed secrets store instead of committing values to `.env` files.

## Required secrets

| Key | Description | Notes |
| --- | --- | --- |
| `FORGE_DATABASE_URL` | SQLAlchemy connection string for the primary database. | Use a managed Postgres instance in production. |
| `FORGE_REDIS_URL` | Redis connection string for cache/session storage. | Prefer `rediss://` when TLS is enabled. |
| `JWT_SECRET_KEY` | HMAC secret shared with the API and UI for signing tokens. | Generate at least 32 random bytes. |
| `NEXT_PUBLIC_WS_URL` | Frontend WebSocket base URL for realtime dashboards. | Example `ws://gateway.example.com:8502/ws`. |

Additional optional keys (telemetry, connector commands, etc.) can be migrated as your infrastructure grows.

## Recommended workflow

1. **Store secrets centrally** – choose the platform that matches your deployment:
   - **GitHub Actions**: add the keys under *Settings → Secrets and variables → Actions* using the names above.
   - **Kubernetes**: create a `Secret` (see template below) or use an ExternalSecret controller wired to your cloud secret manager.
   - **Helm / Terraform**: expose the values as inputs and inject them as environment variables during deployment.

2. **Inject values at deploy time** – the application already reads configuration from environment variables (`forge_orchestrator/forge_orchestrator/config.py`).  Make sure your deployment tooling exports the secrets before the service starts.

3. **Keep templates secret-free** – the new [`config/production.env.template`](../../config/production.env.template) shows the expected keys with placeholder lookups so you can document defaults without storing actual credentials.

## Kubernetes secret template

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: forge-runtime-secrets
  namespace: nova-forge-prod
type: Opaque
stringData:
  FORGE_DATABASE_URL: "{{managed-secret:forge/database_url}}"
  FORGE_REDIS_URL: "{{managed-secret:forge/redis_url}}"
  JWT_SECRET_KEY: "{{managed-secret:forge/jwt_secret_key}}"
```

Apply this manifest after replacing the placeholders with the integration your secret manager expects (for example, rendered by Helm, Kustomize, or an ExternalSecret operator).

## CI validation

The repository now contains `scripts/ensure_required_secrets.py`, which fails if any required secret is missing or obviously insecure.  The new `config-secrets-validation` workflow runs this script for every push/PR so misconfigured deployments are caught before production.

To run locally:

```bash
FORGE_DATABASE_URL=postgresql://user:pass@host/db \
FORGE_REDIS_URL=redis://localhost:6379/0 \
JWT_SECRET_KEY=$(openssl rand -hex 32) \
python scripts/ensure_required_secrets.py
```

The command exits `0` when all values are present.
