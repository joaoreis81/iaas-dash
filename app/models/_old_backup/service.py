"""
Service Model
"""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4
from sqlmodel import SQLModel, Field, Relationship


class Service(SQLModel, table=True):
    """Service model - Per-organization services"""
    __tablename__ = "services"

    # Primary key - UUID type
    id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)

    # Foreign keys
    organization_id: UUID = Field(foreign_key="organization.id", index=True)

    # Service information
    name: str = Field(max_length=255)
    description: Optional[str] = Field(default=None)  # TEXT type in database

    # Standard fields
    status: str = Field(default="active", max_length=50)
    sort: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Relationships
    organization: Optional["Organization"] = Relationship()

    # Temporary property for RBAC compatibility
    # RBAC expects OrganizationService with is_active, but services are already per-org in DB
    @property
    def is_active(self) -> bool:
        """Map status to is_active for RBAC compatibility"""
        return self.status == "active"


# Temporary stub for backward compatibility
# TODO: Remove this - database has api_keys table instead
class UserServiceAPI(SQLModel):
    """Temporary stub - does not exist in database"""
    service_id: Optional[UUID] = None
    user_id: Optional[UUID] = None
    is_active: bool = False


# Temporary alias for RBAC compatibility
# TODO: Refactor RBAC to work with actual Service model (already per-organization)
OrganizationService = Service
