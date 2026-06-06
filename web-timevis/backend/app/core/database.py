"""
Database configuration and connection management
"""
from sqlalchemy import create_engine, MetaData
from sqlalchemy.orm import sessionmaker, DeclarativeBase
import logging
import os

from app.core.config import settings

logger = logging.getLogger(__name__)

# For local development, use SQLite
if settings.DATABASE_URL.startswith("postgresql://"):
    # Use SQLite for local development
    DATABASE_URL = "sqlite:///./timevis_dev.db"
    connect_args = {"check_same_thread": False}
else:
    DATABASE_URL = settings.DATABASE_URL
    connect_args = {}

# Create synchronous engine for simplicity in development
engine = create_engine(
    DATABASE_URL,
    echo=settings.DEBUG,
    connect_args=connect_args
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Database metadata
metadata = MetaData()


class Base(DeclarativeBase):
    """Base class for all database models"""
    metadata = metadata


def init_db():
    """Initialize database tables"""
    try:
        # Import all models to ensure they are registered
        from app.models import dataset, training_task, visualization, recommendation
        
        # Create all tables
        Base.metadata.create_all(bind=engine)
        
        logger.info("Database tables created successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise


def get_db():
    """Dependency to get database session"""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def close_db():
    """Close database connections"""
    logger.info("Database connections closed")