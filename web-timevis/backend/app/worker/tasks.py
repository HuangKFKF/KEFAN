"""
Celery tasks for background processing
"""
import asyncio
import os
from celery import current_task
from app.worker.celery_app import celery_app
from app.training.proxy_trainer import ProxyTrainer
from app.training.active_learning_trainer import ActiveLearningTrainer
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)


@celery_app.task(bind=True)
def train_model_task(self, task_id: str, config: Dict[str, Any]):
    """Background task for model training"""
    try:
        logger.info(f"Starting training task: {task_id}")
        
        # Create progress callback
        async def progress_callback(progress: float, message: str):
            self.update_state(
                state="PROGRESS",
                meta={
                    "current": progress,
                    "total": 100,
                    "status": message,
                    "task_id": task_id
                }
            )
        
        # Run training in async context
        result = asyncio.run(_run_training_async(task_id, config, progress_callback))
        
        logger.info(f"Training task completed: {task_id}")
        return result
        
    except Exception as e:
        logger.error(f"Training task failed: {task_id}, error: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e), "task_id": task_id}
        )
        raise


async def _run_training_async(task_id: str, config: Dict[str, Any], progress_callback):
    """Run training in async context"""
    # Determine training mode
    training_mode = config.get("training_mode", "proxy")
    
    # Create output directory
    output_dir = os.path.join("/app/models", task_id)
    os.makedirs(output_dir, exist_ok=True)
    
    # Initialize trainer based on mode
    if training_mode == "proxy":
        trainer = ProxyTrainer(config, progress_callback)
    elif training_mode == "active_learning":
        trainer = ActiveLearningTrainer(config, progress_callback)
    else:
        raise ValueError(f"Unknown training mode: {training_mode}")
    
    # Get dataset path (placeholder)
    dataset_path = config.get("dataset_path", "/app/data/placeholder")
    
    # Execute training
    result = await trainer.train(dataset_path, output_dir)
    
    return {
        "status": "completed",
        "task_id": task_id,
        "training_mode": training_mode,
        "result": result
    }


@celery_app.task(bind=True)
def generate_visualization_task(self, task_id: str, config: Dict[str, Any]):
    """Background task for visualization generation"""
    try:
        logger.info(f"Starting visualization generation: {task_id}")
        
        # Update task status
        self.update_state(
            state="PROGRESS",
            meta={"current": 0, "total": 100, "status": "Loading model..."}
        )
        
        # TODO: Implement actual visualization generation
        # This is a placeholder implementation
        import time
        steps = ["Loading model", "Generating embeddings", "Creating background", "Saving results"]
        
        for i, step in enumerate(steps):
            time.sleep(2)  # Simulate work
            self.update_state(
                state="PROGRESS",
                meta={
                    "current": (i + 1) * 25,
                    "total": 100,
                    "status": step
                }
            )
        
        logger.info(f"Visualization generation completed: {task_id}")
        return {
            "status": "completed",
            "result": "Visualization generated successfully",
            "embedding_path": f"/app/data/{task_id}_embeddings.npy",
            "background_path": f"/app/data/{task_id}_background.png"
        }
        
    except Exception as e:
        logger.error(f"Visualization generation failed: {task_id}, error: {e}")
        self.update_state(
            state="FAILURE",
            meta={"error": str(e)}
        )
        raise