"""
Data loading script for SLA Breach Prediction System
Loads CSV files into database with comprehensive error handling
"""

import sys
import logging
from pathlib import Path

from sqlalchemy.orm import Session

from config import settings
from database import SessionLocal, init_db
from services.ingestion import DataIngestor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('data_loading.log')
    ]
)
logger = logging.getLogger(__name__)


def main():
    """Load data from CSV files into database"""
    logger.info("=" * 80)
    logger.info("SLA Breach Prediction System - Data Loading")
    logger.info("=" * 80)
    
    try:
        # Initialize database
        logger.info("Initializing database...")
        init_db()
        logger.info("✓ Database initialized")
        
        # Get database session
        db: Session = SessionLocal()
        
        try:
            # Create ingestor
            ingestor = DataIngestor(db)
            
            # Load customers
            customers_path = Path(settings.customers_file)
            if customers_path.exists():
                logger.info(f"\nLoading customers from {customers_path}")
                customer_stats = ingestor.ingest_customers(str(customers_path))
                logger.info(f"Customers: loaded={customer_stats['loaded']}, "
                           f"skipped={customer_stats['skipped']}")
                if customer_stats.get('issues'):
                    logger.info(f"  Issues: {customer_stats['issues']}")
            else:
                logger.warning(f"Customers file not found: {customers_path}")
            
            # Load tickets
            tickets_path = Path(settings.tickets_file)
            if tickets_path.exists():
                logger.info(f"\nLoading tickets from {tickets_path}")
                ticket_stats = ingestor.ingest_tickets(str(tickets_path))
                
                logger.info(f"Tickets: loaded={ticket_stats['loaded']}, "
                           f"skipped={ticket_stats['skipped']}")
                
                # Log validation details
                if ticket_stats.get('errors'):
                    errors = ticket_stats['errors']
                    logger.info(f"\nValidation Summary:")
                    logger.info(f"  Total rows: {errors['total_rows_processed']}")
                    logger.info(f"  Valid: {errors['rows_valid']}")
                    logger.info(f"  Skipped: {errors['rows_skipped']}")
                    logger.info(f"  Invalid priorities: {errors['issues']['invalid_priority']}")
                    logger.info(f"  Invalid categories: {errors['issues']['invalid_category']}")
                    logger.info(f"  Timestamp issues: {errors['issues']['invalid_timestamp']}")
                    logger.info(f"  Missing customer refs: {errors['issues']['missing_customer']}")
            else:
                logger.warning(f"Tickets file not found: {tickets_path}")
            
            logger.info("\n" + "=" * 80)
            logger.info("✓ Data loading complete!")
            logger.info("=" * 80)
            logger.info("\nNext steps:")
            logger.info("1. Run: python main.py (to start API server)")
            logger.info("2. Call: POST /api/train (to train the model)")
            logger.info("3. Call: POST /api/predict (to make predictions)")
            logger.info("4. Visit: http://localhost:3000 (for frontend dashboard)")
            
        finally:
            db.close()
    
    except Exception as e:
        logger.error(f"✗ Data loading failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
