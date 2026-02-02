# Claude Dialogue System - Complete Docker Setup

## Quick Start

### 1. Development Environment
```bash
# Copy environment file
cp .env.example .env

# Edit .env with your API key
nano .env

# Start all services
docker-compose up -d

# View logs
docker-compose logs -f
```

### 2. Production Deployment
```bash
# Make deploy script executable
chmod +x deploy.sh

# Run deployment
./deploy.sh
```

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│     Nginx     │    │    Frontend   │    │    Backend     │
│  (Port 80)    │────│   (Port 3000)  │────│   (Port 8000)  │
│                 │    │                 │    │                 │
│ - Load Balance  │    │ - React UI     │    │ - FastAPI      │
│ - SSL/TLS      │    │ - WebSockets   │    │ - MessageBus    │
│ - Rate Limiting │    │ - Real-time     │    │ - Claude API    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                │
                                               │
                                    ┌─────────────────┐
                                    │     Redis       │
                                    │  (Port 6379)  │
                                    │                 │
                                    │ - Message Cache  │
                                    │ - Session Store  │
                                    └─────────────────┘
```

## Services

### Frontend (React)
- **Port**: 3000
- **Build**: Multi-stage Docker for production optimization
- **Features**: Real-time updates, WebSocket support, responsive UI
- **Health Check**: HTTP request to port 3000

### Backend (FastAPI)
- **Port**: 8000  
- **Runtime**: Python 3.11 slim
- **Features**: REST API, WebSocket support, Claude integration
- **Health Check**: `/health` endpoint
- **Security**: Non-root user, security headers

### Redis (Cache)
- **Port**: 6379
- **Image**: Redis 7 Alpine
- **Persistence**: Docker volume `redis_data`
- **Health Check**: Redis ping command

### Nginx (Proxy)
- **Ports**: 80, 443
- **Features**: 
  - Load balancing
  - SSL termination
  - Rate limiting (API: 10r/s, General: 30r/s)
  - Static asset caching
  - WebSocket proxying
  - Security headers

## Environment Variables

### Development (.env)
```bash
ANTHROPIC_API_KEY=your_api_key_here
REDIS_URL=redis://localhost:6379
REACT_APP_API_URL=http://localhost:8000
NODE_ENV=development
```

### Production (.env.production)
```bash
ANTHROPIC_API_KEY=production_api_key
REDIS_URL=redis://redis:6379
NODE_ENV=production
CORS_ORIGINS=https://yourdomain.com
SSL_CERT_PATH=/etc/nginx/ssl/cert.pem
SSL_KEY_PATH=/etc/nginx/ssl/key.pem
```

## Monitoring & Health

### Health Checks
- **Redis**: `redis-cli ping` (30s interval)
- **Backend**: `curl -f http://localhost:8000/health` (30s interval)
- **Frontend**: `curl -f http://localhost:3000` (30s interval)

### Logging
```bash
# View all logs
docker-compose logs -f

# View specific service
docker-compose logs -f backend
docker-compose logs -f frontend
docker-compose logs -f redis

# Follow with timestamps
docker-compose logs -f --timestamps
```

## Scaling

### Horizontal Scaling
```bash
# Scale backend services
docker-compose up -d --scale backend=3

# Scale with load balancer
docker-compose -f docker-compose.yml -f docker-compose.scale.yml up -d
```

### Resource Limits
```yaml
# In docker-compose.yml
deploy:
  resources:
    limits:
      cpus: '1.0'
      memory: 512M
    reservations:
      cpus: '0.5'
      memory: 256M
```

## Security Features

- 🔒 Non-root containers
- 🛡️ Security headers (CSP, XSS Protection, etc.)
- 🚦 Rate limiting per IP
- 🔐 Encrypted environment variables
- 🌐 CORS configuration
- 📝 SSL/TLS support
- 🔍 Health monitoring

## Performance Optimizations

- ⚡ Multi-stage builds (smaller images)
- 💾 Asset caching in Nginx
- 🔄 Connection pooling (uvicorn workers)
- 📦 Static asset optimization
- 🌊 HTTP/2 support
- ⚖️ Load balancing ready

## Troubleshooting

### Common Issues

**Port Conflicts**
```bash
# Check what's using ports
netstat -tulpn | grep :3000
netstat -tulpn | grep :8000

# Kill conflicting processes
sudo kill -9 <PID>
```

**Memory Issues**
```bash
# Check container stats
docker stats

# Increase memory limits
docker-compose up -d --scale backend=1 --memory=1g
```

**Redis Connection**
```bash
# Test Redis connection
docker-compose exec redis redis-cli ping

# Check Redis logs
docker-compose logs redis
```

### Logs Analysis
```bash
# Error patterns
docker-compose logs backend | grep ERROR
docker-compose logs frontend | grep "error"

# Performance metrics  
docker-compose logs backend | grep "response time"
```

## Production Deployment

### 1. Server Setup
```bash
# Install Docker & Docker Compose
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
```

### 2. SSL Configuration
```bash
# Generate SSL certificates
mkdir -p ssl
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout ssl/key.pem \
  -out ssl/cert.pem \
  -subj "/C=US/ST=State/L=City/O=Organization/CN=localhost"
```

### 3. Production Commands
```bash
# Deploy to production
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# Update application
docker-compose pull
docker-compose up -d

# Backup data
docker run --rm -v redis_data:/data -v $(pwd):/backup alpine tar czf /backup/redis-backup.tar.gz -C /data .
```

## Monitoring Integration

### Prometheus Metrics
```yaml
# Add to docker-compose.yml
prometheus:
  image: prom/prometheus
  ports:
    - "9090:9090"
  volumes:
    - ./prometheus.yml:/etc/prometheus
```

### Grafana Dashboard
```yaml
grafana:
  image: grafana/grafana
  ports:
    - "3001:3000"
  environment:
    - GF_SECURITY_ADMIN_PASSWORD=admin
```

This complete Docker setup provides enterprise-grade deployment with security, monitoring, and scalability built in.