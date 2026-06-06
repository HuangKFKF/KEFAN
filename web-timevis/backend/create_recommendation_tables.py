"""
Script to create recommendation tables in the database
"""
import sys
import os

# Add the current directory to the path
sys.path.insert(0, os.path.dirname(__file__))

from app.core.database import engine, Base
from app.models.recommendation import FeedbackRecord, RecommendationSession
from app.models.training_task import TrainingTask

def create_tables():
    """Create recommendation tables"""
    print("Creating recommendation tables...")
    
    # Create tables
    Base.metadata.create_all(bind=engine, tables=[
        FeedbackRecord.__table__,
        RecommendationSession.__table__
    ])
    
    print("✓ Tables created successfully!")
    print("  - feedback_records")
    print("  - recommendation_sessions")

if __name__ == "__main__":
    create_tables()
