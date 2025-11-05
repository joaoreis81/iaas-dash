"""
Webhook Model - Service Webhooks
"""

from datetime import datetime
from typing import Optional, List
from uuid import UUID, uuid4
from sqlmodel import SQLModel, Field, Relationship, Column
from sqlalchemy import ARRAY, Text


class Webhook(SQLModel, table=True):
    """Webhook model - Service webhook endpoints"""
    __tablename__ = "webhooks"

    # Primary key - UUID type
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Foreign keys
    organization_id: UUID = Field(foreign_key="organization.id", index=True)
    service_id: UUID = Field(foreign_key="services.id", index=True)

    # Webhook configuration
    url: str = Field(max_length=255)  # Webhook URL
    secret_token: Optional[str] = Field(default=None, max_length=255)  # Secret for signature

    # Event types - PostgreSQL ARRAY type
    event_types: Optional[List[str]] = Field(default=None, sa_column=Column(ARRAY(Text())))

    # Tracking
    last_triggered: Optional[datetime] = Field(default=None)

    # Standard fields
    status: str = Field(default="active", max_length=50)
    sort: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    organization: Optional["Organization"] = Relationship()
    service: Optional["Service"] = Relationship()
