"""
Application configuration settings
"""
from pydantic_settings import BaseSettings
from typing import List, Optional
import os


class Settings(BaseSettings):
    """Application settings"""
    
    # Basic settings
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    SECRET_KEY: str = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
    
    # API settings
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Time-Travelling Visualization"
    
    # CORS settings
    ALLOWED_HOSTS: List[str] = [
        "http://localhost:3000",  # React dev server (default)
        "http://localhost:3001",  # React dev server (alternate port)
        "http://localhost:3002",  # React dev server (custom port)
        "http://localhost:80",    # Production frontend
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://127.0.0.1:3002",
        "http://127.0.0.1:80",
    ]
    
    # Database settings
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "postgresql://timevis:timevis123@localhost:5432/timevis"
    )
    
    # Redis settings
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    
    # Celery settings
    CELERY_BROKER_URL: str = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/1")
    CELERY_RESULT_BACKEND: str = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")
    
    # File storage settings
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "./uploads")
    MAX_UPLOAD_SIZE: int = int(os.getenv("MAX_UPLOAD_SIZE", "2147483648"))  # 2GB
    ALLOWED_EXTENSIONS: List[str] = [".zip", ".tar.gz", ".tar", ".7z"]
    
    # Training settings
    # 快速测试配置（用于验证训练功能）
    DEFAULT_TRAINING_CONFIG: dict = {
        "epochs": 2,  # 减少到 2 个 epoch（原来是 3）
        "batch_size": 256,  # 增加 batch size 加快训练（原来是 128）
        "learning_rate": 0.01,
        "encoder_dims": [512, 256, 256, 256, 256, 2],
        "decoder_dims": [2, 256, 256, 256, 256, 512],
        "n_neighbors": 15,
        "max_epoch": 10,  # 减少最大 epoch（原来是 20）
        "patience": 2  # 减少 patience（原来是 3）
    }
    
    # GPU settings
    USE_GPU: bool = os.getenv("USE_GPU", "false").lower() == "true"
    GPU_DEVICE_ID: int = int(os.getenv("GPU_DEVICE_ID", "0"))
    
    # Monitoring settings
    ENABLE_METRICS: bool = os.getenv("ENABLE_METRICS", "true").lower() == "true"
    METRICS_PORT: int = int(os.getenv("METRICS_PORT", "9090"))
    
    # Logging settings
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT: str = "json"  # json or text
    
    # Security settings
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8  # 8 days
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 30  # 30 days
    
    # Static files
    SERVE_STATIC: bool = os.getenv("SERVE_STATIC", "false").lower() == "true"
    STATIC_DIR: str = os.getenv("STATIC_DIR", "./static")
    
    class Config:
        case_sensitive = True
        env_file = ".env"


# Create global settings instance
settings = Settings()

# Ensure upload directory exists
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)