"""
Script to load initial data from CSV files into the database.
Useful for development and testing.

Usage: python scripts/load_initial_data.py <customers.csv> <tickets.csv>
"""

import sys
import os
from sqlalchemy.orm import Session

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.services.database import SessionLocal, init_db
from backend.services.data_loader import load_customers_csv, load_tickets_csv


def main():
    if len(sys.argv) != 3:
        print("Usage: python scripts/load_initial_data.py <customers.csv> <tickets.csv>")
        sys.exit(1)

    customers_file = sys.argv[1]
    tickets_file = sys.argv[2]

    if not os.path.exists(customers_file):
        print(f"Error: {customers_file} not found")
        sys.exit(1)

    if not os.path.exists(tickets_file):
        print(f"Error: {tickets_file} not found")
        sys.exit(1)

    print("Initializing database...")
    init_db()

    db = SessionLocal()

    try:
        print(f"Loading customers from {customers_file}...")
        total, valid, invalid = load_customers_csv(customers_file, db)
        print(f"✓ Customers: {valid} loaded, {invalid} invalid (total rows: {total})")

        print(f"Loading tickets from {tickets_file}...")
        stats = load_tickets_csv(tickets_file, db)
        print(f"✓ Tickets: {stats.valid_rows} loaded, {stats.invalid_rows} invalid")
        print(f"  - Priority distribution: {stats.priority_distribution}")
        print(f"  - Null timestamps: {stats.null_timestamps}")
        print(f"  - Null response times: {stats.null_response_times}")
        print(f"  - Null resolution times: {stats.null_resolution_times}")

        print("\n✓ Data loaded successfully!")

    except Exception as e:
        print(f"✗ Error: {str(e)}")
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
