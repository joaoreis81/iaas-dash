"""
Database Connection and Session Management
"""

from typing import AsyncGenerator
from sqlmodel import SQLModel, create_engine, Session
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings


# Create synchronous engine for PostgreSQL only
engine = create_engine(
    settings.POSTGRESQL_URL,
    echo=settings.DEBUG,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True
)

# Create session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


def get_session() -> Session:
    """Get database session"""
    with Session(engine) as session:
        yield session


async def init_db():
    """Initialize database and create tables"""
    print("🗄️ Initializing database...")

    # Import all models to ensure they are registered
    from app.models.user import User, UserSession
    from app.models.maillog_query import SavedQuery, QueryHistory
    from app.models.organization import Organization, OrganizationDomain
    from app.models.domain_permission import UserDomainPermission

    # Create all tables
    SQLModel.metadata.create_all(engine)

    # Verify database connection
    await verify_database()

    print("✅ Database initialized successfully")


async def verify_database():
    """Verify database connection and check existing data"""
    with Session(engine) as session:
        from app.models.user import User

        # Check if users exist
        user_count = session.query(User).count()
        if user_count > 0:
            print(f"📊 Database contains {user_count} user(s)")
        else:
            print("ℹ️  Database is empty - users will be created on first login")

    print("✅ Database connection verified")

