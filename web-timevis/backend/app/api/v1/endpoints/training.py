"""
Training task management endpoints
"""
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Dict, Any, Optional
import logging
import uuid
from datetime import datetime

from app.core.config import settings
from app.services.training_service import training_service
from app.services.websocket_service import training_progress_callback

router = APIRouter()
logger = logging.getLogger(__name__)


class TrainingRequest(BaseModel):
    """Training request model"""
    dataset_path: str
    training_mode: str = "proxy"  # proxy or active_learning
    config: Optional[Dict[str, Any]] = None


class TrainingResponse(BaseModel):
    """Training response model"""
    task_id: str
    status: str
    message: str


async def run_training_task(task_id: str, request: TrainingRequest):
    """Background task to run training"""
    try:
        # Always use proxy mode since timevis_main.py requires tensorflow
        result = training_service.start_proxy_training(
            task_id=task_id,
            dataset_path=request.dataset_path,
            config=request.config or settings.DEFAULT_TRAINING_CONFIG,
            progress_callback=training_progress_callback
        )
        
        logger.info(f"Training task {task_id} completed: {result}")
        
    except Exception as e:
        logger.error(f"Training task {task_id} failed: {e}")


@router.post("/start", response_model=TrainingResponse)
async def start_training(request: TrainingRequest, background_tasks: BackgroundTasks):
    """Start a new training task"""
    try:
        # Generate task ID
        task_id = str(uuid.uuid4())
        
        # Validate training mode
        if request.training_mode not in ["proxy", "active_learning"]:
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid training mode: {request.training_mode}. Must be 'proxy' or 'active_learning'"
            )
        
        # Start background task
        background_tasks.add_task(run_training_task, task_id, request)
        
        logger.info(f"Training task {task_id} queued with mode: {request.training_mode}")
        
        return TrainingResponse(
            task_id=task_id,
            status="queued",
            message=f"Training task started successfully in {request.training_mode} mode"
        )
        
    except Exception as e:
        logger.error(f"Failed to start training: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{task_id}")
async def get_training_status(task_id: str):
    """Get training task status with real-time progress"""
    # First check active tasks (running training)
    progress = training_service.check_training_progress(task_id)
    
    if progress.get("status") != "not_found":
        return progress
    
    # If not in active tasks, check database
    task_status = training_service.get_task_status(task_id)
    
    if not task_status:
        raise HTTPException(status_code=404, detail="Training task not found")
    
    return task_status


@router.get("/")
async def list_training_tasks():
    """List all training tasks from database and active tasks"""
    tasks = []
    
    # Try to get tasks from database
    try:
        from app.core.database import SessionLocal
        from app.models.training_task import TrainingTask
        
        db = SessionLocal()
        try:
            # Get all tasks from database
            db_tasks = db.query(TrainingTask).order_by(TrainingTask.created_at.desc()).all()
            
            for task in db_tasks:
                tasks.append({
                    "task_id": task.task_id,
                    "dataset_id": task.dataset_id,
                    "training_mode": task.training_mode,
                    "status": task.status,
                    "progress": task.progress,
                    "current_epoch": task.current_epoch,
                    "total_epochs": task.total_epochs,
                    "result_path": task.result_path,
                    "model_path": task.model_path,
                    "visualization_path": task.visualization_path,
                    "final_accuracy": task.final_accuracy,
                    "final_loss": task.final_loss,
                    "training_time": task.training_time,
                    "error_message": task.error_message,
                    "created_at": task.created_at.isoformat() if task.created_at else None,
                    "started_at": task.started_at.isoformat() if task.started_at else None,
                    "completed_at": task.completed_at.isoformat() if task.completed_at else None,
                    "updated_at": task.updated_at.isoformat() if task.updated_at else None,
                    "config": task.config,
                    "mode": task.training_mode  # Add mode field for frontend compatibility
                })
        finally:
            db.close()
    except Exception as e:
        logger.warning(f"Failed to query database for training tasks: {e}")
        # Continue without database tasks
    
    # Add active tasks from memory (running training) and update their progress
    try:
        active_tasks = training_service.get_all_active_tasks()
        for task_id, task_data in active_tasks.items():
            # Update progress for running tasks
            if task_data.get("status") == "running":
                updated_progress = training_service.check_training_progress(task_id)
                if updated_progress.get("status") != "not_found":
                    # Update the task_data with latest progress
                    task_data.update(updated_progress)
            
            # Check if this task is already in the database tasks
            task_index = next((i for i, t in enumerate(tasks) if t["task_id"] == task_id), None)
            
            if task_index is not None:
                # Update existing task with latest data from active_tasks
                tasks[task_index].update({
                    "status": task_data.get("status", "running"),
                    "progress": task_data.get("progress", 0),
                    "current_epoch": task_data.get("current_epoch", 0),
                    "total_epochs": task_data.get("total_epochs", 0),
                    "mode": task_data.get("mode", "proxy")
                })
            else:
                # Add active task to the list
                tasks.insert(0, {  # Insert at beginning (most recent)
                    "task_id": task_id,
                    "dataset_id": None,
                    "training_mode": task_data.get("mode", "proxy"),
                    "status": task_data.get("status", "running"),
                    "progress": task_data.get("progress", 0),
                    "current_epoch": task_data.get("current_epoch", 0),
                    "total_epochs": task_data.get("total_epochs", 0),
                    "result_path": task_data.get("training_path"),
                    "model_path": None,
                    "visualization_path": None,
                    "final_accuracy": None,
                    "final_loss": None,
                    "training_time": None,
                    "error_message": None,
                    "created_at": task_data.get("started_at"),
                    "started_at": task_data.get("started_at"),
                    "completed_at": None,
                    "updated_at": None,
                    "config": task_data.get("config", {}),
                    "mode": task_data.get("mode", "proxy")
                })
    except Exception as e:
        logger.warning(f"Failed to get active tasks: {e}")
    
    # Return in the format expected by frontend: {tasks: [...]}
    return {"tasks": tasks}


@router.delete("/{task_id}")
async def cancel_training(task_id: str):
    """Cancel a training task"""
    success = training_service.cancel_task(task_id)
    
    if not success:
        raise HTTPException(
            status_code=404, 
            detail="Training task not found or cannot be cancelled"
        )
    
    logger.info(f"Training task {task_id} cancelled")
    
    return {"message": f"Training task {task_id} cancelled successfully"}


@router.get("/{task_id}/results")
async def get_training_results(task_id: str):
    """Get training task results"""
    task_status = training_service.get_task_status(task_id)
    
    if not task_status:
        raise HTTPException(status_code=404, detail="Training task not found")
    
    if task_status["status"] != "completed":
        raise HTTPException(
            status_code=400, 
            detail=f"Training task is not completed. Current status: {task_status['status']}"
        )
    
    # Load results from file
    import json
    try:
        with open(task_status["result_path"], "r") as f:
            results = json.load(f)
        return results
    except Exception as e:
        logger.error(f"Failed to load results for task {task_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to load training results")