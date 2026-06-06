"""
Security Middleware
安全中间件
"""

from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
import time
import hashlib
from collections import defaultdict
from datetime import datetime, timedelta
import re
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    速率限制中间件
    Rate Limiting Middleware
    """
    
    def __init__(self, app, requests_per_minute: int = 100):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.requests: Dict[str, List[datetime]] = defaultdict(list)
        self.cleanup_interval = 60  # 清理间隔（秒）
        self.last_cleanup = time.time()
    
    def _get_client_ip(self, request: Request) -> str:
        """获取客户端 IP"""
        # 优先从 X-Forwarded-For 获取（如果使用反向代理）
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        
        # 从 X-Real-IP 获取
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        # 直接从客户端获取
        return request.client.host if request.client else "unknown"
    
    def _cleanup_old_requests(self):
        """清理过期的请求记录"""
        now = time.time()
        if now - self.last_cleanup < self.cleanup_interval:
            return
        
        cutoff = datetime.now() - timedelta(minutes=1)
        for ip in list(self.requests.keys()):
            self.requests[ip] = [
                req_time for req_time in self.requests[ip]
                if req_time > cutoff
            ]
            if not self.requests[ip]:
                del self.requests[ip]
        
        self.last_cleanup = now
    
    async def dispatch(self, request: Request, call_next):
        """处理请求"""
        # 跳过健康检查和静态文件
        if request.url.path in ["/health", "/metrics"] or request.url.path.startswith("/static"):
            return await call_next(request)
        
        # 获取客户端 IP
        client_ip = self._get_client_ip(request)
        
        # 清理过期记录
        self._cleanup_old_requests()
        
        # 检查速率限制
        now = datetime.now()
        cutoff = now - timedelta(minutes=1)
        
        # 过滤最近一分钟的请求
        recent_requests = [
            req_time for req_time in self.requests[client_ip]
            if req_time > cutoff
        ]
        
        if len(recent_requests) >= self.requests_per_minute:
            logger.warning(f"Rate limit exceeded for IP: {client_ip}")
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "detail": "Too many requests. Please try again later.",
                    "retry_after": 60
                },
                headers={"Retry-After": "60"}
            )
        
        # 记录请求
        self.requests[client_ip].append(now)
        
        # 继续处理请求
        response = await call_next(request)
        
        # 添加速率限制头
        response.headers["X-RateLimit-Limit"] = str(self.requests_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(
            self.requests_per_minute - len(recent_requests) - 1
        )
        response.headers["X-RateLimit-Reset"] = str(int((cutoff + timedelta(minutes=1)).timestamp()))
        
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    安全头中间件
    Security Headers Middleware
    """
    
    async def dispatch(self, request: Request, call_next):
        """添加安全头"""
        response = await call_next(request)
        
        # 防止点击劫持
        response.headers["X-Frame-Options"] = "DENY"
        
        # 防止 MIME 类型嗅探
        response.headers["X-Content-Type-Options"] = "nosniff"
        
        # XSS 保护
        response.headers["X-XSS-Protection"] = "1; mode=block"
        
        # 内容安全策略
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:; "
            "connect-src 'self' ws: wss:;"
        )
        
        # 严格传输安全（HTTPS）
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )
        
        # 引用策略
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        
        # 权限策略
        response.headers["Permissions-Policy"] = (
            "geolocation=(), microphone=(), camera=()"
        )
        
        return response


class InputValidationMiddleware(BaseHTTPMiddleware):
    """
    输入验证中间件
    Input Validation Middleware
    """
    
    # 危险模式列表
    DANGEROUS_PATTERNS = [
        r"<script[^>]*>.*?</script>",  # XSS
        r"javascript:",  # JavaScript 协议
        r"on\w+\s*=",  # 事件处理器
        r"\.\.\/",  # 路径遍历
        r"union\s+select",  # SQL 注入
        r"drop\s+table",  # SQL 注入
        r"exec\s*\(",  # 命令注入
        r"eval\s*\(",  # 代码注入
    ]
    
    def __init__(self, app):
        super().__init__(app)
        self.patterns = [re.compile(p, re.IGNORECASE) for p in self.DANGEROUS_PATTERNS]
    
    def _check_dangerous_content(self, content: str) -> bool:
        """检查危险内容"""
        for pattern in self.patterns:
            if pattern.search(content):
                return True
        return False
    
    async def dispatch(self, request: Request, call_next):
        """验证输入"""
        # 跳过 GET 请求和静态文件
        if request.method == "GET" or request.url.path.startswith("/static"):
            return await call_next(request)
        
        # 检查查询参数
        for key, value in request.query_params.items():
            if self._check_dangerous_content(str(value)):
                logger.warning(f"Dangerous content detected in query param: {key}")
                return JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={"detail": "Invalid input detected"}
                )
        
        # 检查路径参数
        if self._check_dangerous_content(str(request.url.path)):
            logger.warning(f"Dangerous content detected in path: {request.url.path}")
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"detail": "Invalid path"}
            )
        
        # 继续处理请求
        return await call_next(request)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    请求日志中间件
    Request Logging Middleware
    """
    
    async def dispatch(self, request: Request, call_next):
        """记录请求"""
        # 记录请求开始
        start_time = time.time()
        request_id = hashlib.md5(
            f"{time.time()}{request.client.host if request.client else 'unknown'}".encode()
        ).hexdigest()[:8]
        
        # 添加请求 ID 到请求状态
        request.state.request_id = request_id
        
        # 记录请求信息
        logger.info(
            f"Request started",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "client_ip": request.client.host if request.client else "unknown",
                "user_agent": request.headers.get("user-agent", "unknown")
            }
        )
        
        # 处理请求
        try:
            response = await call_next(request)
            
            # 计算处理时间
            process_time = time.time() - start_time
            
            # 添加响应头
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Process-Time"] = f"{process_time:.3f}"
            
            # 记录响应信息
            logger.info(
                f"Request completed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "process_time": process_time
                }
            )
            
            return response
            
        except Exception as e:
            # 记录错误
            logger.error(
                f"Request failed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "error": str(e)
                },
                exc_info=True
            )
            raise


def setup_security_middleware(app, config: dict):
    """
    配置安全中间件
    Setup Security Middleware
    
    Args:
        app: FastAPI 应用
        config: 配置字典
    """
    # CORS 中间件
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.get("cors_origins", ["*"]),
        allow_credentials=config.get("cors_credentials", True),
        allow_methods=config.get("cors_methods", ["*"]),
        allow_headers=config.get("cors_headers", ["*"]),
    )
    
    # 可信主机中间件
    if config.get("trusted_hosts"):
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=config["trusted_hosts"]
        )
    
    # 速率限制中间件
    if config.get("enable_rate_limit", True):
        app.add_middleware(
            RateLimitMiddleware,
            requests_per_minute=config.get("rate_limit", 100)
        )
    
    # 安全头中间件
    app.add_middleware(SecurityHeadersMiddleware)
    
    # 输入验证中间件
    if config.get("enable_input_validation", True):
        app.add_middleware(InputValidationMiddleware)
    
    # 请求日志中间件
    if config.get("enable_request_logging", True):
        app.add_middleware(RequestLoggingMiddleware)
    
    logger.info("Security middleware configured")
