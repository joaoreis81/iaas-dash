"""
Maillog Query Models
Models for saved queries and query history
"""

from datetime import datetime
from typing import Optional, Dict, Any
from uuid import UUID, uuid4
from sqlmodel import SQLModel, Field, Column
from sqlalchemy.dialects.postgresql import JSONB


class SavedQuery(SQLModel, table=True):
    """Saved query model - User's bookmarked queries"""
    __tablename__ = "saved_queries"

    # Primary key
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Foreign keys
    user_id: UUID = Field(foreign_key="users.id")

    # Query details
    name: str = Field(max_length=255)
    endpoint: str = Field(max_length=50)  # 'outgoing', 'incoming', 'stats'
    query_params: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSONB))

    # Metadata
    description: Optional[str] = Field(default=None, max_length=500)

    # Soft delete
    is_deleted: bool = Field(default=False)
    deleted_at: Optional[datetime] = Field(default=None)

    # Standard fields
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class QueryHistory(SQLModel, table=True):
    """Query history model - Log of executed queries"""
    __tablename__ = "query_history"

    # Primary key
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Foreign keys
    user_id: UUID = Field(foreign_key="users.id")

    # Query details
    endpoint: str = Field(max_length=50)  # 'outgoing', 'incoming', 'stats'
    query_params: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSONB))

    # Result metrics
    result_count: Optional[int] = Field(default=None)
    execution_time_ms: Optional[int] = Field(default=None)

    # Cache status
    was_cached: bool = Field(default=False)

    # Permission denial tracking
    was_denied: bool = Field(default=False)
    denial_reason: Optional[str] = Field(default=None, max_length=500)

    # Execution timestamp
    executed_at: datetime = Field(default_factory=datetime.utcnow)
