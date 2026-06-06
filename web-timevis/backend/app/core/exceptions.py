"""
Custom exception classes for DeepDebugger integration
"""
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from typing import Any, Optional
import logging

logger = logging.getLogger(__name__)


# ============================================================================
# Custom Exception Classes
# ============================================================================

class RecommendationError(Exception):
    """推荐服务异常基类"""
    def __init__(self, message: str, details: Optional[dict] = None):
        self.message = message
        self.details = details or {}
        super().__init__(self.message)


class DataNotFoundError(RecommendationError):
    """数据未找到异常"""
    def __init__(self, resource: str, identifier: str):
        message = f"{resource} not found: {identifier}"
        details = {"resource": resource, "identifier": identifier}
        super().__init__(message, details)


class InvalidStrategyError(RecommendationError):
    """无效策略异常"""
    def __init__(self, strategy: str, allowed_strategies: list):
        message = f"Invalid strategy '{strategy}'. Allowed: {allowed_strategies}"
        details = {"strategy": strategy, "allowed": allowed_strategies}
        super().__init__(message, details)


class InsufficientDataError(RecommendationError):
    """数据不足异常"""
    def __init__(self, required: int, available: int):
        message = f"Insufficient data: required {required}, available {available}"
        details = {"required": required, "available": available}
        super().__init__(message, details)


class ModelLoadError(RecommendationError):
    """模型加载异常"""
    def __init__(self, model_path: str, error: str):
        message = f"Failed to load model from {model_path}: {error}"
        details = {"model_path": model_path, "error": error}
        super().__init__(message, details)


class CacheError(RecommendationError):
    """缓存异常"""
    def __init__(self, operation: str, error: str):
        message = f"Cache {operation} failed: {error}"
        details = {"operation": operation, "error": error}
        super().__init__(message, details)


# ============================================================================
# Exception Handlers
# ============================================================================

async def recommendation_error_handler(request: Request, exc: RecommendationError):
    """
    处理推荐服务异常
    
    Args:
        request: FastAPI 请求对象
        exc: 推荐服务异常
        
    Returns:
        JSONResponse: 错误响应
    """
    logger.error(f"RecommendationError: {exc.message}", extra={"details": exc.details})
    
    return JSONResponse(
        status_code=400,
        content={
            "error": exc.__class__.__name__,
            "message": exc.message,
            "details": exc.details
        }
    )


async def data_not_found_handler(request: Request, exc: DataNotFoundError):
    """
    处理数据未找到异常
    
    Args:
        request: FastAPI 请求对象
        exc: 数据未找到异常
        
    Returns:
        JSONResponse: 错误响应
    """
    logger.warning(f"DataNotFoundError: {exc.message}", extra={"details": exc.details})
    
    return JSONResponse(
        status_code=404,
        content={
            "error": "DataNotFound",
            "message": exc.message,
            "details": exc.details
        }
    )


async def invalid_strategy_handler(request: Request, exc: InvalidStrategyError):
    """
    处理无效策略异常
    
    Args:
        request: FastAPI 请求对象
        exc: 无效策略异常
        
    Returns:
        JSONResponse: 错误响应
    """
    logger.warning(f"InvalidStrategyError: {exc.message}", extra={"details": exc.details})
    
    return JSONResponse(
        status_code=400,
        content={
            "error": "InvalidStrategy",
            "message": exc.message,
            "details": exc.details
        }
    )


async def general_exception_handler(request: Request, exc: Exception):
    """
    处理通用异常
    
    Args:
        request: FastAPI 请求对象
        exc: 异常对象
        
    Returns:
        JSONResponse: 错误响应
    """
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "InternalServerError",
            "message": "An internal server error occurred",
            "details": {"error": str(exc)}
        }
    )


# ============================================================================
# Exception Handler Registration
# ============================================================================

def register_exception_handlers(app):
    """
    注册异常处理器到 FastAPI 应用
    
    Args:
        app: FastAPI 应用实例
    """
    app.add_exception_handler(RecommendationError, recommendation_error_handler)
    app.add_exception_handler(DataNotFoundError, data_not_found_handler)
    app.add_exception_handler(InvalidStrategyError, invalid_strategy_handler)
    app.add_exception_handler(Exception, general_exception_handler)
    
    logger.info("Registered custom exception handlers")
