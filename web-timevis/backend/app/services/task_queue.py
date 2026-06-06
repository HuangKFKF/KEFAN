"""
Task queue service for managing background tasks
"""
import redis.asyncio as redis
import json
import logging
from typing import Dict, Any, Optional
from uuid import UUID

from app.core.config import settings

logger = logging.getLogger(__name__)


class TaskQueue:
    """Service for managing background task queue"""
    
    def __init__(self):
        self.redis_client = None
    
    async def get_redis_client(self):
        """Get Redis client connection"""
        if not self.redis_client:
            self.redis_client = redis.from_url(settings.REDIS_URL)
        return self.redis_client
    
    async def submit_training_task(self, task_id: UUID, task_data: Dict[str, Any]) -> bool:
        """Submit training task to queue"""
        try:
            client = await self.get_redis_client()
            
            # Add task to queue
            task_payload = {
                "task_id": str(task_id),
                "task_type": "training",
                "data": task_data
            }
            
            await client.lpush("training_queue", json.dumps(task_payload))
            logger.info(f"Training task submitted to queue: {task_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to submit training task {task_id}: {e}")
            return False
    
    async def control_task(self, task_id: UUID, action: str, reason: Optional[str] = None) -> bool:
        """Send control command to task"""
        try:
            client = await self.get_redis_client()
            
            control_payload = {
                "task_id": str(task_id),
                "action": action,
                "reason": reason
            }
            
            await client.publish(f"task_control_{task_id}", json.dumps(control_payload))
            logger.info(f"Control command sent to task {task_id}: {action}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send control command to task {task_id}: {e}")
            return False