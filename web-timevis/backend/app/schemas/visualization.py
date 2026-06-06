"""
Visualization Pydantic schemas
"""
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime
from uuid import UUID


class VisualizationBase(BaseModel):
    """Base visualization schema"""
    name: str = Field(..., description="Visualization name")
    description: Optional[str] = Field(None, description="Visualization description")
    visualization_type: str = Field(default="embedding", description="Type of visualization")


class VisualizationCreate(VisualizationBase):
    """Schema for creating a visualization"""
    task_id: UUID = Field(..., description="Training task ID")
    config: Optional[Dict[str, Any]] = Field(None, description="Visualization configuration")


class VisualizationResponse(VisualizationBase):
    """Schema for visualization response"""
    id: UUID
    task_id: UUID
    status: str
    dimensions: int
    num_points: Optional[int] = None
    num_epochs: Optional[int] = None
    
    # Timestamps
    created_time: datetime
    updated_time: datetime
    
    # Data paths
    embedding_data_path: Optional[str] = None
    background_image_path: Optional[str] = None
    animation_data_path: Optional[str] = None
    
    # Additional fields
    config: Optional[Dict[str, Any]] = None
    statistics: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    
    class Config:
        from_attributes = True


class EmbeddingData(BaseModel):
    """Schema for embedding data"""
    epoch: int
    embeddings: List[List[float]]  # 2D coordinates
    labels: Optional[List[int]] = None
    colors: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None


class VisualizationData(BaseModel):
    """Schema for complete visualization data"""
    task_id: UUID
    epochs: List[int]
    embeddings: Dict[str, EmbeddingData]  # epoch -> embedding data
    background_images: Optional[Dict[str, str]] = None  # epoch -> base64 image
    animation_config: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None


class InteractiveQuery(BaseModel):
    """Schema for interactive visualization queries"""
    task_id: UUID
    epoch: Optional[int] = None
    point_indices: Optional[List[int]] = None
    region: Optional[Dict[str, float]] = None  # x_min, x_max, y_min, y_max
    filters: Optional[Dict[str, Any]] = None


class InteractiveResponse(BaseModel):
    """Schema for interactive query response"""
    selected_points: List[Dict[str, Any]]
    statistics: Dict[str, Any]
    related_points: Optional[List[Dict[str, Any]]] = None