# Nova Forge Deployment Guide

This guide covers deploying Nova Forge with the new YAML configuration system across different environments.

## Pre-Deployment Checklist

### 1. Configuration Migration (if upgrading)

```bash
# Run migration from old .env system
python scripts/migrate_config_to_yaml.py

# Review migration report
cat migration_report.md

# Verify configuration
python -c "from forge_orchestrator.config_yaml import get_config; print('✓ Config valid')"
```

### 2. Environment Setup

```bash
# Generate secure secrets
export JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export JWT_REFRESH_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"

# Save secrets securely (choose one method)
# Option A: Environment file (not committed)
echo "JWT_SECRET_KEY=$JWT_SECRET_KEY" >> .env.secrets
echo "JWT_REFRESH_SECRET_KEY=$JWT_REFRESH_SECRET_KEY" >> .env.secrets

# Option B: Key management service
aws secretsmanager put-secret-value --secret-id nova-forge/jwt-secret --secret-string "$JWT_SECRET_KEY"

# Option C: Kubernetes secrets
kubectl create secret generic nova-forge-secrets \
  --from-literal=jwt-secret-key="$JWT_SECRET_KEY" \
  --from-literal=jwt-refresh-secret-key="$JWT_REFRESH_SECRET_KEY"
```

## Development Deployment

### Local Development

```bash
# 1. Clone repository
git clone <repository-url>
cd nova_forge

# 2. Basic configuration (uses defaults)
cp nova_forge_config.yml nova_forge_config_dev.yml

# 3. Set minimal secrets
export FORGE_JWT_SECRET_KEY="dev-secret-key-32-characters-long"
export FORGE_JWT_REFRESH_SECRET_KEY="dev-refresh-secret-32-chars-long"

# 4. Install dependencies
cd backend/forge_orchestrator
pip install -r requirements.txt

# 5. Run migrations (SQLite auto-created)
python -m alembic upgrade head

# 6. Start development server
python -m uvicorn forge_orchestrator.app:app --reload --host 0.0.0.0 --port 8000

# 7. Start UI (separate terminal)
cd ../../ui
npm install
npm run dev
```

### Docker Development

```bash
# 1. Create development configuration
cat > nova_forge_config_dev.yml << EOF
environment:
  name: development
  debug: true

database:
  url: "sqlite:///./nova_forge_dev.db"

redis:
  url: null  # Uses in-memory fallback

connectors:
  use_simulated: true  # No AI CLIs required
EOF

# 2. Build and run
docker-compose -f docker-compose.dev.yml up --build
```

## Staging Deployment

### Traditional Server Deployment

```bash
# 1. Server preparation
sudo apt update && sudo apt install -y python3.11 python3-pip postgresql redis-server nginx

# 2. Database setup
sudo -u postgres psql << EOF
CREATE DATABASE nova_forge_staging;
CREATE USER nova_forge WITH PASSWORD 'staging_password_here';
GRANT ALL PRIVILEGES ON DATABASE nova_forge_staging TO nova_forge;
EOF

# 3. Application setup
sudo useradd -r -s /bin/false nova-forge
sudo mkdir -p /opt/nova-forge
sudo chown nova-forge:nova-forge /opt/nova-forge

# 4. Deploy application
sudo -u nova-forge git clone <repo> /opt/nova-forge/app
cd /opt/nova-forge/app

# 5. Configuration
sudo -u nova-forge tee nova_forge_config.yml << EOF
environment:
  name: staging
  debug: false
  public_url: "https://staging.nova-forge.com"

database:
  url: "postgresql://nova_forge:staging_password_here@localhost:5432/nova_forge_staging"

redis:
  url: "redis://localhost:6379/1"

authentication:
  registration:
    require_email_verification: true

security:
  enabled: true
  features:
    rate_limiting: true
    request_logging: true
EOF

# 6. Environment secrets
sudo -u nova-forge tee .env.secrets << EOF
FORGE_JWT_SECRET_KEY=your_staging_jwt_secret_32_plus_chars
FORGE_JWT_REFRESH_SECRET_KEY=your_staging_refresh_secret_32_plus_chars
FORGE_BOOTSTRAP_ADMIN_PASSWORD=secure_admin_password
EOF

# 7. Install and start
sudo -u nova-forge pip install -r backend/forge_orchestrator/requirements.txt
sudo -u nova-forge bash -c 'source .env.secrets && python -m alembic upgrade head'

# 8. Systemd service
sudo tee /etc/systemd/system/nova-forge.service << EOF
[Unit]
Description=Nova Forge Orchestrator
After=network.target postgresql.service redis.service

[Service]
Type=exec
User=nova-forge
Group=nova-forge
WorkingDirectory=/opt/nova-forge/app/backend/forge_orchestrator
EnvironmentFile=/opt/nova-forge/app/.env.secrets
ExecStart=/usr/bin/python3 -m uvicorn forge_orchestrator.app:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl enable --now nova-forge.service
```

### Docker Staging

```bash
# 1. Create staging configuration
cat > nova_forge_config_staging.yml << EOF
environment:
  name: staging
  public_url: "https://staging.nova-forge.com"

database:
  url: "postgresql://nova_forge:${DB_PASSWORD}@postgres:5432/nova_forge"

redis:
  url: "redis://redis:6379/0"

security:
  enabled: true
EOF

# 2. Docker Compose for staging
cat > docker-compose.staging.yml << EOF
version: '3.8'

services:
  postgres:
    image: postgres:15
    environment:
      POSTGRES_DB: nova_forge
      POSTGRES_USER: nova_forge
      POSTGRES_PASSWORD: \${DB_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    networks:
      - nova-forge

  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data
    networks:
      - nova-forge

  nova-forge:
    build: .
    environment:
      FORGE_JWT_SECRET_KEY: \${JWT_SECRET_KEY}
      FORGE_JWT_REFRESH_SECRET_KEY: \${JWT_REFRESH_SECRET_KEY}
      FORGE_BOOTSTRAP_ADMIN_PASSWORD: \${ADMIN_PASSWORD}
    volumes:
      - ./nova_forge_config_staging.yml:/app/nova_forge_config.yml:ro
    ports:
      - "8000:8000"
    depends_on:
      - postgres
      - redis
    networks:
      - nova-forge

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - /etc/letsencrypt:/etc/letsencrypt:ro
    depends_on:
      - nova-forge
    networks:
      - nova-forge

volumes:
  postgres_data:
  redis_data:

networks:
  nova-forge:
EOF

# 3. Environment file
cat > .env.staging << EOF
DB_PASSWORD=secure_database_password
JWT_SECRET_KEY=$(python -c 'import secrets; print(secrets.token_urlsafe(32))')
JWT_REFRESH_SECRET_KEY=$(python -c 'import secrets; print(secrets.token_urlsafe(32))')
ADMIN_PASSWORD=secure_admin_password
EOF

# 4. Deploy
docker-compose -f docker-compose.staging.yml --env-file .env.staging up -d
```

## Production Deployment

### Kubernetes Deployment

```bash
# 1. Create namespace
kubectl create namespace nova-forge

# 2. Database setup (using Cloud SQL as example)
gcloud sql instances create nova-forge-prod \
  --database-version=POSTGRES_15 \
  --tier=db-custom-2-4096 \
  --region=us-central1

gcloud sql databases create nova_forge --instance=nova-forge-prod
gcloud sql users create nova_forge --instance=nova-forge-prod --password=secure_password

# 3. Secrets
kubectl create secret generic nova-forge-secrets -n nova-forge \
  --from-literal=jwt-secret-key="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')" \
  --from-literal=jwt-refresh-secret-key="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')" \
  --from-literal=database-password="secure_password" \
  --from-literal=admin-password="admin_password"

# 4. ConfigMap for main configuration
kubectl create configmap nova-forge-config -n nova-forge \
  --from-file=nova_forge_config.yml=nova_forge_config_prod.yml

# 5. Deployment manifest
cat > k8s-production.yml << EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nova-forge
  namespace: nova-forge
spec:
  replicas: 3
  selector:
    matchLabels:
      app: nova-forge
  template:
    metadata:
      labels:
        app: nova-forge
    spec:
      containers:
      - name: nova-forge
        image: nova-forge:latest
        ports:
        - containerPort: 8000
        env:
        - name: FORGE_JWT_SECRET_KEY
          valueFrom:
            secretKeyRef:
              name: nova-forge-secrets
              key: jwt-secret-key
        - name: FORGE_JWT_REFRESH_SECRET_KEY
          valueFrom:
            secretKeyRef:
              name: nova-forge-secrets
              key: jwt-refresh-secret-key
        - name: FORGE_DATABASE_PASSWORD
          valueFrom:
            secretKeyRef:
              name: nova-forge-secrets
              key: database-password
        - name: FORGE_BOOTSTRAP_ADMIN_PASSWORD
          valueFrom:
            secretKeyRef:
              name: nova-forge-secrets
              key: admin-password
        volumeMounts:
        - name: config
          mountPath: /app/nova_forge_config.yml
          subPath: nova_forge_config.yml
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
      volumes:
      - name: config
        configMap:
          name: nova-forge-config
---
apiVersion: v1
kind: Service
metadata:
  name: nova-forge-service
  namespace: nova-forge
spec:
  selector:
    app: nova-forge
  ports:
  - port: 80
    targetPort: 8000
  type: LoadBalancer
EOF

kubectl apply -f k8s-production.yml
```

### AWS ECS Deployment

```bash
# 1. Create production configuration
cat > nova_forge_config_prod.yml << EOF
environment:
  name: production
  debug: false
  public_url: "https://nova-forge.com"

database:
  url: "postgresql://nova_forge:{{password}}@nova-forge-prod.cluster-xyz.us-west-2.rds.amazonaws.com:5432/nova_forge"

redis:
  url: "redis://nova-forge-cache.xyz.cache.amazonaws.com:6379"

security:
  enabled: true
  features:
    rate_limiting: true
    request_logging: true
    security_headers: true
    authentication_required: true

observability:
  tracing:
    sample_rate: 0.1  # 10% sampling in production
    console_export: false
EOF

# 2. ECS Task Definition
cat > ecs-task-definition.json << EOF
{
  "family": "nova-forge-prod",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "1024",
  "memory": "2048",
  "executionRoleArn": "arn:aws:iam::account:role/ecsTaskExecutionRole",
  "taskRoleArn": "arn:aws:iam::account:role/nova-forge-task-role",
  "containerDefinitions": [
    {
      "name": "nova-forge",
      "image": "your-registry/nova-forge:latest",
      "portMappings": [
        {
          "containerPort": 8000,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {
          "name": "FORGE_ENVIRONMENT",
          "value": "production"
        }
      ],
      "secrets": [
        {
          "name": "FORGE_JWT_SECRET_KEY",
          "valueFrom": "arn:aws:secretsmanager:region:account:secret:nova-forge/jwt-secret"
        },
        {
          "name": "FORGE_JWT_REFRESH_SECRET_KEY",
          "valueFrom": "arn:aws:secretsmanager:region:account:secret:nova-forge/jwt-refresh-secret"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/nova-forge-prod",
          "awslogs-region": "us-west-2",
          "awslogs-stream-prefix": "ecs"
        }
      },
      "healthCheck": {
        "command": ["CMD-SHELL", "curl -f http://localhost:8000/health || exit 1"],
        "interval": 30,
        "timeout": 5,
        "retries": 3
      }
    }
  ]
}
EOF

# 3. Deploy
aws ecs register-task-definition --cli-input-json file://ecs-task-definition.json
aws ecs update-service --cluster nova-forge-prod --service nova-forge --task-definition nova-forge-prod
```

## Environment-Specific Configurations

### Development (nova_forge_config_dev.yml)
```yaml
environment:
  name: development
  debug: true

database:
  url: "sqlite:///./nova_forge_dev.db"
  echo_sql: true

redis:
  url: null  # In-memory fallback

security:
  enabled: false

connectors:
  use_simulated: true  # No AI CLIs required
```

### Staging (nova_forge_config_staging.yml)
```yaml
environment:
  name: staging
  debug: false
  public_url: "https://staging.nova-forge.com"

database:
  url: "postgresql://nova_forge:password@staging-db:5432/nova_forge"

redis:
  url: "redis://staging-cache:6379/0"

authentication:
  registration:
    require_email_verification: true

security:
  enabled: true
  features:
    rate_limiting: true
    request_logging: true
```

### Production (nova_forge_config_prod.yml)
```yaml
environment:
  name: production
  debug: false
  public_url: "https://nova-forge.com"

database:
  url: "postgresql://nova_forge:${DATABASE_PASSWORD}@prod-db:5432/nova_forge"
  pool:
    size: 20
    max_overflow: 40

redis:
  url: "redis://prod-cache:6379/0"
  password: "${REDIS_PASSWORD}"

authentication:
  registration:
    require_email_verification: true
  password:
    require_uppercase: true
    require_lowercase: true
    require_numbers: true
    require_special_chars: true

security:
  enabled: true
  features:
    rate_limiting: true
    request_logging: true
    security_headers: true
    authentication_required: true

observability:
  tracing:
    sample_rate: 0.1
    console_export: false
  metrics:
    export_interval_ms: 60000

external_services:
  email:
    enabled: true
    from_address: "noreply@nova-forge.com"
    smtp:
      host: "smtp.sendgrid.net"
      port: 587
      username: "apikey"
      password: "${SENDGRID_API_KEY}"
```

## Health Checks and Monitoring

### Application Health Check
```bash
# Basic health check
curl http://localhost:8000/health

# Detailed health with configuration validation
curl http://localhost:8000/health/detailed
```

### Configuration Validation
```bash
# Validate configuration before deployment
python -c "
from forge_orchestrator.config_yaml import get_config
try:
    config = get_config()
    print('✓ Configuration is valid')
    print(f'Environment: {config.environment.name}')
    print(f'Database: {config.database.url}')
    print(f'Redis: {config.redis.url or \"In-memory fallback\"}')
except Exception as e:
    print(f'✗ Configuration error: {e}')
    exit(1)
"
```

### Monitoring Setup
```bash
# Prometheus configuration for Nova Forge metrics
curl http://localhost:8000/metrics

# OpenTelemetry tracing (if configured)
# Check observability.tracing.otlp.endpoint in config
```

## Rollback Procedures

### Configuration Rollback
```bash
# 1. Keep previous working configuration
cp nova_forge_config.yml nova_forge_config.yml.backup

# 2. If deployment fails, rollback
mv nova_forge_config.yml.backup nova_forge_config.yml

# 3. Restart services
sudo systemctl restart nova-forge
# OR
kubectl rollout restart deployment/nova-forge -n nova-forge
```

### Database Migration Rollback
```bash
# Check migration history
python -m alembic history

# Rollback to previous version
python -m alembic downgrade -1

# Or rollback to specific revision
python -m alembic downgrade abc123
```

## Troubleshooting

### Common Deployment Issues

1. **Configuration not found**
   ```bash
   # Check config file location
   python -c "from forge_orchestrator.config_yaml import NovaForgeConfigLoader; print(NovaForgeConfigLoader._find_config_file())"
   ```

2. **JWT secret too short**
   ```bash
   # Generate proper secrets
   python -c "import secrets; print(f'FORGE_JWT_SECRET_KEY={secrets.token_urlsafe(32)}')"
   ```

3. **Database connection failed**
   ```bash
   # Test database connection
   python -c "
   from forge_orchestrator.config_yaml import get_config
   from sqlalchemy import create_engine
   config = get_config()
   engine = create_engine(config.database.url)
   conn = engine.connect()
   print('✓ Database connection successful')
   conn.close()
   "
   ```

4. **Redis connection failed**
   ```bash
   # Test Redis connection (if configured)
   python -c "
   from forge_orchestrator.config_yaml import get_config
   import redis
   config = get_config()
   if config.redis.url:
       r = redis.from_url(config.redis.url)
       r.ping()
       print('✓ Redis connection successful')
   else:
       print('ℹ Redis not configured, using in-memory fallback')
   "
   ```

5. **Environment overrides not working**
   ```bash
   # Test environment variable override
   FORGE_DATABASE_URL="sqlite:///test.db" python -c "
   from forge_orchestrator.config_yaml import get_config
   print(f'Database URL: {get_config().database.url}')
   "
   ```

## Security Checklist

- [ ] JWT secrets are at least 32 characters
- [ ] Database credentials are secure
- [ ] Redis password set (if exposed)
- [ ] HTTPS enabled in production
- [ ] Security features enabled in production
- [ ] Rate limiting configured
- [ ] Audit logging enabled
- [ ] Secrets stored in secure key management
- [ ] Regular security updates planned

## Performance Tuning

### Database Optimization
```yaml
database:
  pool:
    size: 20              # Adjust based on concurrent users
    max_overflow: 40      # 2x pool size
    timeout: 30
    recycle_seconds: 3600 # Recycle connections hourly
```

### Redis Optimization
```yaml
redis:
  socket_timeout: 5.0
  retry_attempts: 3
  session_expiry_hours: 24  # Adjust based on user patterns
```

### Observability Optimization
```yaml
observability:
  tracing:
    sample_rate: 0.1  # 10% in production, 1.0 in dev
  metrics:
    export_interval_ms: 60000  # 1 minute intervals
```