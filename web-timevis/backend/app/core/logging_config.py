"""
Logging configuration for DeepDebugger integration
"""
import logging
import logging.handlers
import os
import time
from functools import wraps
from pathlib import Path
from typing import Callable, Any


# ============================================================================
# Logging Configuration
# ============================================================================

def setup_logging(
    log_dir: str = "logs",
    log_level: str = "INFO",
    max_bytes: int = 10 * 1024 * 1024,  # 10 MB
    backup_count: int = 5
):
    """
    配置日志系统
    
    Args:
        log_dir: 日志目录
        log_level: 日志级别
        max_bytes: 单个日志文件最大大小
        backup_count: 保留的日志文件数量
    """
    # Create log directory
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))
    
    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)
    
    # File handler with rotation
    file_handler = logging.handlers.RotatingFileHandler(
        filename=log_path / "app.log",
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_formatter)
    root_logger.addHandler(file_handler)
    
    # Recommendation service logger
    recommendation_logger = logging.getLogger('app.services.recommendation_service')
    recommendation_handler = logging.handlers.RotatingFileHandler(
        filename=log_path / "recommendation.log",
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding='utf-8'
    )
    recommendation_handler.setLevel(logging.DEBUG)
    recommendation_handler.setFormatter(file_formatter)
    recommendation_logger.addHandler(recommendation_handler)
    
    # Anomaly detection service logger
    anomaly_logger = logging.getLogger('app.services.anomaly_detection_service')
    anomaly_handler = logging.handlers.RotatingFileHandler(
        filename=log_path / "anomaly_detection.log",
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding='utf-8'
    )
    anomaly_handler.setLevel(logging.DEBUG)
    anomaly_handler.setFormatter(file_formatter)
    anomaly_logger.addHandler(anomaly_handler)
    
    # API logger
    api_logger = logging.getLogger('app.api')
    api_handler = logging.handlers.RotatingFileHandler(
        filename=log_path / "api.log",
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding='utf-8'
    )
    api_handler.setLevel(logging.DEBUG)
    api_handler.setFormatter(file_formatter)
    api_logger.addHandler(api_handler)
    
    # Suppress noisy loggers
    logging.getLogger('uvicorn.access').setLevel(logging.WARNING)
    logging.getLogger('uvicorn.error').setLevel(logging.WARNING)
    
    logging.info(f"Logging configured: level={log_level}, dir={log_dir}")


# ============================================================================
# Performance Monitoring Decorator
# ============================================================================

def monitor_performance(func: Callable) -> Callable:
    """
    性能监控装饰器
    
    记录函数执行时间和参数
    
    Args:
        func: 要监控的函数
        
    Returns:
        Callable: 装饰后的函数
    """
    logger = logging.getLogger(func.__module__)
    
    @wraps(func)
    def sync_wrapper(*args, **kwargs) -> Any:
        start_time = time.time()
        func_name = func.__name__
        
        # Log function call
        logger.debug(f"Calling {func_name} with args={args[:2] if args else []}, kwargs={list(kwargs.keys())}")
        
        try:
            result = func(*args, **kwargs)
            elapsed_time = time.time() - start_time
            
            # Log success
            logger.info(f"{func_name} completed in {elapsed_time:.3f}s")
            
            return result
            
        except Exception as e:
            elapsed_time = time.time() - start_time
            
            # Log error
            logger.error(f"{func_name} failed after {elapsed_time:.3f}s: {str(e)}", exc_info=True)
            
            raise
    
    @wraps(func)
    async def async_wrapper(*args, **kwargs) -> Any:
        start_time = time.time()
        func_name = func.__name__
        
        # Log function call
        logger.debug(f"Calling {func_name} with args={args[:2] if args else []}, kwargs={list(kwargs.keys())}")
        
        try:
            result = await func(*args, **kwargs)
            elapsed_time = time.time() - start_time
            
            # Log success
            logger.info(f"{func_name} completed in {elapsed_time:.3f}s")
            
            return result
            
        except Exception as e:
            elapsed_time = time.time() - start_time
            
            # Log error
            logger.error(f"{func_name} failed after {elapsed_time:.3f}s: {str(e)}", exc_info=True)
            
            raise
    
    # Return appropriate wrapper based on function type
    import asyncio
    if asyncio.iscoroutinefunction(func):
        return async_wrapper
    else:
        return sync_wrapper


# ============================================================================
# Request Logging Middleware
# ============================================================================

class RequestLoggingMiddleware:
    """
    请求日志中间件
    
    记录所有 HTTP 请求和响应
    """
    
    def __init__(self, app):
        self.app = app
        self.logger = logging.getLogger('app.api.requests')
    
    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return
        
        # Extract request info
        method = scope['method']
        path = scope['path']
        client = scope.get('client', ('unknown', 0))
        
        start_time = time.time()
        
        # Log request
        self.logger.info(f"Request: {method} {path} from {client[0]}")
        
        # Capture response status
        status_code = None
        
        async def send_wrapper(message):
            nonlocal status_code
            if message['type'] == 'http.response.start':
                status_code = message['status']
            await send(message)
        
        try:
            await self.app(scope, receive, send_wrapper)
            
            # Log response
            elapsed_time = time.time() - start_time
            self.logger.info(
                f"Response: {method} {path} - {status_code} - {elapsed_time:.3f}s"
            )
            
        except Exception as e:
            elapsed_time = time.time() - start_time
            self.logger.error(
                f"Error: {method} {path} - {str(e)} - {elapsed_time:.3f}s",
                exc_info=True
            )
            raise


# ============================================================================
# Utility Functions
# ============================================================================

def log_system_info():
    """记录系统信息"""
    import platform
    import sys
    
    logger = logging.getLogger(__name__)
    
    logger.info("="*60)
    logger.info("System Information")
    logger.info("="*60)
    logger.info(f"Python version: {sys.version}")
    logger.info(f"Platform: {platform.platform()}")
    logger.info(f"Processor: {platform.processor()}")
    logger.info(f"Machine: {platform.machine()}")
    logger.info("="*60)


def log_service_startup(service_name: str, config: dict):
    """
    记录服务启动信息
    
    Args:
        service_name: 服务名称
        config: 配置信息
    """
    logger = logging.getLogger(__name__)
    
    logger.info("="*60)
    logger.info(f"{service_name} Starting")
    logger.info("="*60)
    for key, value in config.items():
        logger.info(f"{key}: {value}")
    logger.info("="*60)
