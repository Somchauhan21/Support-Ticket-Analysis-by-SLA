"""
Configuration management for SLA Breach Prediction System
Loads from environment variables with sensible defaults
"""

import os
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings from environment variables"""
    
    # Database
    database_url: str = os.getenv(
        "DATABASE_URL",
        "sqlite:///./sla_system.db"
    )
    
    # Model storage
    model_dir: str = os.getenv("MODEL_DIR", "models")
    model_name: str = "sla_breach_model"
    
    # Data paths
    data_dir: str = os.getenv("DATA_DIR", "data")
    customers_file: str = os.getenv("CUSTOMERS_FILE", "data/customers.csv")
    tickets_file: str = os.getenv("TICKETS_FILE", "data/tickets.csv")
    sla_policy_file: str = os.getenv("SLA_POLICY_FILE", "data/sla_policy.json")
    
    # ML Configuration
    test_size: float = 0.2
    random_state: int = 42
    n_estimators: int = 100
    max_depth: int = 20
    min_samples_split: int = 5
    
    # Valid values for enums
    valid_priorities: list[str] = ["low", "medium", "high", "critical"]
    valid_categories: list[str] = [
        "billing", "technical", "account", "feature_request",
        "complaint", "general", "performance", "integration"
    ]
    valid_plans: list[str] = ["basic", "standard", "premium", "enterprise"]
    valid_regions: list[str] = [
        "north_america", "europe", "asia_pacific", "latin_america", "middle_east_africa"
    ]
    
    # SLA default (in hours)
    default_sla_hours: int = 24
    
    # Logging
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    
    class Config:
        env_file = ".env"
        case_sensitive = False


# Global settings instance
settings = Settings()

# Ensure required directories exist
Path(settings.model_dir).mkdir(exist_ok=True)
Path(settings.data_dir).mkdir(exist_ok=True)
