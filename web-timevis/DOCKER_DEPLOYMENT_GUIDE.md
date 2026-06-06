# Docker 部署指南

本指南介绍如何使用 Docker 部署 Time-Travelling Visualization Web Platform。

## 📋 前置要求

### 必需软件
- Docker 20.10+ 
- Docker Compose 2.0+
- 至少 4GB 可用内存
- 至少 10GB 可用磁盘空间

### 可选（GPU 支持）
- NVIDIA GPU
- NVIDIA Docker Runtime
- CUDA 11.8+

## 🏗️ 架构概览

```
┌─────────────────────────────────────────────────────────┐
│                    Docker Compose                        │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────┐ │
│  │ Frontend │  │   API    │  │  Worker  │  │ Nginx  │ │
│  │  :3000   │  │  :8000   │  │          │  │  :80   │ │
│  └──────────┘  └──────────┘  └──────────┘  └────────┘ │
│       │             │              │            │       │
│       └─────────────┴──────────────┴────────────┘       │
│                          │                               │
│       ┌──────────────────┴──────────────────┐          │
│       │                                      │          │
│  ┌────▼────┐                          ┌─────▼─────┐   │
│  │ Postgres│                          │   Redis   │   │
│  │  :5432  │                          │   :6379   │   │
│  └─────────┘                          └───────────┘   │
│                                                          │
└─────────────────────────────────────────────────────────┘
```

## 🚀 快速开始

### 1. 测试 Docker 构建

```bash
cd web-timevis
python test-docker-build.py
```

这将：
- ✅ 检查 Docker 环境
- ✅ 构建所有 Docker 镜像
- ✅ 验证 Docker Compose 配置

### 2. 启动服务

```bash
# 启动所有服务（后台运行）
docker compose up -d

# 查看服务状态
docker compose ps

# 查看日志
docker compose logs -f
```

### 3. 访问应用

- **前端应用**: http://localhost:3000
- **后端 API**: http://localhost:8000
- **API 文档**: http://localhost:8000/docs
- **健康检查**: http://localhost:8000/health

### 4. 停止服务

```bash
# 停止服务
docker compose stop

# 停止并删除容器
docker compose down

# 停止并删除容器和数据卷
docker compose down -v
```

## 📦 Docker 镜像

### 1. Frontend (web-timevis-frontend)

**基础镜像**: node:18-alpine + nginx:alpine  
**构建方式**: 多阶段构建  
**大小**: ~50MB

```bash
# 单独构建
docker build -f Dockerfile.frontend -t web-timevis-frontend .

# 运行
docker run -p 3000:80 web-timevis-frontend
```

### 2. API (web-timevis-api)

**基础镜像**: python:3.11-slim  
**构建方式**: 单阶段构建  
**大小**: ~500MB

```bash
# 单独构建
docker build -f Dockerfile.api -t web-timevis-api .

# 运行
docker run -p 8000:8000 \
  -e DATABASE_URL=postgresql://... \
  -e REDIS_URL=redis://... \
  web-timevis-api
```

### 3. Worker (web-timevis-worker)

**基础镜像**: nvidia/cuda:11.8-devel-ubuntu20.04  
**构建方式**: 单阶段构建  
**大小**: ~5GB (包含 CUDA)

```bash
# 单独构建
docker build -f Dockerfile.worker -t web-timevis-worker .

# CPU 模式运行
docker run \
  -e USE_GPU=false \
  -e DATABASE_URL=postgresql://... \
  -e CELERY_BROKER_URL=redis://... \
  web-timevis-worker

# GPU 模式运行
docker run --gpus all \
  -e USE_GPU=true \
  -e CUDA_VISIBLE_DEVICES=0 \
  -e DATABASE_URL=postgresql://... \
  -e CELERY_BROKER_URL=redis://... \
  web-timevis-worker
```

## ⚙️ 配置

### 环境变量

创建 `.env` 文件（参考 `.env.example`）：

```bash
# 应用设置
DEBUG=false
SECRET_KEY=your-secret-key-here

# 数据库
DATABASE_URL=postgresql://timevis:timevis123@postgres:5432/timevis

# Redis
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/1
CELERY_RESULT_BACKEND=redis://redis:6379/2

# GPU
USE_GPU=false
GPU_DEVICE_ID=0

# 文件上传
UPLOAD_DIR=/app/uploads
MAX_UPLOAD_SIZE=2147483648
```

### 数据卷

Docker Compose 会自动创建以下数据卷：

- `postgres_data`: PostgreSQL 数据
- `redis_data`: Redis 数据
- `./uploads`: 上传的文件
- `./models`: 训练模型
- `./logs`: 应用日志

### 端口映射

| 服务 | 容器端口 | 主机端口 | 说明 |
|------|---------|---------|------|
| Frontend | 80 | 3000 | React 应用 |
| API | 8000 | 8000 | FastAPI 服务 |
| Postgres | 5432 | 5432 | 数据库 |
| Redis | 6379 | 6379 | 缓存/消息队列 |
| Nginx | 80/443 | 80/443 | 反向代理（生产） |

## 🔧 高级配置

### GPU 支持

1. 安装 NVIDIA Docker Runtime:

```bash
# Ubuntu/Debian
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | \
  sudo tee /etc/apt/sources.list.d/nvidia-docker.list

sudo apt-get update
sudo apt-get install -y nvidia-docker2
sudo systemctl restart docker
```

2. 启用 GPU Worker:

编辑 `docker-compose.yml`，取消注释 `worker-gpu` 服务。

3. 启动服务:

```bash
docker compose up -d
```

### 生产环境部署

1. 使用生产配置:

```bash
# 启动包括 Nginx 反向代理
docker compose --profile production up -d
```

2. 配置 SSL 证书:

```bash
# 将证书放在 ssl/ 目录
mkdir -p ssl
cp your-cert.crt ssl/
cp your-key.key ssl/
```

3. 更新 `nginx.conf` 配置 HTTPS。

### 扩展 Worker

```bash
# 启动多个 Worker 实例
docker compose up -d --scale worker=3
```

### 监控和日志

```bash
# 查看所有服务日志
docker compose logs -f

# 查看特定服务日志
docker compose logs -f api
docker compose logs -f worker

# 查看资源使用
docker stats

# 查看容器详情
docker compose ps -a
```

## 🐛 故障排除

### 问题 1: 容器无法启动

**症状**: `docker compose up` 失败

**解决方案**:
```bash
# 检查日志
docker compose logs

# 检查配置
docker compose config

# 重新构建镜像
docker compose build --no-cache
```

### 问题 2: 数据库连接失败

**症状**: API 无法连接到 PostgreSQL

**解决方案**:
```bash
# 检查 Postgres 健康状态
docker compose ps postgres

# 检查数据库日志
docker compose logs postgres

# 重启数据库
docker compose restart postgres
```

### 问题 3: Worker 无法处理任务

**症状**: 训练任务一直处于 pending 状态

**解决方案**:
```bash
# 检查 Worker 日志
docker compose logs worker

# 检查 Redis 连接
docker compose exec redis redis-cli ping

# 重启 Worker
docker compose restart worker
```

### 问题 4: GPU 不可用

**症状**: Worker 无法使用 GPU

**解决方案**:
```bash
# 检查 NVIDIA Docker Runtime
docker run --rm --gpus all nvidia/cuda:11.8-base nvidia-smi

# 检查 Worker 环境变量
docker compose exec worker-gpu env | grep CUDA

# 查看 GPU 使用情况
docker compose exec worker-gpu nvidia-smi
```

### 问题 5: 磁盘空间不足

**症状**: 构建或运行时磁盘空间不足

**解决方案**:
```bash
# 清理未使用的镜像
docker image prune -a

# 清理未使用的容器
docker container prune

# 清理未使用的数据卷
docker volume prune

# 清理所有未使用的资源
docker system prune -a --volumes
```

## 📊 性能优化

### 1. 镜像大小优化

- 使用多阶段构建
- 使用 Alpine 基础镜像
- 清理构建缓存
- 使用 `.dockerignore`

### 2. 构建速度优化

```bash
# 使用 BuildKit
export DOCKER_BUILDKIT=1
docker compose build

# 并行构建
docker compose build --parallel
```

### 3. 运行时优化

```bash
# 限制资源使用
docker compose up -d --scale worker=2 \
  --memory=2g \
  --cpus=2
```

## 🔒 安全建议

1. **不要在生产环境使用默认密码**
   - 修改 `POSTGRES_PASSWORD`
   - 修改 `SECRET_KEY`

2. **使用环境变量文件**
   - 不要提交 `.env` 到版本控制
   - 使用 Docker secrets（Swarm 模式）

3. **限制网络访问**
   - 只暴露必要的端口
   - 使用防火墙规则

4. **定期更新镜像**
   ```bash
   docker compose pull
   docker compose up -d
   ```

5. **扫描安全漏洞**
   ```bash
   docker scan web-timevis-api
   docker scan web-timevis-worker
   ```

## 📚 相关文档

- [Docker 官方文档](https://docs.docker.com/)
- [Docker Compose 文档](https://docs.docker.com/compose/)
- [NVIDIA Docker 文档](https://github.com/NVIDIA/nvidia-docker)
- [项目 README](README.md)
- [API 文档](http://localhost:8000/docs)

## 🆘 获取帮助

如果遇到问题：

1. 查看本文档的故障排除部分
2. 检查 [GitHub Issues](../../issues)
3. 查看服务日志: `docker compose logs -f`
4. 创建新的 Issue 并附上日志信息

---

**最后更新**: 2026-02-07  
**版本**: 1.0.0
