"""
Domain Permissions API Endpoints
API for managing user domain permissions and organization domains
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session
from pydantic import BaseModel
from typing import List, Dict, Any
from uuid import UUID

from app.core.database import get_session
from app.core.dashboard_auth import get_current_user_from_db
from app.models.user import User
from app.services.domain_permission_service import DomainPermissionService
from app.services.organization_service import OrganizationService


router = APIRouter()


# ============================================================================
# Pydantic Models
# ============================================================================

class PermissionUpdate(BaseModel):
    """Request model for updating permissions"""
    can_incoming: bool
    can_outgoing: bool


class DomainCreate(BaseModel):
    """Request model for creating a domain"""
    domain: str


class UserPermissionResponse(BaseModel):
    """Response model for user's own permissions"""
    domain: str
    can_incoming: bool
    can_outgoing: bool


# ============================================================================
# Endpoints
# ============================================================================

@router.get("/my-permissions", response_model=List[UserPermissionResponse])
async def get_my_domain_permissions(
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """
    Get current user's domain permissions
    Returns list of domains with their incoming/outgoing permissions
    """
    permissions = DomainPermissionService.get_user_permissions(session, current_user.id)

    return [
        UserPermissionResponse(
            domain=perm.domain,
            can_incoming=perm.can_incoming,
            can_outgoing=perm.can_outgoing
        )
        for perm in permissions
    ]


@router.get("/my-allowed-domains/{permission_type}")
async def get_my_allowed_domains(
    permission_type: str,
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """
    Get list of domains the current user can access for a specific permission type

    Args:
        permission_type: Either 'incoming' or 'outgoing'

    Returns:
        List of domain strings
    """
    if permission_type not in ("incoming", "outgoing"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="permission_type must be 'incoming' or 'outgoing'"
        )

    allowed_domains = DomainPermissionService.get_allowed_domains(
        session,
        current_user.id,
        permission_type
    )

    # Return sorted list of domains
    return {"domains": sorted(list(allowed_domains))}


@router.get("/organization/matrix")
async def get_organization_permission_matrix(
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """
    Get complete permission matrix for organization (admin only)

    Returns:
        {
            "domains": ["domain1.com", "domain2.com"],
            "users": [
                {
                    "id": "uuid",
                    "name": "User Name",
                    "email": "user@example.com",
                    "is_admin": false,
                    "permissions": {
                        "domain1.com": {"can_incoming": true, "can_outgoing": false}
                    }
                }
            ]
        }
    """
    # Verify user is admin
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )

    # Verify user has organization_id
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User has no organization"
        )

    matrix = DomainPermissionService.get_organization_matrix(
        session,
        current_user.organization_id
    )

    return matrix


@router.put("/user/{user_id}/domain/{domain}")
async def update_user_domain_permission(
    user_id: UUID,
    domain: str,
    permission: PermissionUpdate,
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """
    Update a user's permission for a specific domain (admin only)

    Args:
        user_id: UUID of user to update
        domain: Domain name
        permission: Permission settings
    """
    # Verify admin
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )

    # Verify current user has organization
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User has no organization"
        )

    # Verify target user exists and is in same organization
    from app.models.user import User as UserModel
    from sqlmodel import select

    user_statement = select(UserModel).where(UserModel.id == user_id)
    target_user = session.exec(user_statement).first()

    if not target_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    if target_user.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User not in your organization"
        )

    # Verify domain exists in organization
    org_domains = OrganizationService.get_organization_domains(
        session,
        current_user.organization_id
    )
    domain_exists = any(od.domain == domain for od in org_domains)

    if not domain_exists:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Domain not found in organization"
        )

    # Update permission
    updated_perm = DomainPermissionService.set_user_domain_permission(
        session,
        user_id,
        current_user.organization_id,
        domain,
        permission.can_incoming,
        permission.can_outgoing
    )

    return {
        "status": "success",
        "permission": {
            "user_id": str(updated_perm.user_id),
            "domain": updated_perm.domain,
            "can_incoming": updated_perm.can_incoming,
            "can_outgoing": updated_perm.can_outgoing
        }
    }


@router.post("/organization/domains")
async def add_organization_domain(
    domain_data: DomainCreate,
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """
    Add new domain to organization (admin only)

    Args:
        domain_data: Domain information
    """
    # Verify admin
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )

    # Verify has organization
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User has no organization"
        )

    # Validate domain format (basic validation)
    domain = domain_data.domain.strip().lower()
    if not domain or '.' not in domain:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid domain format"
        )

    # Add domain
    org_domain = OrganizationService.add_domain_to_organization(
        session,
        current_user.organization_id,
        domain
    )

    return {
        "status": "success",
        "domain": {
            "id": org_domain.id,
            "domain": org_domain.domain
        }
    }


@router.delete("/organization/domains/{domain}")
async def remove_organization_domain(
    domain: str,
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """
    Remove domain from organization (admin only, cascades to permissions)

    Args:
        domain: Domain name to remove
    """
    # Verify admin
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )

    # Verify has organization
    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User has no organization"
        )

    # Remove domain (will cascade delete permissions)
    OrganizationService.remove_domain_from_organization(
        session,
        current_user.organization_id,
        domain
    )

    return {
        "status": "success",
        "message": f"Domain {domain} removed"
    }
