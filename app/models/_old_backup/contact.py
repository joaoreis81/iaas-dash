"""
Contact Model - Billing and Support Contacts
"""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4
from sqlmodel import SQLModel, Field, Relationship


class Contact(SQLModel, table=True):
    """Contact model - Unified billing and support contacts"""
    __tablename__ = "contacts"

    # Primary key - UUID type
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Foreign keys
    organization_id: UUID = Field(foreign_key="organization.id", index=True)

    # Contact type - billing or support (database has CHECK constraint)
    type: Optional[str] = Field(default=None, max_length=50)

    # Contact information
    name: Optional[str] = Field(default=None, max_length=255)
    email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=255)

    # Standard fields
    status: str = Field(default="active", max_length=50)
    sort: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    organization: Optional["Organization"] = Relationship()
