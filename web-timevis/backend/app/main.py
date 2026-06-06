"""
FastAPI main application entry point
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import logging

# Import path configuration FIRST to setup sys.path
from app.core.paths import VIS_MODULE_AVAILABLE, VIS_PATH

from app.core.config import settings
from app.core.database import init_db
from app.api.v1.api import api_router
from app.core.logging_config import setup_logging

# Setup logging
setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    logger.info("Starting Time-Travelling Visualization API...")
    
    # Check Vis module availability
    if VIS_MODULE_AVAILABLE:
        logger.info(f"✓ Vis module loaded from: {VIS_PATH}")
    else:
        logger.warning(f"✗ Vis module not available at: {VIS_PATH}")
    
    # Initialize database
    init_db()
    logger.info("Database initialized")
    
    # Initialize training service (triggers recovery of running tasks)
    from app.services.training_service import training_service
    logger.info("Training service initialized")
    
    yield
    
    # Shutdown
    logger.info("Shutting down API...")


# Create FastAPI application
app = FastAPI(
    title="Time-Travelling Visualization API",
    description="Web API for Time-Travelling Visualization Platform",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_HOSTS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(api_router, prefix="/api/v1")

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "timevis-api",
        "version": "1.0.0"
    }

# Root endpoint
@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Time-Travelling Visualization API",
        "docs": "/docs",
        "health": "/health"
    }

# Mount static files (for serving frontend in production)
if settings.SERVE_STATIC:
    app.mount("/static", StaticFiles(directory="static"), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level="info"
    )