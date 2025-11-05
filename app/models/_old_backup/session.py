"""
User Session Model

Stores OAuth tokens and session data server-side to avoid cookie size limits.
Only a small session_id is stored in the browser cookie.
"""

from sqlmodel import SQLModel, Field
from uuid import UUID, uuid4
from datetime import datetime, timezone
from typing import Optional


class UserSession(SQLModel, table=True):
    """Server-side session storage for OAuth tokens and user data"""

    __tablename__ = "user_sessions"

    # Primary key
    session_id: str = Field(primary_key=True, default_factory=lambda: str(uuid4()))

    # User identification
    user_id: UUID = Field(foreign_key="organization_users.id", index=True)
    organization_id: Optional[UUID] = Field(default=None, foreign_key="organization.id", index=True)

    # OAuth tokens (can be large)
    access_token: Optional[str] = Field(default=None)
    id_token: Optional[str] = Field(default=None)

    # Session metadata
    user_email: str = Field(index=True)
    user_name: Optional[str] = Field(default=None)
    is_admin: bool = Field(default=False)

    # Timestamps
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_accessed: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime = Field(index=True)  # For cleanup

    # Request metadata
    ip_address: Optional[str] = Field(default=None)
    user_agent: Optional[str] = Field(default=None)
