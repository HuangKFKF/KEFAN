"""
Visualization model definitions
"""
from sqlalchemy import Column, Integer, String, DateTime, Text, JSON, Float, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base


class Visualization(Base):
    """Visualization model"""
    __tablename__ = "visualizations"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Associated training task
    training_task_id = Column(Integer, ForeignKey("training_tasks.id"), nullable=False)
    
    # Visualization metadata
    epoch = Column(Integer, nullable=False)
    visualization_type = Column(String(50), nullable=False)  # embedding, animation, metrics
    
    # Data paths
    data_path = Column(String(500), nullable=False)
    thumbnail_path = Column(String(500), nullable=True)
    
    # Visualization configuration
    config = Column(JSON, nullable=True)
    
    # Metrics for this epoch
    loss = Column(Float, nullable=True)
    accuracy = Column(Float, nullable=True)
    
    # Additional metadata
    extra_metadata = Column(JSON, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    training_task = relationship("TrainingTask", backref="visualizations")
    
    def __repr__(self):
        return f"<Visualization(id={self.id}, task_id={self.training_task_id}, epoch={self.epoch})>"


class VisualizationFrame(Base):
    """Individual frame in an animation visualization"""
    __tablename__ = "visualization_frames"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Associated visualization
    visualization_id = Column(Integer, ForeignKey("visualizations.id"), nullable=False)
    
    # Frame data
    frame_number = Column(Integer, nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False)
    
    # Embedding data (stored as JSON)
    embedding_data = Column(JSON, nullable=False)
    labels = Column(JSON, nullable=True)
    
    # Frame metadata
    extra_metadata = Column(JSON, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    visualization = relationship("Visualization", backref="frames")
    
    def __repr__(self):
        return f"<VisualizationFrame(id={self.id}, viz_id={self.visualization_id}, frame={self.frame_number})>"