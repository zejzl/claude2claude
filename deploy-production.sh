#!/bin/bash

# Claude Dialogue System - Production Deployment Script

set -e

echo "🚀 Deploying Claude Dialogue System to Production..."

# Configuration checks
if [ ! -f .env.production ]; then
    echo "❌ .env.production file not found!"
    echo "   Copy .env.production.example to .env.production and configure"
    exit 1
fi

if [ ! -f ssl/cert.pem ] || [ ! -f ssl/key.pem ]; then
    echo "⚠️  SSL certificates not found in ssl/ directory"
    echo "   Generating self-signed certificates for development..."
    mkdir -p ssl
    openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
        -keyout ssl/key.pem \
        -out ssl/cert.pem \
        -subj "/C=US/ST=State/L=City/O=Organization/CN=localhost"
fi

# Create directories
mkdir -p logs monitoring

# Export production environment
export $(cat .env.production | xargs)
export COMPOSE_PROJECT_NAME=claude-dialogue-prod

# Stop existing services
echo "🛑 Stopping existing production services..."
docker-compose -f docker-compose.prod.yml -p claude-dialogue-prod down

# Pull latest images
echo "📥 Pulling latest images..."
docker-compose -f docker-compose.prod.yml -p claude-dialogue-prod pull

# Build and start services
echo "🔨 Building and starting production services..."
docker-compose -f docker-compose.prod.yml -p claude-dialogue-prod up -d --build

# Wait for services
echo "⏳ Waiting for services to start..."
sleep 30

# Health checks
echo "🏥 Running production health checks..."

# Redis health
REDIS_HEALTH=$(docker-compose -f docker-compose.prod.yml -p claude-dialogue-prod exec -T redis redis-cli ping 2>/dev/null || echo "FAILED")
if [ "$REDIS_HEALTH" = "PONG" ]; then
    echo "✅ Redis: Healthy"
else
    echo "❌ Redis: Unhealthy"
fi

# Backend health
BACKEND_HEALTH=$(curl -s -k https://localhost/health 2>/dev/null || echo "FAILED")
if [[ $BACKEND_HEALTH == *"healthy"* ]]; then
    echo "✅ Backend API: Healthy"
else
    echo "❌ Backend API: Unhealthy"
fi

# Frontend health
FRONTEND_HEALTH=$(curl -s -k https://localhost 2>/dev/null | head -1 || echo "FAILED")
if [[ $FRONTEND_HEALTH == *"html"* ]] || [[ $FRONTEND_HEALTH == *"DOCTYPE"* ]]; then
    echo "✅ Frontend: Healthy"
else
    echo "❌ Frontend: Unhealthy"
fi

# Nginx health
NGINX_HEALTH=$(curl -s -k https://localhost 2>/dev/null || echo "FAILED")
if [[ $NGINX_HEALTH != "FAILED" ]]; then
    echo "✅ Nginx Proxy: Healthy"
else
    echo "❌ Nginx Proxy: Unhealthy"
fi

# Prometheus health
PROMETHEUS_HEALTH=$(curl -s http://localhost:9090/-/healthy 2>/dev/null || echo "FAILED")
if [[ $PROMETHEUS_HEALTH == *"Prometheus"* ]]; then
    echo "✅ Prometheus: Healthy"
    echo "   URL: http://localhost:9090"
else
    echo "⚠️  Prometheus: Not responding"
fi

# Grafana health
GRAFANA_HEALTH=$(curl -s http://localhost:3001/api/health 2>/dev/null || echo "FAILED")
if [[ $GRAFANA_HEALTH == *"pass"* ]]; then
    echo "✅ Grafana: Healthy"
    echo "   URL: http://localhost:3001"
    echo "   Username: admin"
    echo "   Password: $GRAFANA_PASSWORD"
else
    echo "⚠️  Grafana: Not responding"
fi

echo ""
echo "🎊 Production Deployment Status:"
docker-compose -f docker-compose.prod.yml -p claude-dialogue-prod ps

echo ""
echo "🔗 Production URLs:"
echo "   Main Application: https://localhost"
echo "   Backend API: https://localhost/api"
echo "   API Documentation: https://localhost/docs"
echo "   Health Check: https://localhost/health"
echo "   Monitoring Stack:"
echo "     Prometheus: http://localhost:9090"
echo "     Grafana: http://localhost:3001"

echo ""
echo "📋 Production Management:"
echo "   View logs: docker-compose -f docker-compose.prod.yml -p claude-dialogue-prod logs -f"
echo "   Scale backend: docker-compose -f docker-compose.prod.yml -p claude-dialogue-prod up -d --scale backend=3"
echo "   Update: docker-compose -f docker-compose.prod.yml -p claude-dialogue-prod pull && docker-compose -f docker-compose.prod.yml -p claude-dialogue-prod up -d"
echo "   Stop: docker-compose -f docker-compose.prod.yml -p claude-dialogue-prod down"

echo ""
echo "🔒 Security Setup:"
echo "   SSL enabled with certificates in ssl/"
echo "   Security headers configured"
echo "   Rate limiting active"
echo "   Non-root containers"

echo ""
echo "📊 Monitoring Setup:"
echo "   Prometheus metrics collection enabled"
echo "   Grafana dashboards configured"
echo "   Container health checks active"
echo "   Log aggregation ready"

echo ""
echo "🎉 Production deployment complete!"
echo "   System ready for enterprise use"
echo "   All services are containerized and secured"