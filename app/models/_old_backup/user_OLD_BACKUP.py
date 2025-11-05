"""
Organization and User Models - Matched to PostgreSQL Database Schema
"""

from datetime import datetime
from typing import Optional, List
from uuid import UUID, uuid4
from sqlmodel import SQLModel, Field, Relationship, Column
from sqlalchemy.dialects.postgresql import JSONB


# UserRole enum removed - system now uses is_admin boolean directly
# Admin users: is_admin = True (full access)
# Limited users: is_admin = False (check user_permissions table for granular access)


class Organization(SQLModel, table=True):
    """Organization model - SINGULAR table name to match database"""
    __tablename__ = "organization"

    # Primary key - UUID type
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Company information
    companyname: str = Field(max_length=255)
    cnpj_cpf: Optional[str] = Field(default=None, max_length=255)

    # Address fields
    address: Optional[str] = Field(default=None, max_length=255)
    district: Optional[str] = Field(default=None, max_length=255)
    city: Optional[str] = Field(default=None, max_length=255)
    state: Optional[str] = Field(default=None, max_length=255)
    country: Optional[str] = Field(default=None, max_length=255)
    postcode: Optional[str] = Field(default=None, max_length=255)

    # Contact information
    phonenumber: Optional[str] = Field(default=None, max_length=255)

    # Metadata - JSONB type
    tags: Optional[dict] = Field(default=None, sa_column=Column(JSONB))
    last_seen: Optional[datetime] = Field(default=None)

    # Standard fields
    status: str = Field(default="active", max_length=50)
    sort: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    organization_users: List["User"] = Relationship(back_populates="organization")


class User(SQLModel, table=True):
    """Organization user model - Matches database schema exactly"""
    __tablename__ = "organization_users"

    # Primary key - UUID type
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Authentication fields
    email: str = Field(unique=True, max_length=255, index=True)
    sso_id: Optional[str] = Field(default=None, unique=True, max_length=255, index=True)  # From Keycloak (NOT keycloak_id)

    # Foreign keys
    organization_id: Optional[UUID] = Field(default=None, foreign_key="organization.id")

    # User profile fields
    name: Optional[str] = Field(default=None, max_length=255)  # Single name field (NOT first_name/last_name)
    timezone: Optional[str] = Field(default=None, max_length=255)
    language: Optional[str] = Field(default=None, max_length=255)

    # Permission fields
    is_admin: bool = Field(default=False)  # Boolean flag (NOT role enum)
    is_onboarded: bool = Field(default=False)

    # Invitation fields
    invitation_token: Optional[str] = Field(default=None, unique=True, max_length=255, index=True)
    invitation_expires_at: Optional[datetime] = Field(default=None)
    invited_by_id: Optional[UUID] = Field(default=None, foreign_key="organization_users.id")
    activated_at: Optional[datetime] = Field(default=None)

    # Standard fields
    # status can be: "active", "inactive", "pending" (for pending invitations)
    status: str = Field(default="active", max_length=50)
    sort: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    organization: Optional[Organization] = Relationship(back_populates="organization_users")
    permissions: List["UserPermission"] = Relationship(back_populates="user")
    invited_by: Optional["User"] = Relationship(
        sa_relationship_kwargs={"foreign_keys": "User.invited_by_id", "remote_side": "User.id"}
    )


class UserPermission(SQLModel, table=True):
    """User permissions model - Granular resource-level permissions"""
    __tablename__ = "user_permissions"

    # Primary key - UUID type
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Foreign keys
    organization_user_id: UUID = Field(foreign_key="organization_users.id")
    service_id: Optional[UUID] = Field(default=None, foreign_key="services.id")

    # Permission flags (matching database exactly)
    can_view: bool = Field(default=False)
    can_create: bool = Field(default=False)
    can_update: bool = Field(default=False)
    can_delete: bool = Field(default=False)

    # Resource targeting
    resource_type: Optional[str] = Field(default=None, max_length=100)
    resource_id: Optional[UUID] = Field(default=None)

    # Standard fields
    status: str = Field(default="active", max_length=50)
    sort: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    user: User = Relationship(back_populates="permissions")


# Role property removed - use is_admin boolean directly
# Check user.is_admin for admin access
# For limited users, check user_permissions table for granular permissions


# Temporary stubs for models that don't exist in database
# TODO: Remove these after refactoring affected code
class UserPreferences(SQLModel):
    """Temporary stub - does not exist in database"""
    pass


class ActivityLog(SQLModel, table=True):
    """Activity log model - Tracks all user actions for audit and compliance"""
    __tablename__ = "activity_logs"

    # Primary key
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Organization and user context
    organization_id: UUID = Field(foreign_key="organization.id")
    user_id: UUID = Field(foreign_key="organization_users.id")

    # Action details
    action: str = Field(max_length=100)  # create, read, update, delete, login, etc.
    resource_type: str = Field(max_length=100)  # user, service, domain, etc.
    resource_id: Optional[UUID] = Field(default=None)  # ID of affected resource

    # Detailed information (flexible JSON)
    details: Optional[dict] = Field(default_factory=dict, sa_column=Column(JSONB))

    # Request metadata
    ip_address: Optional[str] = Field(default=None, max_length=45)  # IPv4 or IPv6
    user_agent: Optional[str] = Field(default=None)

    # Result tracking
    status: str = Field(default="success", max_length=50)  # success, failure, error, pending
    error_message: Optional[str] = Field(default=None)

    # Audit timestamp
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    organization: Optional[Organization] = Relationship()
    user: Optional[User] = Relationship()


# Legacy alias for backward compatibility
UserActivity = ActivityLog


# Legacy aliases for backward compatibility
DashboardUser = User
User = User
UserServicePermission = UserPermission  # Alias for RBAC compatibility
