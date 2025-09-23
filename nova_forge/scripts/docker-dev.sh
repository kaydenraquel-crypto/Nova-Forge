#!/bin/bash
# Nova Forge Development Environment Docker Script

set -e

echo "🛠️  Starting Nova Forge Development Environment..."

# Check if Docker is running
if ! docker info >/dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker and try again."
    exit 1
fi

# Create development environment file if it doesn't exist
if [ ! -f .env.dev ]; then
    echo "⚠️  .env.dev not found. Creating from template..."
    cat > .env.dev << EOF
# Nova Forge Development Environment
FORGE_ENV=development
FORGE_DATABASE_URL=sqlite:///./nova_forge.db
FORGE_REDIS_URL=redis://:nova_forge_redis@redis:6379/0
FORGE_SQL_ECHO=true
FORGE_LANGGRAPH_ENABLED=false
FORGE_ALLOW_MOCK_AGENTS=true
FORGE_USE_SIMULATED_CONNECTORS=true
FORGE_CONNECTOR_TIMEOUT_SECONDS=300
EOF
fi

# Build and start development services
echo "🔨 Building development Docker images..."
docker-compose -f docker-compose.dev.yml build

echo "🏃 Starting development services..."
docker-compose -f docker-compose.dev.yml up -d

echo "⏳ Waiting for services to start..."
sleep 5

# Check service health
echo "🩺 Checking development services..."
dev_services=("nova-forge-backend-dev" "nova-forge-frontend-dev" "nova-forge-redis-dev")

for service in "${dev_services[@]}"; do
    if docker ps --filter "name=$service" --filter "status=running" --format "table {{.Names}}" | grep -q "$service"; then
        echo "✅ $service is running"
    else
        echo "❌ $service is not running"
        docker logs "$service" --tail 20
    fi
done

echo ""
echo "🎉 Nova Forge Development Environment is ready!"
echo "📊 Frontend (Dev): http://localhost:3000"
echo "🔧 Backend API (Dev): http://localhost:8000"
echo "💾 Redis: localhost:6379"
echo ""
echo "🔍 Features enabled:"
echo "  - Hot reload for backend and frontend"
echo "  - SQLite database (local file)"
echo "  - Debug logging enabled"
echo "  - Simulated connectors"
echo ""
echo "📋 Development commands:"
echo "  - View logs: docker-compose -f docker-compose.dev.yml logs -f"
echo "  - Stop: docker-compose -f docker-compose.dev.yml down"
echo "  - Restart: docker-compose -f docker-compose.dev.yml restart"