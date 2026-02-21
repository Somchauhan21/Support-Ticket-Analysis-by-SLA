"""
FastAPI routes for SLA Breach Prediction System
Exposes clean APIs for data loading, analytics, and predictions
"""

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from schemas import (
    StatsRequest, StatsResponse, PredictionInput, PredictionOutput,
    TrainRequest, ModelMetrics, DiagnosticsResponse
)
from services.ingestion import DataIngestor
from services.analytics import AnalyticsService
from services.ml_service import get_model

logger = logging.getLogger(__name__)

router = APIRouter(tags=["API"])


# ============================================================================
# Data Ingestion Endpoints
# ============================================================================

@router.post("/data/load")
def load_data(db: Session = Depends(get_db)):
    """
    Load data from CSV files (customers and tickets)
    Validates data and handles dirty records gracefully
    """
    try:
        ingestor = DataIngestor(db)
        
        # Load customers
        customer_result = ingestor.ingest_customers("data/customers.csv")
        logger.info(f"Customers: {customer_result}")
        
        # Load tickets
        ticket_result = ingestor.ingest_tickets("data/tickets.csv")
        logger.info(f"Tickets: {ticket_result}")
        
        return {
            "status": "success",
            "customers": customer_result,
            "tickets": ticket_result
        }
    except Exception as e:
        logger.error(f"Data loading failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Data loading failed: {str(e)}"
        )


# ============================================================================
# Analytics Endpoints
# ============================================================================

@router.get("/stats/overview", response_model=StatsResponse)
def get_stats_overview(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    category: Optional[str] = None,
    priority: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Get comprehensive ticket analytics with optional filters
    
    Query Parameters:
    - start_date: YYYY-MM-DD format
    - end_date: YYYY-MM-DD format
    - category: Filter by ticket category
    - priority: Filter by priority (low, medium, high, critical)
    
    Returns: Statistics including breach rate, resolution times, distributions
    """
    try:
        return AnalyticsService.get_stats(
            db,
            start_date=start_date,
            end_date=end_date,
            category=category,
            priority=priority
        )
    except Exception as e:
        logger.error(f"Stats retrieval failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Stats retrieval failed: {str(e)}"
        )


@router.get("/diagnostics", response_model=DiagnosticsResponse)
def get_diagnostics(db: Session = Depends(get_db)):
    """
    Get complete data quality diagnostics
    Shows: row counts, validation issues, distributions, breach statistics
    """
    try:
        return AnalyticsService.get_diagnostics(db)
    except Exception as e:
        logger.error(f"Diagnostics retrieval failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Diagnostics retrieval failed: {str(e)}"
        )


# ============================================================================
# ML Model Endpoints
# ============================================================================

@router.post("/train")
def train_model(
    request: TrainRequest = None,
    db: Session = Depends(get_db)
):
    """
    Train the SLA breach prediction model
    
    Features used (creation-time only, NO LEAKAGE):
    - priority, category, customer_tier, customer_region
    - hour_of_day, day_of_week, is_weekend, customer_tenure_days
    
    Training on: all resolved tickets (tickets with resolved_at timestamp)
    """
    try:
        model = get_model()
        
        test_size = 0.2
        random_state = 42
        if request:
            test_size = request.test_size
            random_state = request.random_state
        
        metrics = model.train(db, test_size=test_size, random_state=random_state)
        
        if "error" in metrics:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=metrics["error"]
            )
        
        return {
            "status": "success",
            "metrics": metrics
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Model training failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Model training failed: {str(e)}"
        )


@router.get("/model/metrics")
def get_model_metrics(db: Session = Depends(get_db)):
    """
    Get latest model training metrics
    Returns: AUC, F1, Precision, Recall, Accuracy, Confusion Matrix
    """
    try:
        metrics = AnalyticsService.get_model_metrics(db)
        
        if metrics is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No trained model found. Train the model first with POST /api/train"
            )
        
        return metrics
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to retrieve model metrics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve metrics: {str(e)}"
        )


@router.post("/predict", response_model=PredictionOutput)
def predict_sla_breach(request: PredictionInput):
    """
    Predict if a ticket will breach SLA
    
    Input:
    - priority: low, medium, high, critical
    - category: billing, technical, account, etc.
    - customer_tier: basic, standard, premium, enterprise
    - customer_region: geographic region
    - created_at: ticket creation timestamp
    
    Output:
    - probability: 0.0-1.0 breach probability
    - prediction: BREACH or NO_BREACH
    - confidence: confidence level of prediction
    """
    try:
        model = get_model()
        
        if not model.is_trained:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Model not yet trained. Call POST /api/train first"
            )
        
        result = model.predict(
            priority=request.priority,
            category=request.category,
            customer_tier=request.customer_tier,
            customer_region=request.customer_region,
            created_at=request.created_at
        )
        
        if "error" in result:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result["error"]
            )
        
        return PredictionOutput(**result)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Prediction failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Prediction failed: {str(e)}"
        )


# ============================================================================
# Health & Status Endpoints
# ============================================================================

@router.get("/status")
def get_status(db: Session = Depends(get_db)):
    """Get application and model status"""
    try:
        model = get_model()
        metrics = AnalyticsService.get_model_metrics(db)
        
        return {
            "database_connected": True,
            "model_trained": model.is_trained,
            "data_loaded": AnalyticsService.get_diagnostics(db).ticket_count > 0,
            "last_training": metrics["trained_at"] if metrics else None,
            "message": "System ready" if model.is_trained else "Model not yet trained"
        }
    except Exception as e:
        logger.error(f"Status check failed: {e}")
        return {
            "database_connected": False,
            "model_trained": False,
            "data_loaded": False,
            "last_training": None,
            "message": f"Error: {str(e)}"
        }
