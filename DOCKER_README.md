# TimeVis Docker Deployment

Quick start guide for deploying TimeVis using Docker.

## 🚀 Quick Start

### Prerequisites

- Ubuntu 20.04+ server
- 2+ CPU cores, 4GB+ RAM
- Docker 20.10+
- Docker Compose 1.29+

### One-Command Deployment

```bash
# 1. Initialize server (first time only)
sudo ./init-server.sh

# 2. Configure environment
cp .env.production .env
nano .env  # Update SECRET_KEY and AUTODL settings

# 3. Deploy
./deploy.sh
```

That's it! Your application will be running at `http://your-server-ip/`

## 📁 Project Structure

```
.
├── docker-compose.yml          # Service orchestration
├── Dockerfile.backend          # Backend container
├── Dockerfile.frontend         # Frontend container
├── nginx.conf                  # Nginx configuration
├── .env.production             # Environment template
├── deploy.sh                   # Deployment script
├── init-server.sh              # Server setup script
├── health-check.sh             # Health check script
├── setup-ssl.sh                # SSL configuration script
├── backup.sh                   # Backup script
├── update.sh                   # Update script
└── DEPLOYMENT.md               # Full documentation
```

## 🐳 Docker Services

### Frontend (React)
- **Port:** 3000 (internal)
- **Image:** node:18-alpine → nginx:alpine
- **Purpose:** Serves React application

### Backend (FastAPI)
- **Port:** 8001 (internal)
- **Image:** python:3.8-slim
- **Purpose:** REST API and training service

### Nginx (Reverse Proxy)
- **Ports:** 80 (HTTP), 443 (HTTPS)
- **Image:** nginx:alpine
- **Purpose:** Routes requests, SSL termination

## 🔧 Configuration

### Environment Variables

Key variables in `.env`:

```bash
# Security
SECRET_KEY=<generate-secure-key>

# Database
DATABASE_URL=sqlite:////app/data/timevis.db

# AutoDL Integration
AUTODL_API_KEY=<your-api-key>
AUTODL_WEBHOOK_URL=http://your-server/api/v1/training/webhook
AUTODL_WEBHOOK_TOKEN=<generate-secure-token>

# Application
USE_GPU=false
DEBUG=false
```

### Generate Secure Keys

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

## 📊 Management Commands

### View Status
```bash
docker-compose ps
docker stats
```

### View Logs
```bash
docker-compose logs -f
docker-compose logs -f backend
```

### Restart Services
```bash
docker-compose restart
docker-compose restart backend
```

### Stop/Start
```bash
docker-compose down
docker-compose up -d
```

### Health Check
```bash
./health-check.sh
```

## 🔒 SSL Setup

```bash
# Configure SSL certificate
sudo ./setup-ssl.sh

# Follow prompts to enter domain name
# Certificate auto-renews monthly
```

## 💾 Backup & Restore

### Create Backup
```bash
./backup.sh
```

Backups stored in `/opt/backups/` with 7-day retention.

### Restore Backup
```bash
docker-compose down
tar -xzf /opt/backups/timevis_YYYYMMDD_HHMMSS.tar.gz
cp -r timevis_YYYYMMDD_HHMMSS/* /opt/timevis/
docker-compose up -d
```

## 🔄 Updates

```bash
# Rolling update (zero downtime)
./update.sh
```

## 🐛 Troubleshooting

### Containers won't start
```bash
docker-compose logs
docker-compose down
docker-compose up -d
```

### Frontend can't connect to API
```bash
# Check backend health
curl http://localhost/api/health

# Check nginx routing
docker-compose logs nginx

# Restart services
docker-compose restart backend nginx
```

### Disk space full
```bash
# Clean old images
docker image prune -a -f

# Clean old backups
find /opt/backups -name "timevis_*.tar.gz" -mtime +7 -delete
```

### View detailed logs
```bash
docker-compose logs --tail=100 backend
docker-compose logs --tail=100 frontend
```

## 📈 Performance

### Resource Limits

Configured in `docker-compose.yml`:

- **Backend:** 2 CPU cores, 4GB RAM
- **Frontend:** 0.5 CPU cores, 512MB RAM
- **Nginx:** 0.5 CPU cores, 256MB RAM

### Monitoring

```bash
# Real-time resource usage
docker stats

# Disk usage
df -h
du -sh data uploads models logs
```

## 🔐 Security

1. **Change default keys** in `.env`
2. **Enable firewall:**
   ```bash
   sudo ufw enable
   sudo ufw allow 22,80,443/tcp
   ```
3. **Use HTTPS** with `./setup-ssl.sh`
4. **Regular updates:**
   ```bash
   sudo apt update && sudo apt upgrade -y
   ./update.sh
   ```

## 💰 Cost Estimate

- **Server:** ~120元/month (2核4G)
- **AutoDL:** ~0.4元/training (15 min)
- **Total:** ~124元/month (10 trainings)

## 📚 Documentation

- **Full Guide:** [DEPLOYMENT.md](DEPLOYMENT.md)
- **Troubleshooting:** [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- **Cost Analysis:** [COST_ANALYSIS.md](COST_ANALYSIS.md)

## 🆘 Support

For issues:
1. Check logs: `docker-compose logs -f`
2. Run health check: `./health-check.sh`
3. Review [DEPLOYMENT.md](DEPLOYMENT.md)
4. Check [TROUBLESHOOTING.md](TROUBLESHOOTING.md)

## 📝 Architecture

```
Internet
    ↓
Nginx :80/443 (Reverse Proxy)
    ↓
    ├─→ Frontend :80 (React)
    └─→ Backend :8001 (FastAPI)
            ↓
            ├─→ SQLite Database
            ├─→ File Storage (uploads, models)
            └─→ AutoDL API (GPU training)
```

## ✅ Checklist

After deployment:

- [ ] Server initialized with `init-server.sh`
- [ ] Environment configured in `.env`
- [ ] Application deployed with `deploy.sh`
- [ ] Health check passes
- [ ] Frontend accessible at `http://server-ip/`
- [ ] Backend API responds at `http://server-ip/api/health`
- [ ] SSL configured (optional)
- [ ] AutoDL integration tested
- [ ] Automated backups configured
- [ ] Firewall rules set

## 🎯 Next Steps

1. Configure domain name and SSL
2. Set up AutoDL integration
3. Configure automated backups (cron)
4. Test complete training workflow
5. Monitor system resources
6. Document custom configurations

---

**Version:** 1.0.0  
**Last Updated:** 2026-02-15
