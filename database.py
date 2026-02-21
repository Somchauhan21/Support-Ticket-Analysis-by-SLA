"""
Database connection and session management
SQLAlchemy ORM setup with SQLite backend
"""

import logging
from sqlalchemy import create_engine, event, Index
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from config import settings
from models import Base

logger = logging.getLogger(__name__)

# Create engine
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {},
    poolclass=StaticPool if "sqlite" in settings.database_url else None,
    echo=False
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Session:
    """
    Dependency injection for database session
    Usage in FastAPI routes: def route(db: Session = Depends(get_db))
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """
    Initialize database schema and create indices
    Called on application startup
    """
    logger.info("Initializing database schema...")
    
    # Create all tables
    Base.metadata.create_all(bind=engine)
    
    # Create indices for query performance
    try:
        # Ticket indices
        Index('idx_ticket_created_at', 'created_at').create(engine, if_exists=False)
        Index('idx_ticket_customer_id', 'customer_id').create(engine, if_exists=False)
        Index('idx_ticket_priority', 'priority').create(engine, if_exists=False)
        Index('idx_ticket_category', 'category').create(engine, if_exists=False)
        Index('idx_ticket_is_breach', 'is_sla_breach').create(engine, if_exists=False)
        
        # Customer indices
        Index('idx_customer_tier', 'tier').create(engine, if_exists=False)
        Index('idx_customer_region', 'region').create(engine, if_exists=False)
        
        logger.info("✓ Indices created successfully")
    except Exception as e:
        logger.warning(f"Indices might already exist or creation failed: {e}")
    
    logger.info("✓ Database schema initialized")


def reset_db():
    """
    Drop all tables and recreate schema
    WARNING: Destructive operation - use only for development/testing
    """
    logger.warning("⚠ RESETTING DATABASE - THIS IS DESTRUCTIVE")
    Base.metadata.drop_all(bind=engine)
    init_db()
    logger.info("✓ Database reset complete")
