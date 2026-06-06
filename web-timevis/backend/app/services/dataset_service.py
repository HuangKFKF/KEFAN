"""
Dataset management service
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete
from typing import List, Optional
from uuid import UUID
import logging

from app.models.dataset import Dataset
from app.schemas.dataset import DatasetCreate, DatasetUpdate, DatasetValidationResult
from app.services.file_service import FileService

logger = logging.getLogger(__name__)


class DatasetService:
    """Service for dataset management operations"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
        self.file_service = FileService()
    
    async def create_dataset(self, dataset_create: DatasetCreate, file_path: str) -> Dataset:
        """Create a new dataset"""
        try:
            dataset = Dataset(
                name=dataset_create.name,
                description=dataset_create.description,
                original_filename=dataset_create.original_filename,
                file_path=file_path,
                file_size=dataset_create.file_size,
                file_format=dataset_create.file_format,
                status="uploaded"
            )
            
            self.db.add(dataset)
            await self.db.commit()
            await self.db.refresh(dataset)
            
            logger.info(f"Dataset created: {dataset.id}")
            return dataset
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to create dataset: {e}")
            raise
    
    async def get_dataset(self, dataset_id: UUID) -> Optional[Dataset]:
        """Get dataset by ID"""
        try:
            result = await self.db.execute(
                select(Dataset).where(Dataset.id == dataset_id)
            )
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"Failed to get dataset {dataset_id}: {e}")
            return None
    
    async def list_datasets(self, skip: int = 0, limit: int = 100) -> List[Dataset]:
        """List datasets with pagination"""
        try:
            result = await self.db.execute(
                select(Dataset).offset(skip).limit(limit).order_by(Dataset.upload_time.desc())
            )
            return result.scalars().all()
        except Exception as e:
            logger.error(f"Failed to list datasets: {e}")
            return []
    
    async def update_dataset(self, dataset_id: UUID, dataset_update: DatasetUpdate) -> Optional[Dataset]:
        """Update dataset"""
        try:
            # Get existing dataset
            dataset = await self.get_dataset(dataset_id)
            if not dataset:
                return None
            
            # Update fields
            update_data = dataset_update.dict(exclude_unset=True)
            for field, value in update_data.items():
                setattr(dataset, field, value)
            
            await self.db.commit()
            await self.db.refresh(dataset)
            
            logger.info(f"Dataset updated: {dataset_id}")
            return dataset
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to update dataset {dataset_id}: {e}")
            return None
    
    async def delete_dataset(self, dataset_id: UUID) -> bool:
        """Delete dataset"""
        try:
            dataset = await self.get_dataset(dataset_id)
            if not dataset:
                return False
            
            # Delete file from disk
            await self.file_service.delete_file(dataset.file_path)
            
            # Delete from database
            await self.db.execute(
                delete(Dataset).where(Dataset.id == dataset_id)
            )
            await self.db.commit()
            
            logger.info(f"Dataset deleted: {dataset_id}")
            return True
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to delete dataset {dataset_id}: {e}")
            return False
    
    async def validate_dataset(self, dataset_id: UUID) -> Optional[DatasetValidationResult]:
        """Validate dataset format and content"""
        try:
            dataset = await self.get_dataset(dataset_id)
            if not dataset:
                return None
            
            # TODO: Implement actual dataset validation logic
            # This is a placeholder implementation
            validation_result = DatasetValidationResult(
                is_valid=True,
                num_samples=1000,  # Placeholder
                num_features=784,  # Placeholder
                num_classes=10,    # Placeholder
                class_names=["class_0", "class_1", "class_2"]  # Placeholder
            )
            
            # Update dataset with validation results
            if validation_result.is_valid:
                await self.update_dataset(dataset_id, DatasetUpdate(
                    status="validated",
                    num_samples=validation_result.num_samples,
                    num_features=validation_result.num_features,
                    num_classes=validation_result.num_classes,
                    class_names=validation_result.class_names
                ))
            else:
                await self.update_dataset(dataset_id, DatasetUpdate(
                    status="error",
                    metadata={"validation_error": validation_result.error_message}
                ))
            
            return validation_result
            
        except Exception as e:
            logger.error(f"Failed to validate dataset {dataset_id}: {e}")
            return DatasetValidationResult(
                is_valid=False,
                error_message=str(e)
            )