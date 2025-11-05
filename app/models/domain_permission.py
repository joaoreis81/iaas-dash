"""
User Domain Permission Model
Granular domain-level permissions for users (incoming/outgoing)
"""

from datetime import datetime
from typing import Optional
from uuid import UUID
from sqlmodel import SQLModel, Field


class UserDomainPermission(SQLModel, table=True):
    """User domain-level permissions"""
    __tablename__ = "user_domain_permissions"

    # Primary key
    id: Optional[int] = Field(default=None, primary_key=True)

    # Foreign keys
    organization_id: UUID = Field(foreign_key="organizations.id", index=True)
    user_id: UUID = Field(foreign_key="users.id", index=True)

    # Domain and permissions
    domain: str = Field(max_length=255, index=True)
    can_incoming: bool = Field(default=False)
    can_outgoing: bool = Field(default=False)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
