"""
SQLAlchemy ORM models for SLA Breach Prediction System
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Float, JSON, ForeignKey, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class Customer(Base):
    """
    Customer dimension table
    """
    __tablename__ = "customers"
    
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String(50), unique=True, index=True, nullable=False)
    name = Column(String(255), nullable=False)
    tier = Column(String(50), nullable=False)  # basic, standard, premium, enterprise
    region = Column(String(50), nullable=False)  # geographic region
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    tickets = relationship("Ticket", back_populates="customer")
    
    def __repr__(self):
        return f"<Customer {self.customer_id}>"


class Ticket(Base):
    """
    Support ticket fact table
    """
    __tablename__ = "tickets"
    
    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(String(50), unique=True, index=True, nullable=False)
    customer_id = Column(String(50), ForeignKey("customers.customer_id"), nullable=False)
    priority = Column(String(50), nullable=False)  # low, medium, high, critical
    category = Column(String(50), nullable=False)  # technical, billing, etc.
    created_at = Column(DateTime, index=True, nullable=False)
    resolved_at = Column(DateTime, nullable=True)
    
    # Derived fields for analytics
    resolution_time_hours = Column(Float, nullable=True)  # Calculated after resolved_at
    is_sla_breach = Column(Boolean, nullable=False, index=True)
    sla_threshold_hours = Column(Integer, nullable=False)  # The SLA limit that applies
    
    # Data quality tracking
    data_quality_flags = Column(String(500), nullable=True)  # comma-separated issues
    created_timestamp_valid = Column(Boolean, default=True)
    
    # Relationships
    customer = relationship("Customer", back_populates="tickets")
    
    def __repr__(self):
        return f"<Ticket {self.ticket_id} ({self.priority})>"


class TrainingMetrics(Base):
    """
    ML model training metrics and metadata
    """
    __tablename__ = "training_metrics"
    
    id = Column(Integer, primary_key=True, index=True)
    trained_at = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)
    
    # Training data info
    total_samples = Column(Integer, nullable=False)
    breach_samples = Column(Integer, nullable=False)
    non_breach_samples = Column(Integer, nullable=False)
    
    # Model performance
    auc_score = Column(Float, nullable=False)
    f1_score = Column(Float, nullable=False)
    precision = Column(Float, nullable=False)
    recall = Column(Float, nullable=False)
    accuracy = Column(Float, nullable=False)
    
    # Confusion matrix
    true_positives = Column(Integer, nullable=False)
    true_negatives = Column(Integer, nullable=False)
    false_positives = Column(Integer, nullable=False)
    false_negatives = Column(Integer, nullable=False)
    
    # Model info
    model_version = Column(String(50), nullable=False, default="1.0.0")
    model_path = Column(String(500), nullable=False)  # Where the model is stored
    feature_names = Column(JSON, nullable=False)  # List of feature names used
    hyperparameters = Column(JSON, nullable=False)  # Model hyperparameters
    
    def __repr__(self):
        return f"<TrainingMetrics AUC={self.auc_score:.3f} F1={self.f1_score:.3f}>"
