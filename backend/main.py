"""
FastAPI application entry point.
"""

import logging
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from backend.services.database import init_db
from backend.routes.api import router

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="SLA Breach Prediction API",
    description="Support ticket SLA analytics and ML prediction system",
    version="1.0.0",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routes
app.include_router(router, prefix="/api")


@app.on_event("startup")
async def startup_event():
    """Initialize database on startup."""
    logger.info("Initializing database...")
    init_db()
    logger.info("Database initialized")


@app.get("/")
async def root():
    """API info endpoint."""
    return {
        "name": "SLA Breach Prediction API",
        "version": "1.0.0",
        "endpoints": {
            "load": {
                "POST /api/load/tickets": "Load tickets from CSV",
                "POST /api/load/customers": "Load customers from CSV",
            },
            "analytics": {
                "GET /api/stats/overview": "Get ticket statistics and analytics",
                "GET /api/diagnostics": "Get data quality diagnostics",
            },
            "ml": {
                "POST /api/train": "Train SLA breach prediction model",
                "GET /api/model/metrics": "Get model performance metrics",
                "POST /api/predict": "Predict SLA breach for a ticket",
            },
        },
    }


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
