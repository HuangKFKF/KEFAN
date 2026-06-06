"""
Script to verify recommendation tables exist
"""
import sys
import os

# Add the current directory to the path
sys.path.insert(0, os.path.dirname(__file__))

from sqlalchemy import inspect
from app.core.database import engine

def verify_tables():
    """Verify that recommendation tables exist"""
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    
    print("Existing tables in database:")
    for table in tables:
        print(f"  - {table}")
    
    # Check for recommendation tables
    required_tables = ['feedback_records', 'recommendation_sessions']
    missing_tables = [t for t in required_tables if t not in tables]
    
    if missing_tables:
        print(f"\n✗ Missing tables: {', '.join(missing_tables)}")
        return False
    else:
        print(f"\n✓ All recommendation tables exist!")
        
        # Show table columns
        for table in required_tables:
            columns = inspector.get_columns(table)
            print(f"\n{table} columns:")
            for col in columns:
                print(f"  - {col['name']}: {col['type']}")
        
        return True

if __name__ == "__main__":
    success = verify_tables()
    sys.exit(0 if success else 1)
