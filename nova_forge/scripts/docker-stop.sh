#!/bin/bash
# Nova Forge Docker Stop Script

set -e

echo "🛑 Stopping Nova Forge services..."

# Stop production services
if docker-compose ps >/dev/null 2>&1; then
    echo "📦 Stopping production services..."
    docker-compose --env-file .env.docker down
fi

# Stop development services
if docker-compose -f docker-compose.dev.yml ps >/dev/null 2>&1; then
    echo "🛠️  Stopping development services..."
    docker-compose -f docker-compose.dev.yml down
fi

echo ""
echo "✅ All Nova Forge services stopped."
echo ""
echo "💡 To completely remove containers and volumes:"
echo "   docker-compose down -v"
echo "   docker-compose -f docker-compose.dev.yml down -v"
echo ""
echo "🧹 To clean up unused Docker resources:"
echo "   docker system prune -f"