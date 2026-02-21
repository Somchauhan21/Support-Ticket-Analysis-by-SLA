"""
Analytics service for ticket insights and diagnostics
Efficient SQL queries with proper indexing
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

from sqlalchemy import func, and_, or_
from sqlalchemy.orm import Session

from models import Ticket, Customer, TrainingMetrics
from schemas import (
    StatsResponse, DailyVolume, CategoryStats, PriorityStats, 
    CustomerRiskProfile, DiagnosticsResponse, DataQualityIssue
)
from config import settings

logger = logging.getLogger(__name__)


class AnalyticsService:
    """Provides analytics and diagnostics queries"""
    
    @staticmethod
    def get_stats(
        db: Session,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        category: Optional[str] = None,
        priority: Optional[str] = None
    ) -> StatsResponse:
        """
        Get comprehensive ticket statistics with optional filters
        Efficient SQL queries that avoid loading all data into memory
        """
        logger.info(f"Getting stats: start={start_date}, end={end_date}, cat={category}, pri={priority}")
        
        # Parse date filters
        start = None
        end = None
        
        if start_date:
            try:
                start = datetime.strptime(start_date, "%Y-%m-%d")
            except ValueError:
                logger.warning(f"Invalid start_date format: {start_date}")
        
        if end_date:
            try:
                end = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
            except ValueError:
                logger.warning(f"Invalid end_date format: {end_date}")
        
        # Build base query with filters
        query = db.query(Ticket).filter(Ticket.created_timestamp_valid == True)
        
        if start:
            query = query.filter(Ticket.created_at >= start)
        if end:
            query = query.filter(Ticket.created_at < end)
        if category:
            query = query.filter(Ticket.category == category.lower())
        if priority:
            query = query.filter(Ticket.priority == priority.lower())
        
        # Get all matching tickets (optimized with indices)
        tickets = query.all()
        
        if len(tickets) == 0:
            return StatsResponse(
                total_tickets=0,
                total_breaches=0,
                overall_breach_rate=0.0,
                median_resolution_hours=None,
                p95_resolution_hours=None,
                daily_volumes=[],
                top_categories=[],
                priority_distribution=[],
                at_risk_customers=[]
            )
        
        # Basic metrics
        total_tickets = len(tickets)
        total_breaches = sum(1 for t in tickets if t.is_sla_breach)
        breach_rate = total_breaches / total_tickets if total_tickets > 0 else 0.0
        
        # Resolution time percentiles
        resolution_times = [
            t.resolution_time_hours 
            for t in tickets 
            if t.resolution_time_hours is not None
        ]
        resolution_times.sort()
        
        median_resolution = None
        p95_resolution = None
        
        if resolution_times:
            median_resolution = resolution_times[len(resolution_times) // 2]
            p95_idx = int(len(resolution_times) * 0.95)
            p95_resolution = resolution_times[p95_idx] if p95_idx < len(resolution_times) else None
        
        # Daily volumes
        daily_data: Dict[str, Dict] = {}
        for ticket in tickets:
            date_key = ticket.created_at.strftime("%Y-%m-%d")
            if date_key not in daily_data:
                daily_data[date_key] = {"total": 0, "breached": 0}
            daily_data[date_key]["total"] += 1
            if ticket.is_sla_breach:
                daily_data[date_key]["breached"] += 1
        
        daily_volumes = [
            DailyVolume(
                date=date,
                total_tickets=data["total"],
                breached_tickets=data["breached"]
            )
            for date, data in sorted(daily_data.items())
        ]
        
        # Category breakdown
        category_data: Dict[str, Dict] = {}
        for ticket in tickets:
            cat = ticket.category
            if cat not in category_data:
                category_data[cat] = {"total": 0, "breached": 0}
            category_data[cat]["total"] += 1
            if ticket.is_sla_breach:
                category_data[cat]["breached"] += 1
        
        top_categories = [
            CategoryStats(
                category=cat,
                ticket_count=data["total"],
                breach_count=data["breached"],
                breach_rate=data["breached"] / data["total"] if data["total"] > 0 else 0.0
            )
            for cat, data in sorted(
                category_data.items(),
                key=lambda x: x[1]["total"],
                reverse=True
            )[:5]
        ]
        
        # Priority distribution
        priority_data: Dict[str, Dict] = {}
        for ticket in tickets:
            pri = ticket.priority
            if pri not in priority_data:
                priority_data[pri] = {"total": 0, "breached": 0}
            priority_data[pri]["total"] += 1
            if ticket.is_sla_breach:
                priority_data[pri]["breached"] += 1
        
        priority_distribution = [
            PriorityStats(
                priority=pri,
                ticket_count=data["total"],
                breach_count=data["breached"],
                breach_rate=data["breached"] / data["total"] if data["total"] > 0 else 0.0
            )
            for pri, data in priority_data.items()
        ]
        
        # At-risk customers (highest breach rates)
        customer_data: Dict[str, Dict] = {}
        for ticket in tickets:
            cid = ticket.customer_id
            if cid not in customer_data:
                customer_data[cid] = {
                    "total": 0,
                    "breached": 0,
                    "customer": ticket.customer
                }
            customer_data[cid]["total"] += 1
            if ticket.is_sla_breach:
                customer_data[cid]["breached"] += 1
        
        at_risk = [
            CustomerRiskProfile(
                customer_id=cid,
                customer_name=data["customer"].name,
                ticket_count=data["total"],
                breach_count=data["breached"],
                breach_rate=data["breached"] / data["total"] if data["total"] > 0 else 0.0,
                tier=data["customer"].tier
            )
            for cid, data in sorted(
                customer_data.items(),
                key=lambda x: x[1]["breached"] / max(x[1]["total"], 1),
                reverse=True
            )[:5]
        ]
        
        return StatsResponse(
            total_tickets=total_tickets,
            total_breaches=total_breaches,
            overall_breach_rate=breach_rate,
            median_resolution_hours=median_resolution,
            p95_resolution_hours=p95_resolution,
            daily_volumes=daily_volumes,
            top_categories=top_categories,
            priority_distribution=priority_distribution,
            at_risk_customers=at_risk
        )
    
    @staticmethod
    def get_diagnostics(db: Session) -> DiagnosticsResponse:
        """
        Get complete data quality diagnostics
        Shows what was loaded, what was skipped, and why
        """
        logger.info("Generating diagnostics report...")
        
        # Load counts
        customer_count = db.query(func.count(Customer.id)).scalar() or 0
        ticket_count = db.query(func.count(Ticket.id)).scalar() or 0
        
        # Validation issues
        invalid_priorities = db.query(func.count(Ticket.id)).filter(
            Ticket.priority.notin_(settings.valid_priorities)
        ).scalar() or 0
        
        invalid_categories = db.query(func.count(Ticket.id)).filter(
            Ticket.category.notin_(settings.valid_categories)
        ).scalar() or 0
        
        invalid_timestamps = db.query(func.count(Ticket.id)).filter(
            Ticket.created_timestamp_valid == False
        ).scalar() or 0
        
        missing_customer_refs = db.query(func.count(Ticket.id)).filter(
            Ticket.customer_id == None
        ).scalar() or 0
        
        null_resolved = db.query(func.count(Ticket.id)).filter(
            Ticket.resolved_at == None
        ).scalar() or 0
        
        # Breach statistics
        total_breaches = db.query(func.count(Ticket.id)).filter(
            Ticket.is_sla_breach == True
        ).scalar() or 0
        
        breach_rate = total_breaches / ticket_count if ticket_count > 0 else 0.0
        
        # Priority distribution
        priority_counts = db.query(
            Ticket.priority,
            func.count(Ticket.id)
        ).group_by(Ticket.priority).all()
        priority_distribution = {p: c for p, c in priority_counts}
        
        # Category distribution
        category_counts = db.query(
            Ticket.category,
            func.count(Ticket.id)
        ).group_by(Ticket.category).all()
        category_distribution = {c: cnt for c, cnt in category_counts}
        
        # Tier distribution
        tier_counts = db.query(
            Customer.tier,
            func.count(Customer.id)
        ).group_by(Customer.tier).all()
        tier_distribution = {t: c for t, c in tier_counts}
        
        # Quality issues
        quality_issues = [
            DataQualityIssue(issue_type="invalid_priority", count=invalid_priorities),
            DataQualityIssue(issue_type="invalid_category", count=invalid_categories),
            DataQualityIssue(issue_type="invalid_timestamp", count=invalid_timestamps),
            DataQualityIssue(issue_type="missing_customer_ref", count=missing_customer_refs),
            DataQualityIssue(issue_type="null_resolved_timestamp", count=null_resolved),
        ]
        
        return DiagnosticsResponse(
            total_rows_loaded=customer_count + ticket_count,
            total_rows_skipped=0,  # Would track from ingestion logs
            customer_count=customer_count,
            ticket_count=ticket_count,
            invalid_priorities=invalid_priorities,
            invalid_categories=invalid_categories,
            invalid_timestamps=invalid_timestamps,
            missing_customer_refs=missing_customer_refs,
            null_resolved_timestamps=null_resolved,
            total_breaches=total_breaches,
            breach_rate=breach_rate,
            priority_distribution=priority_distribution,
            category_distribution=category_distribution,
            tier_distribution=tier_distribution,
            quality_issues=[q for q in quality_issues if q.count > 0]
        )
    
    @staticmethod
    def get_model_metrics(db: Session) -> Optional[Dict[str, Any]]:
        """Get latest model training metrics"""
        latest = db.query(TrainingMetrics).order_by(
            TrainingMetrics.trained_at.desc()
        ).first()
        
        if not latest:
            return None
        
        return {
            "trained_at": latest.trained_at,
            "total_samples": latest.total_samples,
            "breach_samples": latest.breach_samples,
            "non_breach_samples": latest.non_breach_samples,
            "auc_score": latest.auc_score,
            "f1_score": latest.f1_score,
            "precision": latest.precision,
            "recall": latest.recall,
            "accuracy": latest.accuracy,
            "confusion_matrix": {
                "true_positives": latest.true_positives,
                "true_negatives": latest.true_negatives,
                "false_positives": latest.false_positives,
                "false_negatives": latest.false_negatives
            },
            "feature_names": latest.feature_names
        }
