"""
Organization Models
Models for multi-tenant organization management and domain assignments
"""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4
from sqlmodel import SQLModel, Field


class Organization(SQLModel, table=True):
    """Organization model for multi-tenant support"""
    __tablename__ = "organizations"

    # Primary key
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Organization details
    name: str = Field(max_length=255, unique=True, index=True)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class OrganizationDomain(SQLModel, table=True):
    """Domains available for an organization"""
    __tablename__ = "organization_domains"

    # Primary key
    id: Optional[int] = Field(default=None, primary_key=True)

    # Foreign keys
    organization_id: UUID = Field(foreign_key="organizations.id", index=True)

    # Domain information
    domain: str = Field(max_length=255, index=True)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
