"""
API Key Model - Service API Keys
"""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4
from sqlmodel import SQLModel, Field, Relationship


class APIKey(SQLModel, table=True):
    """API Key model - Service API access keys"""
    __tablename__ = "api_keys"

    # Primary key - UUID type
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Foreign keys
    organization_id: UUID = Field(foreign_key="organization.id", index=True)
    service_id: UUID = Field(foreign_key="services.id", index=True)

    # API Key information
    name: Optional[str] = Field(default=None, max_length=255)
    key_value: str = Field(max_length=255, unique=True)  # The actual API key
    expires_at: Optional[datetime] = Field(default=None)

    # Standard fields
    status: str = Field(default="active", max_length=50)
    sort: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    organization: Optional["Organization"] = Relationship()
    service: Optional["Service"] = Relationship()
