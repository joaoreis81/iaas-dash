"""
Billing Models - Contracts and Invoices
"""

from datetime import datetime, date
from typing import Optional
from uuid import UUID, uuid4
from decimal import Decimal
from sqlmodel import SQLModel, Field, Relationship, Column
from sqlalchemy.dialects.postgresql import JSONB


class Contract(SQLModel, table=True):
    """Contract model - Service contracts"""
    __tablename__ = "contracts"

    # Primary key - UUID type
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Foreign keys
    organization_id: UUID = Field(foreign_key="organization.id", index=True)
    service_id: UUID = Field(foreign_key="services.id", index=True)

    # Contract information
    name: Optional[str] = Field(default=None, max_length=255)
    start_date: Optional[date] = Field(default=None)
    end_date: Optional[date] = Field(default=None)

    # Contract data - JSONB type for flexible contract terms
    contract_data: Optional[dict] = Field(default=None, sa_column=Column(JSONB))

    # Standard fields
    status: str = Field(default="active", max_length=50)
    sort: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    organization: Optional["Organization"] = Relationship()
    service: Optional["Service"] = Relationship()
    invoices: list["Invoice"] = Relationship(back_populates="contract")


class Invoice(SQLModel, table=True):
    """Invoice model - Billing invoices"""
    __tablename__ = "invoices"

    # Primary key - UUID type
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Foreign keys
    organization_id: UUID = Field(foreign_key="organization.id", index=True)
    contract_id: UUID = Field(foreign_key="contracts.id", index=True)

    # Invoice information
    invoice_number: str = Field(max_length=255, unique=True)  # Unique invoice number
    amount: Decimal = Field(decimal_places=2)  # Invoice amount

    # Payment tracking
    due_date: Optional[date] = Field(default=None)
    paid_date: Optional[date] = Field(default=None)

    # Standard fields
    status: str = Field(default="active", max_length=50)
    sort: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    organization: Optional["Organization"] = Relationship()
    contract: Contract = Relationship(back_populates="invoices")
