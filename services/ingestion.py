"""
Data ingestion service with validation and error handling
Loads CSV files, validates data, and handles dirty data gracefully
"""

import csv
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Tuple

import pandas as pd
from sqlalchemy.orm import Session

from config import settings
from models import Customer, Ticket

logger = logging.getLogger(__name__)


class ValidationResult:
    """Tracks validation results"""
    def __init__(self):
        self.valid_rows: List[Dict] = []
        self.invalid_rows: List[Tuple[int, str, Exception]] = []
        self.issues: Dict[str, int] = {}
        self.total_rows_processed: int = 0


class DataIngestor:
    """Handles safe data ingestion with comprehensive validation"""
    
    def __init__(self, db: Session):
        self.db = db
        self.sla_policy = self._load_sla_policy()
    
    def _load_sla_policy(self) -> Dict[str, int]:
        """
        Load SLA policy from JSON file
        Returns: Dict mapping priority/category -> SLA hours
        """
        try:
            policy_path = Path(settings.sla_policy_file)
            if policy_path.exists():
                with open(policy_path, 'r') as f:
                    return json.load(f)
            logger.warning(f"SLA policy file not found: {policy_path}")
            return {"default": settings.default_sla_hours}
        except Exception as e:
            logger.error(f"Failed to load SLA policy: {e}")
            return {"default": settings.default_sla_hours}
    
    def get_sla_threshold(self, priority: str, category: str) -> int:
        """
        Get SLA threshold in hours for given priority/category
        Implements graceful fallback to defaults
        """
        # Try priority-specific
        if priority in self.sla_policy:
            return self.sla_policy[priority]
        
        # Try category-specific
        if category in self.sla_policy:
            return self.sla_policy[category]
        
        # Fallback to default
        return self.sla_policy.get("default", settings.default_sla_hours)
    
    def ingest_customers(self, csv_path: str) -> Dict[str, Any]:
        """
        Load and validate customer CSV
        Returns: Stats dictionary with loaded/skipped counts
        """
        logger.info(f"Starting customer ingestion from {csv_path}")
        
        result = ValidationResult()
        
        try:
            df = pd.read_csv(csv_path)
            result.total_rows_processed = len(df)
            
            for idx, row in df.iterrows():
                try:
                    # Validate required fields
                    customer_id = str(row.get('customer_id', '')).strip()
                    name = str(row.get('name', '')).strip()
                    tier = str(row.get('tier', '')).strip().lower()
                    region = str(row.get('region', '')).strip().lower()
                    
                    # Validation checks
                    errors = []
                    
                    if not customer_id or len(customer_id) == 0:
                        errors.append("missing_customer_id")
                    
                    if not name or len(name) == 0:
                        errors.append("missing_name")
                    
                    if tier not in settings.valid_plans:
                        errors.append(f"invalid_tier: {tier}")
                        result.issues.setdefault("invalid_tier", 0)
                        result.issues["invalid_tier"] += 1
                    
                    if region not in settings.valid_regions:
                        errors.append(f"invalid_region: {region}")
                        result.issues.setdefault("invalid_region", 0)
                        result.issues["invalid_region"] += 1
                    
                    if errors:
                        raise ValueError(", ".join(errors))
                    
                    # Create customer record
                    customer = Customer(
                        customer_id=customer_id,
                        name=name,
                        tier=tier,
                        region=region
                    )
                    self.db.merge(customer)
                    result.valid_rows.append(row.to_dict())
                    
                except Exception as e:
                    result.invalid_rows.append((idx + 2, str(row.values), e))  # +2 for header + 0-index
                    result.issues.setdefault("validation_error", 0)
                    result.issues["validation_error"] += 1
                    logger.debug(f"Skipped customer row {idx + 2}: {e}")
            
            # Commit all valid customers
            self.db.commit()
            logger.info(f"✓ Loaded {len(result.valid_rows)} customers, skipped {len(result.invalid_rows)}")
            
            return {
                "loaded": len(result.valid_rows),
                "skipped": len(result.invalid_rows),
                "total": result.total_rows_processed,
                "issues": result.issues
            }
        
        except Exception as e:
            logger.error(f"✗ Customer ingestion failed: {e}")
            self.db.rollback()
            return {
                "loaded": 0,
                "skipped": result.total_rows_processed,
                "total": result.total_rows_processed,
                "error": str(e)
            }
    
    def ingest_tickets(self, csv_path: str) -> Dict[str, Any]:
        """
        Load and validate ticket CSV with SLA calculation
        Returns: Stats dictionary with loaded/skipped counts and validation details
        """
        logger.info(f"Starting ticket ingestion from {csv_path}")
        
        result = ValidationResult()
        
        try:
            df = pd.read_csv(csv_path)
            result.total_rows_processed = len(df)
            
            result.issues = {
                "total_rows_processed": result.total_rows_processed,
                "rows_valid": 0,
                "rows_skipped": 0,
                "issues": {
                    "invalid_priority": 0,
                    "invalid_category": 0,
                    "invalid_timestamp": 0,
                    "missing_customer": 0,
                    "missing_required_field": 0
                }
            }
            
            for idx, row in df.iterrows():
                try:
                    # Extract and validate fields
                    ticket_id = str(row.get('ticket_id', '')).strip()
                    customer_id = str(row.get('customer_id', '')).strip()
                    priority = str(row.get('priority', '')).strip().lower()
                    category = str(row.get('category', '')).strip().lower()
                    
                    # Parse timestamps
                    created_at = None
                    resolved_at = None
                    
                    if pd.notna(row.get('created_at')):
                        try:
                            created_at = pd.to_datetime(row['created_at'])
                        except Exception:
                            result.issues["issues"]["invalid_timestamp"] += 1
                            raise ValueError(f"Invalid created_at: {row.get('created_at')}")
                    else:
                        result.issues["issues"]["invalid_timestamp"] += 1
                        raise ValueError("Missing created_at")
                    
                    if pd.notna(row.get('resolved_at')):
                        try:
                            resolved_at = pd.to_datetime(row['resolved_at'])
                        except Exception:
                            resolved_at = None  # Optional field
                    
                    # Validation checks
                    if not ticket_id or len(ticket_id) == 0:
                        result.issues["issues"]["missing_required_field"] += 1
                        raise ValueError("Missing ticket_id")
                    
                    if not customer_id or len(customer_id) == 0:
                        result.issues["issues"]["missing_customer"] += 1
                        raise ValueError("Missing customer_id")
                    
                    if priority not in settings.valid_priorities:
                        result.issues["issues"]["invalid_priority"] += 1
                        raise ValueError(f"Invalid priority: {priority}")
                    
                    if category not in settings.valid_categories:
                        result.issues["issues"]["invalid_category"] += 1
                        raise ValueError(f"Invalid category: {category}")
                    
                    # Check customer exists
                    customer = self.db.query(Customer).filter(
                        Customer.customer_id == customer_id
                    ).first()
                    if not customer:
                        result.issues["issues"]["missing_customer"] += 1
                        raise ValueError(f"Unknown customer_id: {customer_id}")
                    
                    # Calculate SLA breach
                    sla_threshold = self.get_sla_threshold(priority, category)
                    resolution_time_hours = None
                    is_sla_breach = False
                    
                    if resolved_at:
                        resolution_time_hours = (resolved_at - created_at).total_seconds() / 3600
                        is_sla_breach = resolution_time_hours > sla_threshold
                    
                    # Create ticket
                    ticket = Ticket(
                        ticket_id=ticket_id,
                        customer_id=customer_id,
                        priority=priority,
                        category=category,
                        created_at=created_at,
                        resolved_at=resolved_at,
                        resolution_time_hours=resolution_time_hours,
                        is_sla_breach=is_sla_breach,
                        sla_threshold_hours=sla_threshold,
                        created_timestamp_valid=True
                    )
                    self.db.merge(ticket)
                    result.valid_rows.append(row.to_dict())
                    result.issues["rows_valid"] += 1
                    
                except Exception as e:
                    result.invalid_rows.append((idx + 2, str(row.values), e))
                    result.issues["rows_skipped"] += 1
                    logger.debug(f"Skipped ticket row {idx + 2}: {e}")
            
            # Commit all valid tickets
            self.db.commit()
            logger.info(f"✓ Loaded {result.issues['rows_valid']} tickets, "
                       f"skipped {result.issues['rows_skipped']}")
            
            return {
                "loaded": result.issues["rows_valid"],
                "skipped": result.issues["rows_skipped"],
                "total": result.total_rows_processed,
                "errors": result.issues
            }
        
        except Exception as e:
            logger.error(f"✗ Ticket ingestion failed: {e}")
            self.db.rollback()
            return {
                "loaded": 0,
                "skipped": result.total_rows_processed,
                "total": result.total_rows_processed,
                "error": str(e)
            }
