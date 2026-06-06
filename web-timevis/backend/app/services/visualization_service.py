"""
Visualization management service
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from typing import List, Optional
from uuid import UUID
import logging

from app.models.visualization import Visualization
from app.schemas.visualization import (
    VisualizationCreate, VisualizationData, EmbeddingData,
    InteractiveQuery, InteractiveResponse
)

logger = logging.getLogger(__name__)


class VisualizationService:
    """Service for visualization management operations"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def create_visualization(self, viz_create: VisualizationCreate) -> Visualization:
        """Create a new visualization"""
        try:
            visualization = Visualization(
                task_id=viz_create.task_id,
                name=viz_create.name,
                description=viz_create.description,
                visualization_type=viz_create.visualization_type,
                config=viz_create.config,
                status="generating"
            )
            
            self.db.add(visualization)
            await self.db.commit()
            await self.db.refresh(visualization)
            
            logger.info(f"Visualization created: {visualization.id}")
            return visualization
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to create visualization: {e}")
            raise
    
    async def get_visualization(self, viz_id: UUID) -> Optional[Visualization]:
        """Get visualization by ID"""
        try:
            result = await self.db.execute(
                select(Visualization).where(Visualization.id == viz_id)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"Failed to get visualization {viz_id}: {e}")
            return None
    
    async def get_by_task_id(self, task_id: UUID) -> List[Visualization]:
        """Get all visualizations for a training task"""
        try:
            result = await self.db.execute(
                select(Visualization).where(Visualization.task_id == task_id)
            )
            return result.scalars().all()
        except Exception as e:
            logger.error(f"Failed to get visualizations for task {task_id}: {e}")
            return []
    
    async def delete_visualization(self, viz_id: UUID) -> bool:
        """Delete visualization"""
        try:
            viz = await self.get_visualization(viz_id)
            if not viz:
                return False
            
            # TODO: Clean up associated files
            
            await self.db.execute(
                delete(Visualization).where(Visualization.id == viz_id)
            )
            await self.db.commit()
            
            logger.info(f"Visualization deleted: {viz_id}")
            return True
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to delete visualization {viz_id}: {e}")
            return False
    
    async def get_visualization_data(self, viz_id: UUID, epochs: Optional[List[int]] = None) -> Optional[VisualizationData]:
        """Get complete visualization data"""
        try:
            viz = await self.get_visualization(viz_id)
            if not viz:
                return None
            
            # TODO: Implement actual data loading from files
            # This is a placeholder implementation
            available_epochs = [1, 2, 3] if not epochs else epochs
            
            embeddings = {}
            for epoch in available_epochs:
                embeddings[str(epoch)] = EmbeddingData(
                    epoch=epoch,
                    embeddings=[[0.1, 0.2], [0.3, 0.4], [0.5, 0.6]],  # Placeholder
                    labels=[0, 1, 2],  # Placeholder
                    colors=["red", "blue", "green"]  # Placeholder
                )
            
            return VisualizationData(
                task_id=viz.task_id,
                epochs=available_epochs,
                embeddings=embeddings,
                background_images={str(epoch): "placeholder_base64_image" for epoch in available_epochs},
                metadata={"placeholder": True}
            )
            
        except Exception as e:
            logger.error(f"Failed to get visualization data {viz_id}: {e}")
            return None
    
    async def get_embedding_data(self, viz_id: UUID, epoch: int) -> Optional[EmbeddingData]:
        """Get embedding data for specific epoch"""
        try:
            viz = await self.get_visualization(viz_id)
            if not viz:
                return None
            
            # TODO: Implement actual embedding data loading
            # This is a placeholder implementation
            return EmbeddingData(
                epoch=epoch,
                embeddings=[[0.1, 0.2], [0.3, 0.4], [0.5, 0.6]],  # Placeholder
                labels=[0, 1, 2],  # Placeholder
                colors=["red", "blue", "green"]  # Placeholder
            )
            
        except Exception as e:
            logger.error(f"Failed to get embedding data {viz_id}, epoch {epoch}: {e}")
            return None
    
    async def get_background_image(self, viz_id: UUID, epoch: int) -> Optional[str]:
        """Get background image for specific epoch"""
        try:
            viz = await self.get_visualization(viz_id)
            if not viz:
                return None
            
            # TODO: Implement actual background image loading
            # This is a placeholder implementation
            return "placeholder_base64_image_data"
            
        except Exception as e:
            logger.error(f"Failed to get background image {viz_id}, epoch {epoch}: {e}")
            return None
    
    async def get_animation_data(self, viz_id: UUID) -> Optional[dict]:
        """Get animation data for time-travelling visualization"""
        try:
            viz = await self.get_visualization(viz_id)
            if not viz:
                return None
            
            # TODO: Implement actual animation data generation
            # This is a placeholder implementation
            return {
                "epochs": [1, 2, 3],
                "transitions": [
                    {"from": 1, "to": 2, "duration": 1000},
                    {"from": 2, "to": 3, "duration": 1000}
                ],
                "config": {
                    "fps": 30,
                    "loop": True
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to get animation data {viz_id}: {e}")
            return None
    
    async def interactive_query(self, viz_id: UUID, query: InteractiveQuery) -> Optional[InteractiveResponse]:
        """Perform interactive query on visualization"""
        try:
            viz = await self.get_visualization(viz_id)
            if not viz:
                return None
            
            # TODO: Implement actual interactive query processing
            # This is a placeholder implementation
            selected_points = []
            if query.point_indices:
                selected_points = [
                    {"index": idx, "coordinates": [0.1 * idx, 0.2 * idx], "label": idx % 3}
                    for idx in query.point_indices
                ]
            
            return InteractiveResponse(
                selected_points=selected_points,
                statistics={"count": len(selected_points)},
                related_points=[]
            )
            
        except Exception as e:
            logger.error(f"Failed to perform interactive query {viz_id}: {e}")
            return None