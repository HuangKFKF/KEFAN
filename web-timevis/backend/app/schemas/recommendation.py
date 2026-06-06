"""
Pydantic schemas for recommendation and anomaly detection APIs
"""
from typing import List, Optional, Union
from pydantic import BaseModel, Field, validator


# ============================================================================
# Recommendation API Schemas
# ============================================================================

class SuggestRequest(BaseModel):
    """æŽ¨èæ ·æœ¬è¯·æ±‚"""
    task_id: str = Field(..., description="è®­ç»ƒä»»åŠ¡ ID")
    epoch: int = Field(..., ge=1, description="å½“å‰ epoch")
    strategy: str = Field(..., description="æŽ¨èç­–ç•¥: interest_potential, random, uncertainty")
    budget: int = Field(..., ge=1, le=1000, description="æŽ¨èæ•°é‡")
    accepted_indices: Optional[List[int]] = Field(default=[], description="å·²æŽ¥å—çš„æ ·æœ¬ç´¢å¼•")
    rejected_indices: Optional[List[int]] = Field(default=[], description="å·²æ‹’ç»çš„æ ·æœ¬ç´¢å¼•")
    
    @validator('strategy')
    def validate_strategy(cls, v):
        allowed = ['interest_potential', 'random', 'uncertainty']
        if v not in allowed:
            raise ValueError(f"Strategy must be one of {allowed}")
        return v
    
    class Config:
        schema_extra = {
            "example": {
                "task_id": "task-123",
                "epoch": 10,
                "strategy": "interest_potential",
                "budget": 10,
                "accepted_indices": [100, 200, 300],
                "rejected_indices": [400, 500]
            }
        }


class SuggestResponse(BaseModel):
    """æŽ¨èæ ·æœ¬å“åº”"""
    suggested_indices: List[int] = Field(..., description="æŽ¨èçš„æ ·æœ¬ç´¢å¼•")
    scores: List[float] = Field(..., description="æŽ¨èåˆ†æ•°")
    labels: List[Union[int, str]] = Field(..., description="label")
    predictions: List[Union[int, str]] = Field(..., description="prediction")
    confidences: List[float] = Field(..., description="é¢„æµ‹ç½®ä¿¡åº¦")
    metadata: dict = Field(..., description="å…ƒæ•°æ®")
    session_id: str = Field(..., description="ä¼šè¯ ID")
    # Detection-specific fields (optional)
    bounding_boxes: Optional[List[List[float]]] = Field(None, description="è¾¹ç•Œæ¡†åæ ‡ (ä»…æ£€æµ‹ä»»åŠ¡)")
    image_ids: Optional[List[int]] = Field(None, description="å›¾åƒID (ä»…æ£€æµ‹ä»»åŠ¡)")
    matched_ious: Optional[List[float]] = Field(None, description="IoU")
    detection_status: Optional[List[int]] = Field(None, description="detection status")
    class Config:
        schema_extra = {
            "example": {
                "suggested_indices": [1234, 5678, 9012],
                "scores": [0.95, 0.87, 0.82],
                "labels": [3, 7, 2],
                "predictions": [3, 7, 2],
                "confidences": [0.92, 0.85, 0.78],
                "metadata": {
                    "strategy": "interest_potential",
                    "total_samples": 50000,
                    "computation_time": 1.23,
                    "task_type": "classification"
                },
                "session_id": "uuid-string",
                "bounding_boxes": [[10.5, 20.3, 50.2, 80.1]],
                "image_ids": [0, 1, 2]
            }
        }


class FeedbackRequest(BaseModel):
    """ç”¨æˆ·åé¦ˆè¯·æ±‚"""
    task_id: str = Field(..., description="è®­ç»ƒä»»åŠ¡ ID")
    epoch: int = Field(..., ge=1, description="å½“å‰ epoch")
    accepted_indices: List[int] = Field(default=[], description="å·²æŽ¥å—çš„æ ·æœ¬ç´¢å¼•")
    rejected_indices: List[int] = Field(default=[], description="å·²æ‹’ç»çš„æ ·æœ¬ç´¢å¼•")
    session_id: Optional[str] = Field(None, description="ä¼šè¯ ID")
    
    @validator('accepted_indices', 'rejected_indices')
    def validate_indices(cls, v):
        if not isinstance(v, list):
            raise ValueError("Indices must be a list")
        return v
    
    class Config:
        schema_extra = {
            "example": {
                "task_id": "task-123",
                "epoch": 10,
                "accepted_indices": [100, 200, 300],
                "rejected_indices": [400, 500],
                "session_id": "uuid-string"
            }
        }


class FeedbackResponse(BaseModel):
    """ç”¨æˆ·åé¦ˆå“åº”"""
    status: str = Field(..., description="çŠ¶æ€: success æˆ– error")
    message: str = Field(..., description="æ¶ˆæ¯")
    feedback_count: dict = Field(..., description="åé¦ˆç»Ÿè®¡")
    
    class Config:
        schema_extra = {
            "example": {
                "status": "success",
                "message": "Feedback recorded successfully",
                "feedback_count": {
                    "accepted": 3,
                    "rejected": 2,
                    "total": 5
                }
            }
        }


# ============================================================================
# Anomaly Detection API Schemas
# ============================================================================

class AnomalyDetectRequest(BaseModel):
    """å¼‚å¸¸æ£€æµ‹è¯·æ±‚"""
    task_id: str = Field(..., description="è®­ç»ƒä»»åŠ¡ ID")
    epoch: int = Field(..., ge=1, description="å½“å‰ epoch")
    strategy: str = Field(..., description="æ£€æµ‹ç­–ç•¥: tb_sampling, feedback")
    budget: int = Field(..., ge=1, le=1000, description="æ£€æµ‹æ•°é‡")
    accepted_indices: Optional[List[int]] = Field(default=[], description="å·²æŽ¥å—çš„æ ·æœ¬ç´¢å¼•")
    rejected_indices: Optional[List[int]] = Field(default=[], description="å·²æ‹’ç»çš„æ ·æœ¬ç´¢å¼•")
    
    @validator('strategy')
    def validate_strategy(cls, v):
        allowed = ['tb_sampling', 'feedback']
        if v not in allowed:
            raise ValueError(f"Strategy must be one of {allowed}")
        return v
    
    class Config:
        schema_extra = {
            "example": {
                "task_id": "task-123",
                "epoch": 10,
                "strategy": "tb_sampling",
                "budget": 10,
                "accepted_indices": [],
                "rejected_indices": []
            }
        }


class AnomalyDetectResponse(BaseModel):
    """å¼‚å¸¸æ£€æµ‹å“åº”"""
    anomaly_indices: List[int] = Field(..., description="å¼‚å¸¸æ ·æœ¬ç´¢å¼•")
    clean_indices: List[int] = Field(..., description="å¹²å‡€æ ·æœ¬ç´¢å¼•")
    scores: List[float] = Field(..., description="å¼‚å¸¸åˆ†æ•°")
    labels: List[Union[int, str]] = Field(..., description="label")
    metadata: dict = Field(..., description="å…ƒæ•°æ®")
    # Detection-specific fields (optional)
    bounding_boxes: Optional[List[List[float]]] = Field(None, description="è¾¹ç•Œæ¡†åæ ‡ (ä»…æ£€æµ‹ä»»åŠ¡)")
    image_ids: Optional[List[int]] = Field(None, description="å›¾åƒID (ä»…æ£€æµ‹ä»»åŠ¡)")
    matched_ious: Optional[List[float]] = Field(None, description="IoU")
    detection_status: Optional[List[int]] = Field(None, description="detection status")

    class Config:
        schema_extra = {
            "example": {
                "anomaly_indices": [1234, 5678, 9012],
                "clean_indices": [111, 222, 333],
                "scores": [0.95, 0.87, 0.82],
                "labels": [3, 7, 2],
                "metadata": {
                    "strategy": "tb_sampling",
                    "total_anomalies": 3,
                    "computation_time": 1.23,
                    "task_type": "classification"
                },
                "bounding_boxes": [[10.5, 20.3, 50.2, 80.1]],
                "image_ids": [0, 1, 2]
            }
        }

