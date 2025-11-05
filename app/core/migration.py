"""
Database Migration Script - DISABLED FOR POSTGRESQL
This file contains SQLite-specific migration code that is no longer needed
after migrating to PostgreSQL. The functions are disabled to prevent issues.
"""

# SQLite migration functions disabled for PostgreSQL
# import sqlite3
from typing import List
from app.core.config import settings


def run_migration():
    """Run database migration to update schema - DISABLED FOR POSTGRESQL"""
    print("ℹ️ SQLite migration disabled - using PostgreSQL")
    return  # Early return for PostgreSQL


def check_migration_status() -> bool:
    """Check if migration has been completed - DISABLED FOR POSTGRESQL"""
    # For PostgreSQL, always return True (no SQLite migration needed)
    return True