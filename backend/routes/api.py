"""
FastAPI routes for ticket analytics, ML model, and data loading.
"""

import logging
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from backend.services.database import get_db
from backend.services.data_loader import load_tickets_csv, load_customers_csv
from backend.services.analytics import AnalyticsService
from backend.services.ml import MLService
from backend.schemas import (
    PredictionRequest,
    PredictionResponse,
    AnalyticsStatsResponse,
    DiagnosticsResponse,
    ModelMetricsResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/load/tickets")
async def load_tickets(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Load tickets from CSV file."""
    try:
        # Save temp file
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name

        # Load data
        stats = load_tickets_csv(tmp_path, db)

        return {
            "status": "success",
            "total_rows": stats.total_rows,
            "valid_rows": stats.valid_rows,
            "invalid_rows": stats.invalid_rows,
            "priority_distribution": stats.priority_distribution,
            "null_timestamps": stats.null_timestamps,
            "null_response_times": stats.null_response_times,
            "null_resolution_times": stats.null_resolution_times,
        }
    except Exception as e:
        logger.error(f"Error loading tickets: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/load/customers")
async def load_customers(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Load customers from CSV file."""
    try:
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name

        total, valid, invalid = load_customers_csv(tmp_path, db)

        return {
            "status": "success",
            "total_rows": total,
            "valid_rows": valid,
            "invalid_rows": invalid,
        }
    except Exception as e:
        logger.error(f"Error loading customers: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/stats/overview", response_model=AnalyticsStatsResponse)
async def get_stats(
    start: str = None,
    end: str = None,
    category: str = None,
    priority: str = None,
    db: Session = Depends(get_db),
):
    """
    Get analytics overview with optional filters.
    
    Query params:
    - start: YYYY-MM-DD (optional)
    - end: YYYY-MM-DD (optional)
    - category: string (optional)
    - priority: low|medium|high|urgent (optional)
    """
    try:
        start_date = date.fromisoformat(start) if start else None
        end_date = date.fromisoformat(end) if end else None
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")

    stats = AnalyticsService.get_overview_stats(
        db, start_date, end_date, category, priority
    )
    return stats


@router.get("/diagnostics", response_model=DiagnosticsResponse)
async def get_diagnostics(db: Session = Depends(get_db)):
    """
    Get data quality diagnostics.
    
    Returns:
    - Total rows loaded
    - Invalid rows skipped
    - Missing fields count
    - Priority distribution
    - Null timestamp counts
    """
    diag = AnalyticsService.get_diagnostics(db)
    return diag


@router.post("/train")
async def train_model(db: Session = Depends(get_db)):
    """
    Train ML model for SLA breach prediction.
    
    CRITICAL: Only uses features available at ticket creation time:
    - priority, category, plan, region, tenure_months, channel
    
    NO data leakage: does not use resolution_time or any post-creation fields.
    """
    try:
        ml_service = MLService(db)
        metrics = ml_service.train()
        return {
            "status": "success",
            "metrics": metrics,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Training error: {str(e)}")
        raise HTTPException(status_code=500, detail="Training failed")


@router.get("/model/metrics", response_model=ModelMetricsResponse)
async def get_model_metrics(db: Session = Depends(get_db)):
    """
    Get latest model metrics and performance.
    
    Returns:
    - AUC score
    - F1 score
    - Accuracy
    - Confusion matrix
    - Training date
    """
    ml_service = MLService(db)
    metrics = ml_service.get_metrics()

    if not metrics:
        raise HTTPException(status_code=404, detail="Model not trained yet. Call /train first.")

    return metrics


@router.post("/predict", response_model=PredictionResponse)
async def predict_breach(
    request: PredictionRequest,
    db: Session = Depends(get_db),
):
    """
    Predict SLA breach for a ticket.
    
    Input:
    {
        "priority": "high",
        "category": "billing",
        "customer_tier": "gold",
        "created_at": "2024-01-01T10:00:00"
    }
    
    Output:
    {
        "probability": 0.82,
        "prediction": "BREACH",
        "confidence": 0.82
    }
    """
    try:
        logger.info(f"Prediction request: priority={request.priority}, category={request.category}, tier={request.customer_tier}")
        
        ml_service = MLService(db)
        probability, prediction = ml_service.predict({
            "priority": request.priority,
            "category": request.category,
            "customer_tier": request.customer_tier,
            "created_at": request.created_at,
        })

        logger.info(f"Prediction result: probability={probability}, prediction={prediction}")

        return PredictionResponse(
            probability=round(probability, 3),
            prediction=prediction,
            confidence=round(probability, 3),
        )
    except ValueError as e:
        logger.error(f"Prediction ValueError: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Prediction error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail="Prediction failed")


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"}
