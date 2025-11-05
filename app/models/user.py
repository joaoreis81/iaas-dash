"""
User Models for Maillog Module
Simplified user model synchronized from Keycloak
"""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4
from sqlmodel import SQLModel, Field


class User(SQLModel, table=True):
    """User model - Simplified, synchronized from Keycloak"""
    __tablename__ = "users"

    # Primary key
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Keycloak identity
    email: str = Field(unique=True, max_length=255, index=True)
    sso_id: str = Field(unique=True, max_length=255, index=True)  # Keycloak sub

    # User profile (from Keycloak)
    name: Optional[str] = Field(default=None, max_length=255)

    # Organization from Keycloak token
    organization_id: Optional[UUID] = Field(default=None, index=True)
    is_admin: bool = Field(default=False)  # From Keycloak custom attribute

    # Account status
    status: str = Field(default="active", max_length=50)  # active, inactive

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_login_at: Optional[datetime] = Field(default=None)


class UserSession(SQLModel, table=True):
    """User session model - Server-side session storage"""
    __tablename__ = "user_sessions"

    # Primary key
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    session_id: str = Field(unique=True, max_length=255, index=True)
    user_id: UUID = Field(foreign_key="users.id")

    # OAuth tokens
    access_token: str = Field()
    id_token: str = Field()
    refresh_token: Optional[str] = Field(default=None)

    # Session metadata
    ip_address: Optional[str] = Field(default=None, max_length=45)
    user_agent: Optional[str] = Field(default=None)

    # Session lifecycle
    expires_at: datetime = Field()
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


# Legacy aliases for backward compatibility with existing code
DashboardUser = User
User = User
