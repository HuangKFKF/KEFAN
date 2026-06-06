# 安全配置指南

本指南介绍 Time-Travelling Visualization Platform 的安全配置和最佳实践。

## 🔒 安全架构

```
┌─────────────────────────────────────────────────────────────┐
│                     Security Layers                          │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ Layer 1: Network Security                            │  │
│  │ • Firewall                                           │  │
│  │ • SSL/TLS                                            │  │
│  │ • Trusted Hosts                                      │  │
│  └──────────────────────────────────────────────────────┘  │
│                          │                                   │
│  ┌──────────────────────▼───────────────────────────────┐  │
│  │ Layer 2: Application Security                        │  │
│  │ • Rate Limiting                                      │  │
│  │ • Input Validation                                   │  │
│  │ • Security Headers                                   │  │
│  │ • CORS Policy                                        │  │
│  └──────────────────────────────────────────────────────┘  │
│                          │                                   │
│  ┌──────────────────────▼───────────────────────────────┐  │
│  │ Layer 3: Data Security                               │  │
│  │ • Authentication                                     │  │
│  │ • Authorization                                      │  │
│  │ • Data Encryption                                    │  │
│  │ • Secure Storage                                     │  │
│  └──────────────────────────────────────────────────────┘  │
│                          │                                   │
│  ┌──────────────────────▼───────────────────────────────┐  │
│  │ Layer 4: Monitoring & Logging                        │  │
│  │ • Request Logging                                    │  │
│  │ • Security Events                                    │  │
│  │ • Audit Trail                                        │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## 🚀 快速开始

### 1. 基础安全配置

在 `.env` 文件中配置：

```bash
# 生产环境必须禁用调试
DEBUG=false

# 使用强密钥
SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(32))")

# 配置 CORS
CORS_ORIGINS=https://yourdomain.com

# 启用速率限制
RATE_LIMIT=100

# 配置可信主机
TRUSTED_HOSTS=yourdomain.com,www.yourdomain.com
```

### 2. 启用 HTTPS

#### 使用 Let's Encrypt

```bash
# 安装 Certbot
sudo apt-get install certbot python3-certbot-nginx

# 获取证书
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com

# 自动续期
sudo certbot renew --dry-run
```

#### 使用自签名证书（开发环境）

```bash
# 生成证书
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout ssl/key.pem \
  -out ssl/cert.pem

# 更新 nginx 配置
# 在 nginx.conf 中添加 SSL 配置
```

### 3. 配置防火墙

```bash
# Ubuntu/Debian
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 22/tcp
sudo ufw enable

# 检查状态
sudo ufw status
```

## 🛡️ 安全中间件

### 1. 速率限制 (Rate Limiting)

**功能**: 限制客户端请求频率，防止 DDoS 攻击

**配置**:
```python
# backend/app/middleware/security.py
RateLimitMiddleware(
    app,
    requests_per_minute=100  # 每分钟最多 100 个请求
)
```

**环境变量**:
```bash
RATE_LIMIT=100
```

**响应头**:
```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1704067200
```

**超限响应**:
```json
{
  "detail": "Too many requests. Please try again later.",
  "retry_after": 60
}
```

### 2. 安全头 (Security Headers)

**功能**: 添加安全相关的 HTTP 头

**配置的头**:

| 头名称 | 值 | 说明 |
|--------|-----|------|
| X-Frame-Options | DENY | 防止点击劫持 |
| X-Content-Type-Options | nosniff | 防止 MIME 嗅探 |
| X-XSS-Protection | 1; mode=block | XSS 保护 |
| Content-Security-Policy | ... | 内容安全策略 |
| Strict-Transport-Security | max-age=31536000 | HTTPS 强制 |
| Referrer-Policy | strict-origin-when-cross-origin | 引用策略 |
| Permissions-Policy | ... | 权限策略 |

### 3. 输入验证 (Input Validation)

**功能**: 检测和阻止恶意输入

**检测的模式**:
- XSS 攻击: `<script>`, `javascript:`
- SQL 注入: `union select`, `drop table`
- 路径遍历: `../`
- 命令注入: `exec(`, `eval(`

**示例**:
```python
# 危险输入会被拒绝
POST /api/v1/datasets/upload
{
  "filename": "../../../etc/passwd"  # ❌ 被阻止
}

# 响应
{
  "detail": "Invalid input detected"
}
```

### 4. CORS 配置

**功能**: 控制跨域资源共享

**配置**:
```python
CORSMiddleware(
    allow_origins=["https://yourdomain.com"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)
```

**环境变量**:
```bash
CORS_ORIGINS=https://yourdomain.com,https://www.yourdomain.com
CORS_CREDENTIALS=true
CORS_METHODS=GET,POST,PUT,DELETE
```

### 5. 请求日志 (Request Logging)

**功能**: 记录所有请求和响应

**日志内容**:
```json
{
  "timestamp": "2024-01-01T12:00:00.000Z",
  "request_id": "a1b2c3d4",
  "method": "POST",
  "path": "/api/v1/recommendation/suggest",
  "client_ip": "192.168.1.100",
  "user_agent": "Mozilla/5.0...",
  "status_code": 200,
  "process_time": 1.234
}
```

**响应头**:
```
X-Request-ID: a1b2c3d4
X-Process-Time: 1.234
```

## 🔐 认证和授权

### JWT 认证 (可选)

如果需要用户认证，可以添加 JWT 支持：

#### 1. 安装依赖

```bash
pip install python-jose[cryptography] passlib[bcrypt]
```

#### 2. 创建认证模块

```python
# backend/app/auth/jwt.py
from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext

SECRET_KEY = "your-secret-key"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None
```

#### 3. 添加认证依赖

```python
# backend/app/auth/dependencies.py
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

security = HTTPBearer()

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials
    payload = verify_token(token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials"
        )
    return payload
```

#### 4. 保护端点

```python
from app.auth.dependencies import get_current_user

@router.post("/recommendation/suggest")
async def suggest_samples(
    request: SuggestRequest,
    current_user: dict = Depends(get_current_user)
):
    # 只有认证用户可以访问
    ...
```

## 🔒 数据安全

### 1. 敏感数据加密

```python
from cryptography.fernet import Fernet

# 生成密钥
key = Fernet.generate_key()
cipher = Fernet(key)

# 加密
encrypted = cipher.encrypt(b"sensitive data")

# 解密
decrypted = cipher.decrypt(encrypted)
```

### 2. 密码哈希

```python
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# 哈希密码
hashed = pwd_context.hash("password123")

# 验证密码
is_valid = pwd_context.verify("password123", hashed)
```

### 3. 数据库连接加密

```bash
# 使用 SSL 连接 PostgreSQL
DATABASE_URL=postgresql://user:pass@host:5432/db?sslmode=require

# 使用 TLS 连接 Redis
REDIS_URL=rediss://user:pass@host:6379/0
```

### 4. 文件上传安全

```python
# 验证文件类型
ALLOWED_EXTENSIONS = {".zip", ".tar", ".gz", ".pth", ".npy"}

def validate_file(filename: str):
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError("Invalid file type")

# 限制文件大小
MAX_FILE_SIZE = 2 * 1024 * 1024 * 1024  # 2GB

# 扫描病毒（可选）
import clamd
cd = clamd.ClamdUnixSocket()
scan_result = cd.scan(file_path)
```

## 🔍 安全审计

### 1. 安全事件日志

记录以下安全事件：
- 认证失败
- 授权失败
- 速率限制触发
- 输入验证失败
- 异常访问模式

```python
logger.warning(
    "Security event",
    extra={
        "event_type": "rate_limit_exceeded",
        "client_ip": client_ip,
        "path": request.url.path,
        "timestamp": datetime.now().isoformat()
    }
)
```

### 2. 审计追踪

记录关键操作：
- 用户登录/登出
- 数据修改
- 配置更改
- 文件上传/删除

```python
audit_log = {
    "user_id": user_id,
    "action": "file_upload",
    "resource": filename,
    "timestamp": datetime.now(),
    "ip_address": client_ip,
    "user_agent": user_agent
}
```

### 3. 定期安全扫描

```bash
# Docker 镜像扫描
docker scan web-timevis-api

# 依赖漏洞扫描
pip install safety
safety check

# 代码安全扫描
pip install bandit
bandit -r backend/
```

## 🛠️ 安全配置检查清单

### 部署前检查

- [ ] 修改默认密钥和密码
- [ ] 启用 HTTPS
- [ ] 配置防火墙
- [ ] 设置 CORS 策略
- [ ] 启用速率限制
- [ ] 配置安全头
- [ ] 启用输入验证
- [ ] 配置日志记录
- [ ] 设置备份策略
- [ ] 测试安全配置

### 运行时检查

- [ ] 监控安全事件
- [ ] 审查访问日志
- [ ] 检查异常模式
- [ ] 更新依赖包
- [ ] 扫描安全漏洞
- [ ] 测试备份恢复
- [ ] 审查权限配置
- [ ] 验证加密配置

## 🐛 常见安全问题

### 1. CORS 错误

**问题**: 前端无法访问 API

**解决**:
```bash
# 在 .env 中配置正确的源
CORS_ORIGINS=http://localhost:3000,https://yourdomain.com
```

### 2. 速率限制过严

**问题**: 正常用户被限制

**解决**:
```bash
# 调整速率限制
RATE_LIMIT=200  # 增加到 200 请求/分钟
```

### 3. SSL 证书错误

**问题**: HTTPS 连接失败

**解决**:
```bash
# 检查证书
openssl x509 -in ssl/cert.pem -text -noout

# 更新证书
sudo certbot renew
```

### 4. 输入验证过严

**问题**: 合法输入被拒绝

**解决**:
```python
# 调整验证规则
# 在 security.py 中修改 DANGEROUS_PATTERNS
```

## 📚 安全资源

### 文档
- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)
- [Docker Security](https://docs.docker.com/engine/security/)

### 工具
- [Safety](https://github.com/pyupio/safety) - Python 依赖扫描
- [Bandit](https://github.com/PyCQA/bandit) - Python 代码扫描
- [Trivy](https://github.com/aquasecurity/trivy) - 容器扫描
- [OWASP ZAP](https://www.zaproxy.org/) - Web 应用扫描

### 最佳实践
- [CIS Docker Benchmark](https://www.cisecurity.org/benchmark/docker)
- [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework)
- [PCI DSS](https://www.pcisecuritystandards.org/)

## 🆘 安全事件响应

### 发现安全问题

1. **不要公开披露**
2. **联系维护者**: security@example.com
3. **提供详细信息**:
   - 问题描述
   - 复现步骤
   - 影响范围
   - 建议修复方案

### 响应流程

1. **确认问题** (24小时内)
2. **评估影响** (48小时内)
3. **开发修复** (7天内)
4. **发布补丁** (14天内)
5. **公开披露** (30天后)

---

**最后更新**: 2026-02-07  
**版本**: 1.0.0
