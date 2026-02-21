"""
SLA Breach Prediction System - Main FastAPI Application
Production-quality backend for ticket analytics and ML predictions
"""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from config import Settings
from database import engine, get_db, init_db
from routes import router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

settings = Settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup/shutdown events
    """
    # Startup
    logger.info("Starting up SLA Breach Prediction System")
    init_db()
    
    # Verify database connection
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("✓ Database connection verified")
    except Exception as e:
        logger.error(f"✗ Database connection failed: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down SLA Breach Prediction System")
    engine.dispose()


app = FastAPI(
    title="SLA Breach Prediction API",
    description="Production-quality ML system for predicting support ticket SLA breaches",
    version="1.0.0",
    lifespan=lifespan
)

# CORS configuration for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure restrictively in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include all routes
app.include_router(router, prefix="/api")


@app.get("/health")
def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "SLA Breach Prediction System",
        "version": "1.0.0"
    }


@app.get("/")
def root():
    """Root endpoint - API documentation"""
    return {
        "message": "SLA Breach Prediction API",
        "docs": "/docs",
        "health": "/health",
        "api": "/api"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info",
        reload=True
    )
