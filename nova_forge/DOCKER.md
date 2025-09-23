# Nova Forge Docker Deployment Guide

This guide explains how to deploy Nova Forge using Docker containers for both development and production environments.

## Architecture

Nova Forge consists of the following containerized services:

- **Frontend**: Next.js application (Port 3000)
- **Backend**: FastAPI application (Port 8000)
- **PostgreSQL**: Database (Port 5432)
- **Redis**: Cache and message broker (Port 6379)
- **Jaeger**: Distributed tracing (Port 16686) - Optional

## Prerequisites

- Docker 20.10+
- Docker Compose 2.0+
- 4GB+ RAM available for containers
- 10GB+ disk space

## Quick Start

### Production Deployment

1. **Configure environment variables:**
   ```bash
   cp .env.docker .env.production
   # Edit .env.production with your secure passwords
   ```

2. **Start the application:**
   ```bash
   ./scripts/docker-start.sh
   ```

3. **Access the application:**
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - Jaeger UI: http://localhost:16686

### Development Environment

1. **Start development services:**
   ```bash
   ./scripts/docker-dev.sh
   ```

2. **Access development environment:**
   - Frontend (Hot Reload): http://localhost:3000
   - Backend API (Hot Reload): http://localhost:8000

## Manual Docker Commands

### Production Build and Start

```bash
# Build images
docker-compose --env-file .env.docker build

# Start services
docker-compose --env-file .env.docker up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

### Development Build and Start

```bash
# Build development images
docker-compose -f docker-compose.dev.yml build

# Start development services
docker-compose -f docker-compose.dev.yml up -d

# View logs
docker-compose -f docker-compose.dev.yml logs -f

# Stop development services
docker-compose -f docker-compose.dev.yml down
```

## Environment Configuration

### Production (.env.docker)
- PostgreSQL database with persistent volumes
- Redis with authentication
- Optimized container images
- Health checks enabled
- OpenTelemetry tracing with Jaeger

### Development (.env.dev)
- SQLite database (local file)
- Hot reload for backend and frontend
- Debug logging enabled
- Simplified Redis setup
- Source code mounted as volumes

## Service Health Checks

All services include health checks that verify:

- **Frontend**: HTTP response from web server
- **Backend**: FastAPI health endpoint
- **PostgreSQL**: Database connection
- **Redis**: Redis ping command

## Troubleshooting

### Service Not Starting

1. Check service logs:
   ```bash
   docker-compose logs [service-name]
   ```

2. Check container status:
   ```bash
   docker ps -a
   ```

3. Restart specific service:
   ```bash
   docker-compose restart [service-name]
   ```

### Database Issues

1. Check PostgreSQL logs:
   ```bash
   docker-compose logs postgres
   ```

2. Connect to database:
   ```bash
   docker exec -it nova-forge-postgres psql -U nova_forge -d nova_forge
   ```

3. Reset database (⚠️ DATA LOSS):
   ```bash
   docker-compose down -v
   docker-compose up -d
   ```

### Frontend Build Issues

1. Clear Next.js cache:
   ```bash
   docker-compose exec frontend rm -rf .next
   docker-compose restart frontend
   ```

2. Rebuild frontend image:
   ```bash
   docker-compose build frontend --no-cache
   ```

### Backend Issues

1. Check Python dependencies:
   ```bash
   docker-compose exec backend pip list
   ```

2. Check environment variables:
   ```bash
   docker-compose exec backend env | grep FORGE_
   ```

## Performance Optimization

### Production Optimization

1. **Multi-stage builds**: Images use multi-stage builds to minimize size
2. **Non-root users**: All containers run with non-root users
3. **Resource limits**: Configure CPU/memory limits in docker-compose.yml:
   ```yaml
   deploy:
     resources:
       limits:
         cpus: '0.5'
         memory: 512M
   ```

### Development Optimization

1. **Volume mounting**: Source code is mounted for hot reload
2. **Simplified builds**: Development images prioritize build speed
3. **Local database**: SQLite reduces container overhead

## Security Considerations

1. **Secrets Management**:
   - Use strong passwords in .env.docker
   - Never commit .env files to version control
   - Consider using Docker secrets in production

2. **Network Security**:
   - Services communicate over internal Docker network
   - Only necessary ports are exposed to host

3. **Container Security**:
   - Non-root users in all containers
   - Minimal base images (Alpine Linux)
   - Regular security updates

## Monitoring and Observability

### Built-in Monitoring

1. **Health Checks**: All services have health endpoints
2. **Logging**: Centralized logging with docker-compose logs
3. **Tracing**: OpenTelemetry integration with Jaeger

### External Monitoring

To add external monitoring tools:

```yaml
# Add to docker-compose.yml
monitoring:
  image: prom/prometheus
  ports:
    - "9090:9090"
  # Configure monitoring stack
```

## Backup and Recovery

### Database Backup

```bash
# Backup PostgreSQL
docker exec nova-forge-postgres pg_dump -U nova_forge nova_forge > backup.sql

# Restore PostgreSQL
docker exec -i nova-forge-postgres psql -U nova_forge nova_forge < backup.sql
```

### Volume Backup

```bash
# Backup all volumes
docker run --rm -v nova-forge_postgres_data:/data -v $(pwd):/backup ubuntu tar czf /backup/postgres_backup.tar.gz /data
```

## Advanced Configuration

### Custom Domains

Update docker-compose.yml to use custom domains:

```yaml
environment:
  NEXT_PUBLIC_APP_URL: https://your-domain.com
```

### SSL/TLS

For HTTPS support, add a reverse proxy (nginx/traefik) configuration.

### Scaling

Scale specific services:

```bash
docker-compose up -d --scale backend=3
```

## Support

For additional help:

1. Check the logs: `docker-compose logs -f`
2. Review container health: `docker ps`
3. Inspect service configuration: `docker-compose config`
4. Consult the main README.md for application-specific documentation