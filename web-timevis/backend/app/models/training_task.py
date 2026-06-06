"""
Training task model definitions
"""
from sqlalchemy import Column, Integer, String, DateTime, Text, JSON, Float, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base


class TrainingTask(Base):
    """Training task model"""
    __tablename__ = "training_tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(36), unique=True, nullable=False, index=True)  # UUID
    
    # Task configuration
    dataset_id = Column(Integer, ForeignKey("datasets.id"), nullable=False)
    training_mode = Column(String(50), nullable=False)  # proxy, active_learning
    task_type = Column(String(50), default="classification")  # classification, detection
    config = Column(JSON, nullable=False)  # Training configuration
    
    # Task status
    status = Column(String(50), default="queued")  # queued, running, completed, failed, cancelled
    progress = Column(Float, default=0.0)  # 0.0 to 100.0
    current_epoch = Column(Integer, default=0)
    total_epochs = Column(Integer, nullable=False)
    
    # Detection-specific fields
    num_instances = Column(Integer, nullable=True)  # Total number of detection instances
    num_classes = Column(Integer, default=10)  # Number of classes
    
    # Results
    result_path = Column(String(500), nullable=True)
    model_path = Column(String(500), nullable=True)
    visualization_path = Column(String(500), nullable=True)
    
    # Metrics
    final_loss = Column(Float, nullable=True)
    final_accuracy = Column(Float, nullable=True)
    training_time = Column(Float, nullable=True)  # seconds
    
    # Error information
    error_message = Column(Text, nullable=True)
    error_traceback = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    dataset = relationship("Dataset", backref="training_tasks")
    
    def __repr__(self):
        return f"<TrainingTask(id={self.id}, task_id='{self.task_id}', status='{self.status}')>"