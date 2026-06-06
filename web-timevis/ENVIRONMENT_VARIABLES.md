# 环境变量配置文档

本文档详细说明了 Time-Travelling Visualization Platform 的所有环境变量配置。

## 📋 目录

- [快速开始](#快速开始)
- [应用设置](#应用设置)
- [数据库配置](#数据库配置)
- [Redis 配置](#redis-配置)
- [文件上传设置](#文件上传设置)
- [GPU 设置](#gpu-设置)
- [训练设置](#训练设置)
- [DeepDebugger 设置](#deepdebugger-设置)
- [监控设置](#监控设置)
- [日志设置](#日志设置)
- [安全设置](#安全设置)
- [环境示例](#环境示例)

## 🚀 快速开始

### 1. 创建环境文件

```bash
# 复制示例文件
cp .env.example .env

# 编辑配置
nano .env  # 或使用你喜欢的编辑器
```

### 2. 最小配置

开发环境最小配置：

```bash
DEBUG=true
SECRET_KEY=dev-secret-key
DATABASE_URL=postgresql://timevis:timevis123@localhost:5432/timevis
REDIS_URL=redis://localhost:6379/0
```

生产环境最小配置：

```bash
DEBUG=false
SECRET_KEY=<生成的随机密钥>
DATABASE_URL=postgresql://user:pass@prod-db:5432/timevis
REDIS_URL=redis://prod-redis:6379/0
```

### 3. 生成安全密钥

```bash
# Python 方法
python -c "import secrets; print(secrets.token_urlsafe(32))"

# OpenSSL 方法
openssl rand -base64 32
```

## ⚙️ 配置详解

### 应用设置

#### DEBUG
- **类型**: Boolean
- **默认值**: `true`
- **说明**: 调试模式开关
- **开发环境**: `true`
- **生产环境**: `false`
- **影响**:
  - 启用时显示详细错误信息
  - 启用时自动重载代码
  - 禁用时提高性能和安全性

#### SECRET_KEY
- **类型**: String
- **默认值**: `your-secret-key-change-in-production`
- **说明**: 应用密钥，用于加密和签名
- **要求**: 
  - 生产环境必须修改
  - 至少 32 个字符
  - 使用随机字符串
- **生成**: `python -c "import secrets; print(secrets.token_urlsafe(32))"`

#### APP_NAME
- **类型**: String
- **默认值**: `TimeVis`
- **说明**: 应用名称

#### APP_VERSION
- **类型**: String
- **默认值**: `1.0.0`
- **说明**: 应用版本号

### 数据库配置

#### DATABASE_URL
- **类型**: String (URL)
- **格式**: `postgresql://用户名:密码@主机:端口/数据库名`
- **示例**:
  - 本地: `postgresql://timevis:timevis123@localhost:5432/timevis`
  - Docker: `postgresql://timevis:timevis123@postgres:5432/timevis`
  - 生产: `postgresql://user:pass@prod-db.example.com:5432/timevis`
- **说明**: PostgreSQL 数据库连接字符串

#### DB_POOL_SIZE
- **类型**: Integer
- **默认值**: `10`
- **说明**: 数据库连接池大小
- **建议**: 根据并发请求数调整

#### DB_MAX_OVERFLOW
- **类型**: Integer
- **默认值**: `20`
- **说明**: 连接池最大溢出数量

### Redis 配置

#### REDIS_URL
- **类型**: String (URL)
- **格式**: `redis://主机:端口/数据库编号`
- **示例**:
  - 本地: `redis://localhost:6379/0`
  - Docker: `redis://redis:6379/0`
  - 带密码: `redis://:password@host:6379/0`
- **说明**: Redis 缓存连接字符串

#### CELERY_BROKER_URL
- **类型**: String (URL)
- **默认值**: `redis://localhost:6379/1`
- **说明**: Celery 消息代理 URL

#### CELERY_RESULT_BACKEND
- **类型**: String (URL)
- **默认值**: `redis://localhost:6379/2`
- **说明**: Celery 结果后端 URL

### 文件上传设置

#### UPLOAD_DIR
- **类型**: String (Path)
- **默认值**: `./uploads`
- **说明**: 上传文件存储目录
- **注意**: 确保目录存在且有写权限

#### MAX_UPLOAD_SIZE
- **类型**: Integer (Bytes)
- **默认值**: `2147483648` (2GB)
- **常用值**:
  - 500MB: `524288000`
  - 1GB: `1073741824`
  - 2GB: `2147483648`
  - 5GB: `5368709120`

#### ALLOWED_EXTENSIONS
- **类型**: String (逗号分隔)
- **默认值**: `.zip,.tar,.tar.gz,.7z,.pth,.npy,.json`
- **说明**: 允许上传的文件扩展名

### GPU 设置

#### USE_GPU
- **类型**: Boolean
- **默认值**: `false`
- **说明**: 是否使用 GPU 进行训练
- **要求**: 需要 NVIDIA GPU 和 CUDA

#### GPU_DEVICE_ID
- **类型**: Integer
- **默认值**: `0`
- **说明**: 使用的 GPU 设备 ID
- **多 GPU**: 设置为 0, 1, 2 等

#### CUDA_VISIBLE_DEVICES
- **类型**: String (逗号分隔)
- **默认值**: 空
- **示例**: `0,1` (使用 GPU 0 和 1)
- **说明**: 限制可见的 CUDA 设备

### 训练设置

#### DEFAULT_EPOCHS
- **类型**: Integer
- **默认值**: `10`
- **说明**: 默认训练轮数

#### DEFAULT_BATCH_SIZE
- **类型**: Integer
- **默认值**: `32`
- **说明**: 默认批次大小

#### DEFAULT_LEARNING_RATE
- **类型**: Float
- **默认值**: `0.001`
- **说明**: 默认学习率

#### TRAINING_TIMEOUT
- **类型**: Integer (秒)
- **默认值**: `3600` (1小时)
- **说明**: 训练任务超时时间

### DeepDebugger 设置

#### RECOMMENDATION_CACHE_TTL
- **类型**: Integer (秒)
- **默认值**: `1800` (30分钟)
- **说明**: 推荐缓存过期时间

#### RECOMMENDER_CACHE_SIZE
- **类型**: Integer
- **默认值**: `10`
- **说明**: 推荐器缓存大小

#### DEFAULT_RECOMMENDATION_BUDGET
- **类型**: Integer
- **默认值**: `10`
- **说明**: 默认推荐样本数量

#### RECOMMENDATION_STRATEGIES
- **类型**: String (逗号分隔)
- **默认值**: `interest_potential,random,uncertainty`
- **说明**: 支持的推荐策略

#### ANOMALY_STRATEGIES
- **类型**: String (逗号分隔)
- **默认值**: `TBSampling,FeedbackSampling`
- **说明**: 支持的异常检测策略

### 监控设置

#### ENABLE_METRICS
- **类型**: Boolean
- **默认值**: `true`
- **说明**: 启用性能指标收集

#### METRICS_PORT
- **类型**: Integer
- **默认值**: `9090`
- **说明**: Prometheus 指标端口

#### HEALTH_CHECK_PATH
- **类型**: String
- **默认值**: `/health`
- **说明**: 健康检查端点路径

### 日志设置

#### LOG_LEVEL
- **类型**: String (枚举)
- **可选值**: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`
- **默认值**: `INFO`
- **说明**: 日志级别
- **建议**:
  - 开发: `DEBUG`
  - 测试: `INFO`
  - 生产: `WARNING`

#### LOG_FORMAT
- **类型**: String (枚举)
- **可选值**: `json`, `text`
- **默认值**: `json`
- **说明**: 日志输出格式

#### LOG_FILE
- **类型**: String (Path)
- **默认值**: `./logs/app.log`
- **说明**: 日志文件路径

#### LOG_MAX_SIZE
- **类型**: Integer (MB)
- **默认值**: `100`
- **说明**: 单个日志文件最大大小

#### LOG_BACKUP_COUNT
- **类型**: Integer
- **默认值**: `10`
- **说明**: 保留的日志文件数量

### 安全设置

#### RATE_LIMIT
- **类型**: Integer (请求数/分钟)
- **默认值**: `100`
- **说明**: API 速率限制

#### JWT_EXPIRATION
- **类型**: Integer (秒)
- **默认值**: `3600` (1小时)
- **说明**: JWT Token 过期时间

#### CORS_ORIGINS
- **类型**: String (逗号分隔)
- **默认值**: `http://localhost:3000,http://localhost:3001`
- **说明**: 允许的 CORS 源
- **生产**: 设置为实际域名

#### CORS_CREDENTIALS
- **类型**: Boolean
- **默认值**: `true`
- **说明**: 是否允许携带凭证

## 📝 环境示例

### 开发环境 (Development)

```bash
# .env.development
DEBUG=true
SECRET_KEY=dev-secret-key-not-for-production
DATABASE_URL=postgresql://timevis:timevis123@localhost:5432/timevis
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/1
CELERY_RESULT_BACKEND=redis://localhost:6379/2
USE_GPU=false
LOG_LEVEL=DEBUG
CORS_ORIGINS=http://localhost:3000,http://localhost:3001
ENABLE_DOCS=true
AUTO_RELOAD=true
```

### Docker 环境 (Docker)

```bash
# .env.docker
DEBUG=false
SECRET_KEY=docker-secret-key-change-me
DATABASE_URL=postgresql://timevis:timevis123@postgres:5432/timevis
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/1
CELERY_RESULT_BACKEND=redis://redis:6379/2
USE_GPU=false
LOG_LEVEL=INFO
CORS_ORIGINS=http://localhost:3000
ENABLE_DOCS=true
UPLOAD_DIR=/app/uploads
LOG_FILE=/app/logs/app.log
```

### 生产环境 (Production)

```bash
# .env.production
DEBUG=false
SECRET_KEY=<生成的随机密钥>
DATABASE_URL=postgresql://prod_user:secure_password@prod-db.example.com:5432/timevis
REDIS_URL=redis://:redis_password@prod-redis.example.com:6379/0
CELERY_BROKER_URL=redis://:redis_password@prod-redis.example.com:6379/1
CELERY_RESULT_BACKEND=redis://:redis_password@prod-redis.example.com:6379/2
USE_GPU=true
GPU_DEVICE_ID=0
LOG_LEVEL=WARNING
CORS_ORIGINS=https://yourdomain.com
ENABLE_DOCS=false
ENABLE_METRICS=true
WORKERS=8
THREADS=2
MAX_UPLOAD_SIZE=5368709120
RATE_LIMIT=1000
```

### GPU 训练环境 (GPU Training)

```bash
# .env.gpu
DEBUG=false
SECRET_KEY=gpu-training-secret-key
DATABASE_URL=postgresql://timevis:timevis123@localhost:5432/timevis
REDIS_URL=redis://localhost:6379/0
USE_GPU=true
GPU_DEVICE_ID=0
CUDA_VISIBLE_DEVICES=0,1
LOG_LEVEL=INFO
TRAINING_TIMEOUT=7200
DEFAULT_BATCH_SIZE=64
```

## 🔒 安全最佳实践

### 1. 密钥管理

```bash
# ❌ 不要这样做
SECRET_KEY=123456

# ✅ 应该这样做
SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(32))")
```

### 2. 数据库密码

```bash
# ❌ 不要使用默认密码
DATABASE_URL=postgresql://timevis:timevis123@...

# ✅ 使用强密码
DATABASE_URL=postgresql://timevis:$(openssl rand -base64 16)@...
```

### 3. 环境文件权限

```bash
# 限制 .env 文件权限
chmod 600 .env

# 确保不提交到版本控制
echo ".env" >> .gitignore
```

### 4. 生产环境检查清单

- [ ] 修改 `SECRET_KEY` 为随机字符串
- [ ] 修改数据库密码
- [ ] 修改 Redis 密码（如果使用）
- [ ] 设置 `DEBUG=false`
- [ ] 设置 `ENABLE_DOCS=false`
- [ ] 配置正确的 `CORS_ORIGINS`
- [ ] 启用 HTTPS
- [ ] 配置防火墙规则
- [ ] 设置合理的 `RATE_LIMIT`
- [ ] 配置日志轮转
- [ ] 启用监控和告警

## 🐛 故障排除

### 问题 1: 数据库连接失败

```bash
# 检查数据库 URL 格式
echo $DATABASE_URL

# 测试数据库连接
psql $DATABASE_URL -c "SELECT 1"
```

### 问题 2: Redis 连接失败

```bash
# 检查 Redis URL
echo $REDIS_URL

# 测试 Redis 连接
redis-cli -u $REDIS_URL ping
```

### 问题 3: GPU 不可用

```bash
# 检查 CUDA 环境
nvidia-smi

# 检查环境变量
echo $USE_GPU
echo $CUDA_VISIBLE_DEVICES
```

### 问题 4: 文件上传失败

```bash
# 检查上传目录权限
ls -la $UPLOAD_DIR

# 创建目录
mkdir -p $UPLOAD_DIR
chmod 755 $UPLOAD_DIR
```

## 📚 相关文档

- [Docker 部署指南](DOCKER_DEPLOYMENT_GUIDE.md)
- [API 文档](http://localhost:8000/docs)
- [项目 README](README.md)
- [DeepDebugger 集成指南](DEEPDEBUGGER_INTEGRATION_GUIDE.md)

## 🆘 获取帮助

如果遇到配置问题：

1. 检查环境变量格式是否正确
2. 查看应用日志: `docker compose logs -f`
3. 验证配置: `docker compose config`
4. 查看本文档的故障排除部分
5. 创建 Issue 并附上配置信息（隐藏敏感信息）

---

**最后更新**: 2026-02-07  
**版本**: 1.0.0
