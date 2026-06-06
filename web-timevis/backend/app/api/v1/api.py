"""
Main API router that includes all endpoint routers
"""
from fastapi import APIRouter

from app.api.v1.endpoints import datasets, training, visualization, websocket, recommendation

# Create main API router
api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(
    datasets.router, 
    prefix="/datasets", 
    tags=["datasets"]
)

api_router.include_router(
    training.router, 
    prefix="/training", 
    tags=["training"]
)

api_router.include_router(
    visualization.router, 
    prefix="/visualization", 
    tags=["visualization"]
)

api_router.include_router(
    websocket.router, 
    prefix="/ws", 
    tags=["websocket"]
)

api_router.include_router(
    recommendation.router,
    prefix="/recommendation",
    tags=["recommendation"]
)

# Health check for API
@api_router.get("/health")
async def api_health():
    """API health check"""
    return {"status": "healthy", "api_version": "v1"}