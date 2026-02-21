"""
SQLAlchemy ORM models for database schema.
"""

from sqlalchemy import Column, String, Integer, Float, DateTime, Boolean, Index
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()


class Ticket(Base):
    """Ticket table with proper indexing for analytics queries."""
    __tablename__ = "tickets"

    ticket_id = Column(String(50), primary_key=True)
    customer_id = Column(String(50), nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, index=True)
    category = Column(String(50), nullable=False, index=True)
    channel = Column(String(50))
    priority = Column(String(20), nullable=False, index=True)
    first_response_time_hours = Column(Float)
    resolution_time_hours = Column(Float)
    is_open = Column(Integer, default=0)
    breached_sla = Column(Integer, default=0, index=True)
    summary = Column(String(500))

    # Composite index for common analytics queries
    __table_args__ = (
        Index("idx_created_category", "created_at", "category"),
        Index("idx_created_priority", "created_at", "priority"),
    )


class Customer(Base):
    """Customer metadata table."""
    __tablename__ = "customers"

    customer_id = Column(String(50), primary_key=True, index=True)
    region = Column(String(50), nullable=False)
    plan = Column(String(50), nullable=False)
    tenure_months = Column(Integer)
    employees = Column(Integer)


class ModelArtifact(Base):
    """Store ML model metadata and training info."""
    __tablename__ = "model_artifacts"

    id = Column(Integer, primary_key=True)
    model_path = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    auc_score = Column(Float)
    f1_score = Column(Float)
    accuracy_score = Column(Float)
    samples_trained_on = Column(Integer)
    tn = Column(Integer)
    fp = Column(Integer)
    fn = Column(Integer)
    tp = Column(Integer)
