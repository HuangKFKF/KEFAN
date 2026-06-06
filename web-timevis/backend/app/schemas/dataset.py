"""
Dataset Pydantic schemas
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID


class DatasetBase(BaseModel):
    """Base dataset schema"""
    name: str = Field(..., description="Dataset name")
    description: Optional[str] = Field(None, description="Dataset description")


class DatasetCreate(DatasetBase):
    """Schema for creating a dataset"""
    original_filename: str = Field(..., description="Original filename")
    file_size: int = Field(..., description="File size in bytes")
    file_format: str = Field(..., description="File format")


class DatasetUpdate(BaseModel):
    """Schema for updating a dataset"""
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    num_samples: Optional[int] = None
    num_features: Optional[int] = None
    num_classes: Optional[int] = None
    class_names: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None


class DatasetResponse(DatasetBase):
    """Schema for dataset response"""
    id: UUID
    original_filename: str
    file_size: int
    file_format: str
    status: str
    upload_time: datetime
    validation_time: Optional[datetime] = None
    
    # Dataset metadata
    num_samples: Optional[int] = None
    num_features: Optional[int] = None
    num_classes: Optional[int] = None
    class_names: Optional[List[str]] = None
    
    # Additional fields
    metadata: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    
    class Config:
        from_attributes = True


class DatasetValidationResult(BaseModel):
    """Schema for dataset validation result"""
    is_valid: bool
    num_samples: Optional[int] = None
    num_features: Optional[int] = None
    num_classes: Optional[int] = None
    class_names: Optional[List[str]] = None
    error_message: Optional[str] = None
    warnings: Optional[List[str]] = None