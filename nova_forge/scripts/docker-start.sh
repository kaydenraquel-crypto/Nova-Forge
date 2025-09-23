#!/bin/bash
# Nova Forge Docker Startup Script

set -e

echo "🚀 Starting Nova Forge with Docker..."

# Check if Docker is running
if ! docker info >/dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker and try again."
    exit 1
fi

# Check if environment file exists
if [ ! -f .env.docker ]; then
    echo "⚠️  .env.docker not found. Creating from template..."
    cp .env.docker .env.docker.backup 2>/dev/null || true
fi

# Build and start services
echo "🔨 Building Docker images..."
docker-compose --env-file .env.docker build

echo "🏃 Starting services..."
docker-compose --env-file .env.docker up -d

echo "⏳ Waiting for services to be healthy..."
sleep 10

# Check service health
echo "🩺 Checking service health..."
services=("nova-forge-postgres" "nova-forge-redis" "nova-forge-backend" "nova-forge-frontend")

for service in "${services[@]}"; do
    if docker ps --filter "name=$service" --filter "status=running" --format "table {{.Names}}" | grep -q "$service"; then
        echo "✅ $service is running"
    else
        echo "❌ $service is not running"
        docker logs "$service" --tail 20
    fi
done

echo ""
echo "🎉 Nova Forge is starting up!"
echo "📊 Frontend: http://localhost:3000"
echo "🔧 Backend API: http://localhost:8000"
echo "📈 Jaeger Tracing: http://localhost:16686"
echo ""
echo "📋 To view logs: docker-compose logs -f"
echo "🛑 To stop: docker-compose down"
echo "🔄 To restart: docker-compose restart"