"""
Pydantic schemas for request/response validation
Ensures type safety and data validation across API boundaries
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator


# ============================================================================
# Customer Schemas
# ============================================================================

class CustomerBase(BaseModel):
    """Base customer schema"""
    customer_id: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=255)
    tier: str = Field(..., pattern="^(basic|standard|premium|enterprise)$")
    region: str


class CustomerCreate(CustomerBase):
    """Schema for creating a customer"""
    pass


class CustomerResponse(CustomerBase):
    """Schema for customer response"""
    id: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# ============================================================================
# Ticket Schemas
# ============================================================================

class TicketBase(BaseModel):
    """Base ticket schema"""
    ticket_id: str = Field(..., min_length=1, max_length=50)
    customer_id: str = Field(..., min_length=1, max_length=50)
    priority: str = Field(..., pattern="^(low|medium|high|critical)$")
    category: str
    created_at: datetime
    resolved_at: Optional[datetime] = None
    is_sla_breach: bool


class TicketCreate(TicketBase):
    """Schema for creating a ticket"""
    sla_threshold_hours: int = Field(default=24, ge=1)


class TicketResponse(TicketBase):
    """Schema for ticket response"""
    id: int
    resolution_time_hours: Optional[float] = None
    sla_threshold_hours: int
    data_quality_flags: Optional[str] = None
    created_timestamp_valid: bool
    
    class Config:
        from_attributes = True


# ============================================================================
# Analytics Schemas
# ============================================================================

class StatsRequest(BaseModel):
    """Request schema for analytics endpoint"""
    start_date: Optional[str] = Field(None, pattern="^\\d{4}-\\d{2}-\\d{2}$")
    end_date: Optional[str] = Field(None, pattern="^\\d{4}-\\d{2}-\\d{2}$")
    category: Optional[str] = None
    priority: Optional[str] = None


class CategoryStats(BaseModel):
    """Category statistics"""
    category: str
    ticket_count: int
    breach_count: int
    breach_rate: float


class PriorityStats(BaseModel):
    """Priority statistics"""
    priority: str
    ticket_count: int
    breach_count: int
    breach_rate: float


class DailyVolume(BaseModel):
    """Daily ticket volume"""
    date: str
    total_tickets: int
    breached_tickets: int


class CustomerRiskProfile(BaseModel):
    """Customer SLA breach risk"""
    customer_id: str
    customer_name: str
    ticket_count: int
    breach_count: int
    breach_rate: float
    tier: str


class StatsResponse(BaseModel):
    """Response schema for analytics endpoint"""
    total_tickets: int
    total_breaches: int
    overall_breach_rate: float
    median_resolution_hours: Optional[float]
    p95_resolution_hours: Optional[float]
    daily_volumes: List[DailyVolume]
    top_categories: List[CategoryStats]
    priority_distribution: List[PriorityStats]
    at_risk_customers: List[CustomerRiskProfile]


# ============================================================================
# ML/Prediction Schemas
# ============================================================================

class PredictionInput(BaseModel):
    """Input schema for SLA breach prediction"""
    priority: str = Field(..., pattern="^(low|medium|high|critical)$")
    category: str
    customer_tier: str = Field(..., pattern="^(basic|standard|premium|enterprise)$")
    customer_region: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    @field_validator('category')
    def validate_category(cls, v):
        valid = ["billing", "technical", "account", "feature_request", 
                "complaint", "general", "performance", "integration"]
        if v not in valid:
            raise ValueError(f"Invalid category: {v}")
        return v


class PredictionOutput(BaseModel):
    """Output schema for predictions"""
    probability: float = Field(..., ge=0.0, le=1.0)
    prediction: str = Field(..., pattern="^(BREACH|NO_BREACH)$")
    confidence: float = Field(..., ge=0.0, le=1.0)
    feature_importance: Optional[Dict[str, float]] = None


class TrainRequest(BaseModel):
    """Schema for model training request"""
    test_size: float = Field(default=0.2, ge=0.1, le=0.5)
    random_state: int = Field(default=42, ge=0)


class ConfusionMatrix(BaseModel):
    """Confusion matrix for model evaluation"""
    true_positives: int
    true_negatives: int
    false_positives: int
    false_negatives: int


class ModelMetrics(BaseModel):
    """ML model metrics"""
    trained_at: datetime
    total_samples: int
    breach_samples: int
    non_breach_samples: int
    auc_score: float = Field(..., ge=0.0, le=1.0)
    f1_score: float = Field(..., ge=0.0, le=1.0)
    precision: float = Field(..., ge=0.0, le=1.0)
    recall: float = Field(..., ge=0.0, le=1.0)
    accuracy: float = Field(..., ge=0.0, le=1.0)
    confusion_matrix: ConfusionMatrix
    feature_names: List[str]
    
    class Config:
        from_attributes = True


# ============================================================================
# Diagnostics Schemas
# ============================================================================

class DataQualityIssue(BaseModel):
    """Single data quality issue"""
    issue_type: str
    count: int


class DiagnosticsResponse(BaseModel):
    """Complete data quality diagnostics"""
    total_rows_loaded: int
    total_rows_skipped: int
    customer_count: int
    ticket_count: int
    
    # Data quality metrics
    invalid_priorities: int
    invalid_categories: int
    invalid_timestamps: int
    missing_customer_refs: int
    null_resolved_timestamps: int
    
    # Breach statistics
    total_breaches: int
    breach_rate: float
    
    # Distribution info
    priority_distribution: Dict[str, int]
    category_distribution: Dict[str, int]
    tier_distribution: Dict[str, int]
    
    # Validation details
    quality_issues: List[DataQualityIssue]


# ============================================================================
# Health & Status Schemas
# ============================================================================

class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    service: str
    version: str


class StatusResponse(BaseModel):
    """Application status"""
    database_connected: bool
    model_trained: bool
    data_loaded: bool
    last_training: Optional[datetime] = None
    message: str
