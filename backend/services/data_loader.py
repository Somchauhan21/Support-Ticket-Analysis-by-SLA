"""
Data ingestion, validation, and ETL pipeline with comprehensive error handling.
"""

import csv
import logging
from datetime import datetime
from typing import Tuple, Dict, List
from sqlalchemy.orm import Session
from backend.models import Ticket, Customer
from backend.schemas import TicketSchema, CustomerSchema
from pydantic import ValidationError

logger = logging.getLogger(__name__)


class DataLoadingStats:
    """Track data loading statistics."""
    def __init__(self):
        self.total_rows = 0
        self.valid_rows = 0
        self.invalid_rows = 0
        self.missing_fields = 0
        self.priority_distribution = {}
        self.null_timestamps = 0
        self.null_response_times = 0
        self.null_resolution_times = 0
        self.errors: List[str] = []


def load_customers_csv(
    file_path: str, db: Session
) -> Tuple[int, int, int]:
    """
    Load and validate customer data from CSV.
    
    Returns: (total_rows, valid_rows, invalid_rows)
    """
    valid_count = 0
    invalid_count = 0

    with open(file_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row_num, row in enumerate(reader, start=2):  # Start at 2 (after header)
            try:
                # Validate with schema
                validated = CustomerSchema(**row)
                
                # Check if already exists (upsert)
                existing = db.query(Customer).filter_by(
                    customer_id=validated.customer_id
                ).first()
                
                if existing:
                    # Update existing
                    existing.region = validated.region
                    existing.plan = validated.plan
                    existing.tenure_months = validated.tenure_months
                    existing.employees = validated.employees
                else:
                    # Create new
                    customer = Customer(
                        customer_id=validated.customer_id,
                        region=validated.region,
                        plan=validated.plan,
                        tenure_months=validated.tenure_months,
                        employees=validated.employees,
                    )
                    db.add(customer)
                
                valid_count += 1
            
            except ValidationError as e:
                invalid_count += 1
                logger.warning(f"Row {row_num} - Customer validation failed: {str(e)[:100]}")
            except Exception as e:
                invalid_count += 1
                logger.warning(f"Row {row_num} - Unexpected error: {str(e)[:100]}")

    db.commit()
    return row_num, valid_count, invalid_count


def load_tickets_csv(
    file_path: str, db: Session
) -> Tuple[DataLoadingStats]:
    """
    Load and validate ticket data from CSV with comprehensive dirty data handling.
    
    Safety features:
    - Invalid priorities are logged and skipped
    - Missing timestamps are detected and skipped
    - Corrupt numeric values are handled gracefully
    - Invalid rows don't stop the entire process
    
    Returns: DataLoadingStats object with full diagnostics
    """
    stats = DataLoadingStats()

    with open(file_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row_num, row in enumerate(reader, start=2):  # Start at 2 (after header)
            stats.total_rows += 1
            try:
                # First pass: handle None/missing values
                if not row.get("created_at") or row.get("created_at").strip() == "":
                    stats.null_timestamps += 1
                    stats.invalid_rows += 1
                    logger.warning(f"Row {row_num} - Missing created_at timestamp")
                    continue

                # Try to parse datetime
                try:
                    created_at = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
                except ValueError:
                    stats.null_timestamps += 1
                    stats.invalid_rows += 1
                    logger.warning(f"Row {row_num} - Invalid datetime format: {row['created_at']}")
                    continue

                # Convert optional floats, handling empty strings
                first_response_time = None
                if row.get("first_response_time_hours", "").strip():
                    try:
                        first_response_time = float(row["first_response_time_hours"])
                    except ValueError:
                        logger.warning(f"Row {row_num} - Invalid first_response_time: {row['first_response_time_hours']}")

                resolution_time = None
                if row.get("resolution_time_hours", "").strip():
                    try:
                        resolution_time = float(row["resolution_time_hours"])
                    except ValueError:
                        logger.warning(f"Row {row_num} - Invalid resolution_time: {row['resolution_time_hours']}")

                if first_response_time is None:
                    stats.null_response_times += 1
                if resolution_time is None:
                    stats.null_resolution_times += 1

                # Validate priority
                priority = row.get("priority", "").strip().lower()
                if priority not in {"low", "medium", "high", "urgent"}:
                    stats.invalid_rows += 1
                    logger.warning(f"Row {row_num} - Invalid priority: {row.get('priority')}")
                    continue

                # Track priority distribution
                stats.priority_distribution[priority] = stats.priority_distribution.get(priority, 0) + 1

                # Validate with Pydantic
                validated = TicketSchema(
                    ticket_id=row["ticket_id"],
                    customer_id=row["customer_id"],
                    created_at=created_at,
                    category=row["category"],
                    channel=row["channel"],
                    priority=priority,
                    first_response_time_hours=first_response_time,
                    resolution_time_hours=resolution_time,
                    is_open=int(row.get("is_open", 0)),
                    breached_sla=int(row.get("breached_sla", 0)),
                    summary=row.get("summary", ""),
                )

                # Create ticket record
                ticket = Ticket(
                    ticket_id=validated.ticket_id,
                    customer_id=validated.customer_id,
                    created_at=validated.created_at,
                    category=validated.category,
                    channel=validated.channel,
                    priority=validated.priority,
                    first_response_time_hours=validated.first_response_time_hours,
                    resolution_time_hours=validated.resolution_time_hours,
                    is_open=validated.is_open,
                    breached_sla=validated.breached_sla,
                    summary=validated.summary,
                )
                db.add(ticket)
                stats.valid_rows += 1

            except ValidationError as e:
                stats.invalid_rows += 1
                logger.warning(f"Row {row_num} - Validation error: {str(e)[:100]}")
            except Exception as e:
                stats.invalid_rows += 1
                logger.warning(f"Row {row_num} - Unexpected error: {str(e)[:100]}")

    db.commit()
    return stats
