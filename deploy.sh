#!/bin/bash

# Claude Dialogue System - Docker Deployment Script
# Production-ready deployment with health checks and monitoring

set -e

echo "🐳 Starting Claude Dialogue System Docker Deployment..."

# Check if Docker and Docker Compose are installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker first."
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p ssl logs

# Check environment file
if [ ! -f .env ]; then
    echo "⚙️  Creating .env file from template..."
    cp .env.example .env
    echo "📝 Please edit .env file with your API keys and configurations"
    echo "   Required: ANTHROPIC_API_KEY"
fi

# Stop existing containers
echo "🛑 Stopping existing containers..."
docker-compose down --remove-orphans

# Build images
echo "🔨 Building Docker images..."
docker-compose build --no-cache

# Start services
echo "🚀 Starting services..."
docker-compose up -d

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 10

# Health checks
echo "🏥 Running health checks..."

# Check Redis
REDIS_HEALTH=$(docker-compose exec -T redis redis-cli ping 2>/dev/null || echo "FAILED")
if [ "$REDIS_HEALTH" = "PONG" ]; then
    echo "✅ Redis is healthy"
else
    echo "❌ Redis health check failed"
fi

# Check Backend
BACKEND_HEALTH=$(curl -s http://localhost:8000/health 2>/dev/null || echo "FAILED")
if [[ $BACKEND_HEALTH == *"healthy"* ]]; then
    echo "✅ Backend is healthy"
else
    echo "❌ Backend health check failed"
fi

# Check Frontend
FRONTEND_HEALTH=$(curl -s http://localhost:3000 2>/dev/null | head -1 || echo "FAILED")
if [[ $FRONTEND_HEALTH == *"html"* ]] || [[ $FRONTEND_HEALTH == *"DOCTYPE"* ]]; then
    echo "✅ Frontend is healthy"
else
    echo "❌ Frontend health check failed"
fi

# Show status
echo ""
echo "📊 Service Status:"
docker-compose ps

echo ""
echo "🔗 Service URLs:"
echo "   Frontend: http://localhost:3000"
echo "   Backend API: http://localhost:8000"
echo "   API Docs: http://localhost:8000/docs"
echo "   Health Check: http://localhost:8000/health"

echo ""
echo "📋 Useful Commands:"
echo "   View logs: docker-compose logs -f"
echo "   Stop services: docker-compose down"
echo "   Restart: docker-compose restart"
echo "   Scale backend: docker-compose up -d --scale backend=3"

echo ""
echo "🎉 Claude Dialogue System deployment complete!"
echo "   Open http://localhost:3000 to start using the system"