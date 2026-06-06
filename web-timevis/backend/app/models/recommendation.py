"""
Recommendation and feedback model definitions for DeepDebugger integration
"""
from sqlalchemy import Column, Integer, String, DateTime, JSON, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.core.database import Base


class FeedbackRecord(Base):
    """User feedback record for sample recommendations"""
    __tablename__ = "feedback_records"
    
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String(36), ForeignKey("training_tasks.task_id"), nullable=False, index=True)
    epoch = Column(Integer, nullable=False, index=True)
    sample_index = Column(Integer, nullable=False)
    feedback_type = Column(String(20), nullable=False)  # "accept" | "reject"
    session_id = Column(String(36), nullable=True, index=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    task = relationship("TrainingTask", backref="feedbacks")
    
    def __repr__(self):
        return f"<FeedbackRecord(id={self.id}, task_id='{self.task_id}', sample={self.sample_index}, type='{self.feedback_type}')>"


class RecommendationSession(Base):
    """Recommendation session for tracking recommendation requests"""
    __tablename__ = "recommendation_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(36), unique=True, nullable=False, index=True)
    task_id = Column(String(36), ForeignKey("training_tasks.task_id"), nullable=False, index=True)
    epoch = Column(Integer, nullable=False)
    strategy = Column(String(50), nullable=False)  # "interest_potential" | "random" | "uncertainty"
    budget = Column(Integer, nullable=False)
    
    # Recommendation results
    suggested_indices = Column(JSON, nullable=False)  # List[int]
    scores = Column(JSON, nullable=False)  # List[float]
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    task = relationship("TrainingTask", backref="recommendation_sessions")
    
    def __repr__(self):
        return f"<RecommendationSession(id={self.id}, session_id='{self.session_id}', strategy='{self.strategy}')>"
