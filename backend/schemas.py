"""
Data validation schemas using Pydantic.
Ensures type safety and validation at API boundaries.
"""

from pydantic import BaseModel, Field, field_validator
from datetime import datetime
from typing import Optional, List


class TicketSchema(BaseModel):
    """Schema for support tickets with strict validation."""
    ticket_id: str
    customer_id: str
    created_at: datetime
    category: str
    channel: str
    priority: str
    first_response_time_hours: Optional[float] = None
    resolution_time_hours: Optional[float] = None
    is_open: int
    breached_sla: int
    summary: str

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v):
        """Ensure priority is one of valid values."""
        valid = {"low", "medium", "high", "urgent"}
        if v.lower() not in valid:
            raise ValueError(f"Invalid priority: {v}. Must be one of {valid}")
        return v.lower()

    @field_validator("first_response_time_hours", "resolution_time_hours")
    @classmethod
    def validate_hours(cls, v):
        """Ensure hours are non-negative if present."""
        if v is not None and v < 0:
            raise ValueError("Hours cannot be negative")
        return v


class CustomerSchema(BaseModel):
    """Schema for customer data."""
    customer_id: str
    region: str
    plan: str
    tenure_months: int
    employees: int

    @field_validator("plan")
    @classmethod
    def validate_plan(cls, v):
        """Ensure plan is one of valid values."""
        valid = {"free", "pro", "business", "enterprise"}
        if v.lower() not in valid:
            raise ValueError(f"Invalid plan: {v}. Must be one of {valid}")
        return v.lower()


class PredictionRequest(BaseModel):
    """Schema for SLA breach prediction requests."""
    priority: str
    category: str
    customer_tier: str  # Mapped from plan
    created_at: datetime
    customer_id: Optional[str] = None


class PredictionResponse(BaseModel):
    """Schema for prediction responses."""
    probability: float
    prediction: str  # "BREACH" or "NO_BREACH"
    confidence: float


class AnalyticsStatsResponse(BaseModel):
    """Schema for analytics statistics response."""
    total_tickets: int
    sla_breach_rate: float
    median_resolution_hours: float
    p95_resolution_hours: float
    daily_volume: List[dict]  # [{date, count}]
    top_categories: List[dict]  # [{category, count}]
    problem_customers: List[dict]  # [{customer_id, breach_rate}]


class DiagnosticsResponse(BaseModel):
    """Schema for diagnostics endpoint response."""
    total_rows_loaded: int
    invalid_rows_skipped: int
    missing_fields_count: int
    priority_distribution: dict
    null_timestamp_count: int
    tickets_with_missing_response_time: int
    tickets_with_missing_resolution_time: int


class ModelMetricsResponse(BaseModel):
    """Schema for ML model metrics."""
    auc_score: float
    f1_score: float
    accuracy_score: float
    confusion_matrix: dict  # {tn, fp, fn, tp}
    feature_importance: dict
    training_date: str
    samples_trained_on: int
