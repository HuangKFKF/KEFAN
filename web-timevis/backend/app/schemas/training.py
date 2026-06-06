"""
Training task Pydantic schemas
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID
from enum import Enum


class TrainingMode(str, Enum):
    """Training mode enumeration"""
    PROXY = "proxy"
    ACTIVE_LEARNING = "active_learning"


class TaskStatus(str, Enum):
    """Task status enumeration"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TrainingConfig(BaseModel):
    """Training configuration schema"""
    # Basic training parameters
    epochs: int = Field(default=3, ge=1, le=100, description="Number of training epochs")
    batch_size: int = Field(default=128, ge=1, le=1024, description="Batch size")
    learning_rate: float = Field(default=0.01, gt=0, le=1, description="Learning rate")
    
    # Model architecture
    encoder_dims: List[int] = Field(
        default=[512, 256, 256, 256, 256, 2],
        description="Encoder layer dimensions"
    )
    decoder_dims: List[int] = Field(
        default=[2, 256, 256, 256, 256, 512],
        description="Decoder layer dimensions"
    )
    
    # Visualization parameters
    n_neighbors: int = Field(default=15, ge=1, le=100, description="Number of neighbors for k-NN")
    max_epoch: int = Field(default=20, ge=1, le=200, description="Maximum epochs for visualization")
    patience: int = Field(default=3, ge=1, le=20, description="Early stopping patience")
    
    # Additional parameters
    use_gpu: bool = Field(default=True, description="Use GPU if available")
    random_seed: Optional[int] = Field(default=42, description="Random seed for reproducibility")
    
    # Mode-specific parameters
    active_learning_params: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Active learning specific parameters"
    )


class TrainingTaskBase(BaseModel):
    """Base training task schema"""
    task_name: str = Field(..., description="Task name")
    training_mode: TrainingMode = Field(..., description="Training mode")
    config: TrainingConfig = Field(..., description="Training configuration")


class TrainingTaskCreate(TrainingTaskBase):
    """Schema for creating a training task"""
    dataset_id: UUID = Field(..., description="Dataset ID")


class TrainingTaskUpdate(BaseModel):
    """Schema for updating a training task"""
    status: Optional[TaskStatus] = None
    progress: Optional[float] = Field(None, ge=0, le=100)
    current_epoch: Optional[int] = None
    results: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


class TrainingTaskResponse(TrainingTaskBase):
    """Schema for training task response"""
    id: UUID
    dataset_id: UUID
    status: TaskStatus
    progress: float
    current_epoch: int
    total_epochs: Optional[int] = None
    
    # Timestamps
    created_time: datetime
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    
    # Results and paths
    results: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    model_path: Optional[str] = None
    log_file_path: Optional[str] = None
    
    class Config:
        from_attributes = True


class TrainingProgress(BaseModel):
    """Schema for training progress updates"""
    task_id: UUID
    status: TaskStatus
    progress: float
    current_epoch: int
    total_epochs: int
    loss: Optional[float] = None
    metrics: Optional[Dict[str, float]] = None
    message: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TrainingControl(BaseModel):
    """Schema for training control commands"""
    action: str = Field(..., description="Control action: stop, pause, resume")
    reason: Optional[str] = Field(None, description="Reason for the action")