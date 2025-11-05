"""
Users Management API Endpoints
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlmodel import Session, select
from pydantic import BaseModel, EmailStr
from uuid import UUID, uuid4
from datetime import datetime, timedelta, timezone
import secrets

from app.core.database import get_session
from app.core.auth import require_auth
from app.core.rbac import RBACService
from app.core.activity_logger import log_activity_from_request, Action, ResourceType
from app.core.email import email_service
from app.core.config import settings
from app.models.user import User

router = APIRouter()


# Pydantic models for API
class UserCreate(BaseModel):
    """Create new user request"""
    email: str
    name: Optional[str] = None  # Single name field (not first_name/last_name)
    is_admin: bool = False  # Use is_admin instead of role


class UserUpdate(BaseModel):
    """Update user request"""
    email: Optional[str] = None
    name: Optional[str] = None  # Single name field
    is_admin: Optional[bool] = None  # Use is_admin instead of role
    status: Optional[str] = None  # active/inactive


class UserRoleUpdate(BaseModel):
    """Update user admin status request"""
    is_admin: bool  # Use is_admin instead of role


class ServicePermissionGrant(BaseModel):
    """Grant service permission to agent"""
    service_id: str


class UserResponse(BaseModel):
    """User response model"""
    id: str
    email: str
    name: Optional[str]  # Single name field
    sso_id: Optional[str]  # From Keycloak
    is_admin: bool  # Boolean, not role enum
    status: str  # active/inactive
    is_onboarded: bool
    organization_id: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]


class InviteUserRequest(BaseModel):
    """Invite user request"""
    email: EmailStr
    name: Optional[str] = None  # User's name or alias
    is_admin: bool = False
    permissions: Optional[List[dict]] = None  # List of service permissions


class InvitationResponse(BaseModel):
    """Invitation response model"""
    id: str
    email: str
    is_admin: bool
    invitation_token: str
    invitation_expires_at: datetime
    status: str  # Use status instead of invitation_pending
    invited_by_id: str
    created_at: datetime


# User management endpoints (Manager only)
@router.get("/", response_model=List[UserResponse])
async def list_organization_users(
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """List all users in the current user's organization (Manager only)"""
    rbac = RBACService(session)

    # Only managers can list users
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers can list organization users"
        )

    # Get all users in the same organization (including active, inactive, and pending)
    users = session.exec(
        select(User).where(
            User.organization_id == current_user.organization_id
        ).order_by(User.email)
    ).all()

    # Convert UUIDs to strings for response
    return [
        UserResponse(
            id=str(user.id),
            email=user.email,
            name=user.name,
            sso_id=user.sso_id,
            is_admin=user.is_admin,
            status=user.status,
            is_onboarded=user.is_onboarded,
            organization_id=str(user.organization_id) if user.organization_id else None,
            created_at=user.created_at,
            updated_at=user.updated_at
        )
        for user in users
    ]


@router.post("/", response_model=UserResponse)
async def create_user(
    user_data: UserCreate,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """Create a new user in the organization (Manager only)"""
    rbac = RBACService(session)
    
    # Only managers can create users
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers can create users"
        )
    
    # Check if user with email already exists
    existing_user = session.exec(
        select(User).where(User.email == user_data.email)
    ).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this email already exists"
        )
    
    # Create new user in the same organization
    user = User(
        id=uuid4(),  # UUID type
        email=user_data.email,
        name=user_data.name or user_data.email.split("@")[0],  # Single name field
        organization_id=current_user.organization_id,
        is_admin=user_data.is_admin,  # Boolean, not role enum
        status="active",  # Use status field
        is_onboarded=True,  # Manually created users are considered onboarded
        sso_id=f"manual_{uuid4()}"  # Placeholder for manual users (not keycloak_id)
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    # Log user creation
    try:
        log_activity_from_request(
            session=session,
            request=request,
            user=current_user,
            action=Action.CREATE,
            resource_type=ResourceType.USER,
            resource_id=user.id,
            details={
                "email": user.email,
                "name": user.name,
                "is_admin": user.is_admin,
                "created_by": current_user.email
            }
        )
    except Exception as e:
        print(f"Failed to log user creation: {str(e)}")

    # Return UserResponse with converted UUIDs to strings
    return UserResponse(
        id=str(user.id),
        email=user.email,
        name=user.name,
        sso_id=user.sso_id,
        is_admin=user.is_admin,
        status=user.status,
        is_onboarded=user.is_onboarded,
        organization_id=str(user.organization_id) if user.organization_id else None,
        created_at=user.created_at,
        updated_at=user.updated_at
    )


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: str,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """Get a specific user (Manager only)"""
    rbac = RBACService(session)
    
    # Only managers can view user details
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers can view user details"
        )
    
    # Get user from same organization
    user = session.exec(
        select(User).where(
            User.id == user_id,
            User.organization_id == current_user.organization_id
        )
    ).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    # Return UserResponse with converted UUIDs to strings
    return UserResponse(
        id=str(user.id),
        email=user.email,
        name=user.name,
        sso_id=user.sso_id,
        is_admin=user.is_admin,
        status=user.status,
        is_onboarded=user.is_onboarded,
        organization_id=str(user.organization_id) if user.organization_id else None,
        created_at=user.created_at,
        updated_at=user.updated_at
    )


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: str,
    user_data: UserUpdate,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """Update a user (Manager only)"""
    rbac = RBACService(session)
    
    # Only managers can update users
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers can update users"
        )
    
    # Get user from same organization
    user = session.exec(
        select(User).where(
            User.id == user_id,
            User.organization_id == current_user.organization_id
        )
    ).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Prevent manager from downgrading themselves
    if user.id == current_user.id and user_data.is_admin is not None and not user_data.is_admin:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admins cannot remove their own admin status"
        )
    
    # Update user fields
    update_data = user_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)
    
    user.updated_at = datetime.now(timezone.utc)
    session.add(user)
    session.commit()
    session.refresh(user)

    # Log user update
    try:
        log_activity_from_request(
            session=session,
            request=request,
            user=current_user,
            action=Action.UPDATE,
            resource_type=ResourceType.USER,
            resource_id=UUID(user_id),
            details={
                "updated_fields": list(update_data.keys()),
                "target_email": user.email,
                "updated_by": current_user.email
            }
        )
    except Exception as e:
        print(f"Failed to log user update: {str(e)}")

    # Return UserResponse with converted UUIDs to strings
    return UserResponse(
        id=str(user.id),
        email=user.email,
        name=user.name,
        sso_id=user.sso_id,
        is_admin=user.is_admin,
        status=user.status,
        is_onboarded=user.is_onboarded,
        organization_id=str(user.organization_id) if user.organization_id else None,
        created_at=user.created_at,
        updated_at=user.updated_at
    )


@router.put("/{user_id}/admin-status", response_model=UserResponse)
async def update_user_admin_status(
    user_id: str,
    role_data: UserRoleUpdate,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """Update user admin status (Manager only)"""
    rbac = RBACService(session)

    # Only managers can change admin status
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers can change user admin status"
        )

    # Get user from same organization
    user = session.exec(
        select(User).where(
            User.id == UUID(user_id),
            User.organization_id == current_user.organization_id
        )
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    # Prevent manager from downgrading themselves
    if user.id == current_user.id and not role_data.is_admin:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admins cannot remove their own admin status"
        )

    old_status = user.is_admin
    user.is_admin = role_data.is_admin
    user.updated_at = datetime.now(timezone.utc)
    session.add(user)
    session.commit()
    session.refresh(user)

    # Log admin status change
    try:
        log_activity_from_request(
            session=session,
            request=request,
            user=current_user,
            action=Action.GRANT if role_data.is_admin else Action.REVOKE,
            resource_type=ResourceType.USER,
            resource_id=UUID(user_id),
            details={
                "permission": "admin_status",
                "from": old_status,
                "to": role_data.is_admin,
                "target_email": user.email,
                "updated_by": current_user.email
            }
        )
    except Exception as e:
        print(f"Failed to log admin status change: {str(e)}")

    # Return UserResponse with converted UUIDs to strings
    return UserResponse(
        id=str(user.id),
        email=user.email,
        name=user.name,
        sso_id=user.sso_id,
        is_admin=user.is_admin,
        status=user.status,
        is_onboarded=user.is_onboarded,
        organization_id=str(user.organization_id) if user.organization_id else None,
        created_at=user.created_at,
        updated_at=user.updated_at
    )


@router.delete("/{user_id}")
async def delete_user(
    user_id: str,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """Delete a user (Manager only)"""
    rbac = RBACService(session)
    
    # Only managers can delete users
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers can delete users"
        )
    
    # Get user from same organization
    user = session.exec(
        select(User).where(
            User.id == UUID(user_id),
            User.organization_id == current_user.organization_id
        )
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    # Prevent manager from deleting themselves
    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Managers cannot delete themselves"
        )
    
    # Soft delete by marking status as inactive
    user.status = "inactive"
    user.updated_at = datetime.now(timezone.utc)
    session.add(user)
    session.commit()

    # Log user deletion
    try:
        log_activity_from_request(
            session=session,
            request=request,
            user=current_user,
            action=Action.DELETE,
            resource_type=ResourceType.USER,
            resource_id=UUID(user_id),
            details={
                "email": user.email,
                "deletion_type": "soft_delete",
                "deleted_by": current_user.email
            }
        )
    except Exception as e:
        print(f"Failed to log user deletion: {str(e)}")

    return {"message": "User deleted successfully"}


@router.delete("/{user_id}/permanent")
async def permanently_delete_user(
    user_id: str,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """Permanently delete a user and all related data (except activity logs) - Manager only"""
    rbac = RBACService(session)

    # Only managers can permanently delete users
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers can permanently delete users"
        )

    # Get user from same organization
    user = session.exec(
        select(User).where(
            User.id == UUID(user_id),
            User.organization_id == current_user.organization_id
        )
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    # Prevent manager from deleting themselves
    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Managers cannot delete themselves"
        )

    # Store user details for logging
    user_email = user.email
    user_name = user.name

    # Delete all user permissions (will cascade automatically if FK has CASCADE)
    # But let's be explicit to ensure all related data is cleaned up
    permissions = session.exec(
        select(UserServicePermission).where(
            UserServicePermission.organization_user_id == UUID(user_id)
        )
    ).all()

    for permission in permissions:
        session.delete(permission)

    # Log permanent deletion BEFORE deleting the user (so we have user info)
    try:
        log_activity_from_request(
            session=session,
            request=request,
            user=current_user,
            action=Action.DELETE,
            resource_type=ResourceType.USER,
            resource_id=UUID(user_id),
            details={
                "email": user_email,
                "name": user_name,
                "deletion_type": "permanent_delete",
                "deleted_by": current_user.email,
                "warning": "This user and all related data have been permanently deleted"
            }
        )
    except Exception as e:
        print(f"Failed to log permanent user deletion: {str(e)}")

    # Finally, delete the user (hard delete)
    session.delete(user)
    session.commit()

    return {
        "message": "User permanently deleted successfully",
        "email": user_email
    }


# Service permission management for agents
@router.get("/{user_id}/service-permissions")
async def get_user_service_permissions(
    user_id: str,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """Get service permissions for a user (Manager only)"""
    rbac = RBACService(session)
    
    # Only managers can view service permissions
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers can view service permissions"
        )
    
    # Get user from same organization
    user = session.exec(
        select(User).where(
            User.id == user_id,
            User.organization_id == current_user.organization_id
        )
    ).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Get user's service permissions (database uses organization_user_id)
    permissions = session.exec(
        select(UserServicePermission).where(
            UserServicePermission.organization_user_id == UUID(user_id)
        )
    ).all()
    
    # Get service details
    permission_details = []
    for perm in permissions:
        service = session.get(Service, perm.service_id)
        if service:
            permission_details.append({
                "permission_id": str(perm.id),  # Convert UUID to string
                "service_id": str(service.id),  # Convert UUID to string
                "service_name": service.name,
                "granted_at": perm.created_at
                # Note: Database doesn't have slug field
            })
    
    return {
        "user_id": user_id,
        "user_email": user.email,
        "is_admin": user.is_admin,  # Boolean, not role enum
        "permissions": permission_details
    }


@router.post("/{user_id}/service-permissions")
async def grant_service_permission(
    user_id: str,
    permission_data: ServicePermissionGrant,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """Grant service permission to an agent (Manager only)"""
    rbac = RBACService(session)
    
    # Only managers can grant service permissions
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers can grant service permissions"
        )
    
    # Get user from same organization
    user = session.exec(
        select(User).where(
            User.id == user_id,
            User.organization_id == current_user.organization_id
        )
    ).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Only grant permissions to non-admin users
    if user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Service permissions are only needed for non-admin users (admins have all access)"
        )
    
    # Verify service exists
    service = session.get(Service, permission_data.service_id)
    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found"
        )
    
    # Check if permission already exists (use organization_user_id)
    existing_permission = session.exec(
        select(UserServicePermission).where(
            UserServicePermission.organization_user_id == UUID(user_id),
            UserServicePermission.service_id == UUID(permission_data.service_id)
        )
    ).first()
    
    if existing_permission:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User already has permission for this service"
        )
    
    # Create permission (use user_permissions table - organization_user_id not user_id)
    permission = UserServicePermission(
        id=uuid4(),  # UUID type
        organization_user_id=UUID(user_id),  # FK to organization_users
        service_id=UUID(permission_data.service_id),  # UUID type
        can_view=True,  # Default permissions
        can_create=True,
        can_update=True,
        can_delete=False,
        status="active"
    )

    session.add(permission)
    session.commit()
    session.refresh(permission)

    # Log service permission grant
    try:
        log_activity_from_request(
            session=session,
            request=request,
            user=current_user,
            action=Action.GRANT,
            resource_type=ResourceType.PERMISSION,
            resource_id=permission.id,
            details={
                "permission_type": "service_access",
                "service_id": str(service.id),
                "service_name": service.name,
                "target_user": user.email,
                "granted_by": current_user.email
            }
        )
    except Exception as e:
        print(f"Failed to log permission grant: {str(e)}")

    return {
        "message": "Service permission granted successfully",
        "permission_id": str(permission.id),
        "service_name": service.name
    }


@router.delete("/{user_id}/service-permissions/{service_id}")
async def revoke_service_permission(
    user_id: str,
    service_id: str,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """Revoke service permission from an agent (Manager only)"""
    rbac = RBACService(session)
    
    # Only managers can revoke service permissions
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers can revoke service permissions"
        )
    
    # Get user from same organization
    user = session.exec(
        select(User).where(
            User.id == user_id,
            User.organization_id == current_user.organization_id
        )
    ).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Find and delete permission (use organization_user_id)
    permission = session.exec(
        select(UserServicePermission).where(
            UserServicePermission.organization_user_id == UUID(user_id),
            UserServicePermission.service_id == UUID(service_id)
        )
    ).first()
    
    if not permission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service permission not found"
        )
    
    # Get service name for logging
    service = session.get(Service, UUID(service_id))
    service_name = service.name if service else "Unknown Service"

    session.delete(permission)
    session.commit()

    # Log service permission revocation
    try:
        log_activity_from_request(
            session=session,
            request=request,
            user=current_user,
            action=Action.REVOKE,
            resource_type=ResourceType.PERMISSION,
            resource_id=permission.id,
            details={
                "permission_type": "service_access",
                "service_id": service_id,
                "service_name": service_name,
                "target_user": user.email,
                "revoked_by": current_user.email
            }
        )
    except Exception as e:
        print(f"Failed to log permission revocation: {str(e)}")

    return {"message": "Service permission revoked successfully"}


# Available services for permission assignment
@router.get("/services/available")
async def get_available_services(
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """Get list of available services for permission assignment (Manager only)"""
    rbac = RBACService(session)
    
    # Only managers can view available services
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers can view available services"
        )
    
    # Get all active services for the current organization
    services = session.exec(
        select(Service).where(
            Service.organization_id == current_user.organization_id,
            Service.status == "active"
        ).order_by(Service.sort, Service.name)
    ).all()

    return [
        {
            "id": str(service.id),  # Convert UUID to string
            "name": service.name,
            "description": service.description or ""
            # Note: Database doesn't have slug or icon fields
        }
        for service in services
    ]


# User Invitation Endpoints
@router.post("/invite", response_model=InvitationResponse)
async def invite_user(
    invite_data: InviteUserRequest,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """
    Invite a new user to the organization (Admin only)

    Creates an invitation with a time-limited token and sends an email.
    """
    rbac = RBACService(session)

    # Only admins can invite users
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin users can invite new users"
        )

    # Check if user with email already exists
    existing_user = session.exec(
        select(User).where(User.email == invite_data.email)
    ).first()

    if existing_user and existing_user.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this email already exists"
        )

    if existing_user and existing_user.status == "pending":
        # If there's a pending invitation, update it with new token and expiration
        user = existing_user
        user.invitation_token = secrets.token_urlsafe(32)
        user.invitation_expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.INVITATION_EXPIRATION_HOURS)
        user.is_admin = invite_data.is_admin
        user.name = invite_data.name  # Update name if provided
        user.updated_at = datetime.now(timezone.utc)
    else:
        # Create new invitation
        user = User(
            id=uuid4(),
            email=invite_data.email,
            name=invite_data.name,  # Set name from invitation
            organization_id=current_user.organization_id,
            is_admin=invite_data.is_admin,
            status="pending",  # Use status='pending' for invitations
            is_onboarded=False,  # Not onboarded until activation
            invitation_token=secrets.token_urlsafe(32),
            invitation_expires_at=datetime.now(timezone.utc) + timedelta(hours=settings.INVITATION_EXPIRATION_HOURS),
            invited_by_id=current_user.id,
            sso_id=None  # Will be set during activation
        )

    session.add(user)
    session.commit()
    session.refresh(user)

    # Create initial permissions if provided and user is not admin
    if invite_data.permissions and not invite_data.is_admin:
        for perm_data in invite_data.permissions:
            # Handle both service permissions and contract/invoice permissions
            service_id = perm_data.get("service_id")
            resource_type = perm_data.get("resource_type")

            permission = UserServicePermission(
                id=uuid4(),
                organization_user_id=user.id,
                service_id=UUID(service_id) if service_id else None,
                resource_type=resource_type,
                can_view=perm_data.get("can_view", False),
                can_create=perm_data.get("can_create", False),
                can_update=perm_data.get("can_update", False),
                can_delete=perm_data.get("can_delete", False),
                status="active"
            )
            session.add(permission)
        session.commit()

    # Get organization details for email
    organization = session.get(Organization, current_user.organization_id)
    organization_name = organization.companyname if organization else "Organization"

    # Send invitation email
    try:
        print(f"DEBUG: Sending invitation email to {user.email}")
        print(f"DEBUG: Email API URL: {settings.EMAIL_API_URL}")
        print(f"DEBUG: Invitation token: {user.invitation_token}")

        email_sent = await email_service.send_invitation_email(
            to_email=user.email,
            inviter_name=current_user.name or current_user.email,
            organization_name=organization_name,
            invitation_token=user.invitation_token,
            language=current_user.language or "en"
        )

        print(f"DEBUG: Email sent result: {email_sent}")

        if not email_sent:
            # Log warning but don't fail the invitation
            print(f"WARNING: Failed to send invitation email to {user.email}")
    except Exception as e:
        print(f"ERROR: Exception sending invitation email: {str(e)}")

    # Log invitation
    try:
        log_activity_from_request(
            session=session,
            request=request,
            user=current_user,
            action=Action.CREATE,
            resource_type=ResourceType.USER,
            resource_id=user.id,
            details={
                "action_type": "user_invite",
                "email": user.email,
                "name": user.name,
                "is_admin": user.is_admin,
                "expires_at": user.invitation_expires_at.isoformat(),
                "invited_by": current_user.email
            }
        )
    except Exception as e:
        print(f"Failed to log invitation: {str(e)}")

    return InvitationResponse(
        id=str(user.id),
        email=user.email,
        is_admin=user.is_admin,
        invitation_token=user.invitation_token,
        invitation_expires_at=user.invitation_expires_at,
        status=user.status,
        invited_by_id=str(user.invited_by_id),
        created_at=user.created_at
    )


@router.get("/invitations/pending")
async def list_pending_invitations(
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """List all pending invitations (Admin only)"""
    rbac = RBACService(session)

    # Only admins can view pending invitations
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin users can view pending invitations"
        )

    # Get all pending invitations in the organization
    pending_invitations = session.exec(
        select(User).where(
            User.organization_id == current_user.organization_id,
            User.status == "pending"
        ).order_by(User.created_at.desc())
    ).all()

    result = []
    for invitation in pending_invitations:
        # Check if expired
        is_expired = invitation.invitation_expires_at < datetime.now(timezone.utc)

        # Get inviter details
        inviter = session.get(User, invitation.invited_by_id) if invitation.invited_by_id else None

        result.append({
            "id": str(invitation.id),
            "email": invitation.email,
            "is_admin": invitation.is_admin,
            "invitation_token": invitation.invitation_token,
            "invitation_expires_at": invitation.invitation_expires_at,
            "is_expired": is_expired,
            "invited_by": inviter.email if inviter else "Unknown",
            "invited_at": invitation.created_at
        })

    return result


@router.post("/invitations/{token}/resend")
async def resend_invitation(
    token: str,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """Resend an invitation email (Admin only) - Works for pending, inactive, or active users"""
    rbac = RBACService(session)

    # Only admins can resend invitations
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin users can resend invitations"
        )

    # Get user by token (any status - allows resending for inactive users too)
    invitation = session.exec(
        select(User).where(
            User.invitation_token == token,
            User.organization_id == current_user.organization_id
        )
    ).first()

    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found or invalid invitation token"
        )

    # Generate new token and extend expiration
    invitation.invitation_token = secrets.token_urlsafe(32)
    invitation.invitation_expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.INVITATION_EXPIRATION_HOURS)
    invitation.status = "pending"  # Set status to pending when resending invitation
    invitation.is_onboarded = False  # Reset onboarded status
    invitation.updated_at = datetime.now(timezone.utc)

    session.add(invitation)
    session.commit()
    session.refresh(invitation)

    # Get organization details for email
    organization = session.get(Organization, current_user.organization_id)
    organization_name = organization.companyname if organization else "Organization"

    # Resend invitation email
    try:
        print(f"DEBUG: Sending invitation email to {invitation.email}")
        print(f"DEBUG: Email API URL: {settings.EMAIL_API_URL}")
        print(f"DEBUG: Invitation token: {invitation.invitation_token}")

        email_sent = await email_service.send_invitation_email(
            to_email=invitation.email,
            inviter_name=current_user.name or current_user.email,
            organization_name=organization_name,
            invitation_token=invitation.invitation_token,
            language=current_user.language or "en"
        )

        print(f"DEBUG: Email sent result: {email_sent}")

        if not email_sent:
            print(f"WARNING: Failed to send invitation email to {invitation.email}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to send invitation email. Please check email service configuration."
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error sending invitation email: {str(e)}"
        )

    # Log resend
    try:
        log_activity_from_request(
            session=session,
            request=request,
            user=current_user,
            action=Action.UPDATE,
            resource_type=ResourceType.USER,
            resource_id=invitation.id,
            details={
                "action_type": "invitation_resend",
                "email": invitation.email,
                "new_token": invitation.invitation_token,
                "new_expiration": invitation.invitation_expires_at.isoformat(),
                "resent_by": current_user.email
            }
        )
    except Exception as e:
        print(f"Failed to log invitation resend: {str(e)}")

    return {
        "message": "Invitation resent successfully",
        "email": invitation.email,
        "new_token": invitation.invitation_token,
        "expires_at": invitation.invitation_expires_at
    }


@router.post("/{user_id}/resend-invitation")
async def resend_invitation_by_user_id(
    user_id: str,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """Resend invitation by user ID - For reactivating inactive users (Admin only)"""
    rbac = RBACService(session)

    # Only admins can resend invitations
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin users can resend invitations"
        )

    # Get user by ID
    user = session.exec(
        select(User).where(
            User.id == UUID(user_id),
            User.organization_id == current_user.organization_id
        )
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    # Generate new token and extend expiration
    user.invitation_token = secrets.token_urlsafe(32)
    user.invitation_expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.INVITATION_EXPIRATION_HOURS)
    user.status = "pending"  # Set status to pending when resending invitation
    user.is_onboarded = False  # Reset onboarded status
    user.updated_at = datetime.now(timezone.utc)

    session.add(user)
    session.commit()
    session.refresh(user)

    # Get organization details for email
    organization = session.get(Organization, current_user.organization_id)
    organization_name = organization.companyname if organization else "Organization"

    # Send invitation email
    try:
        print(f"DEBUG: Resending invitation email to {user.email}")
        print(f"DEBUG: Email API URL: {settings.EMAIL_API_URL}")
        print(f"DEBUG: New invitation token: {user.invitation_token}")

        email_sent = await email_service.send_invitation_email(
            to_email=user.email,
            inviter_name=current_user.name or current_user.email,
            organization_name=organization_name,
            invitation_token=user.invitation_token,
            language=current_user.language or "en"
        )

        print(f"DEBUG: Email sent result: {email_sent}")

        if not email_sent:
            print(f"WARNING: Failed to send invitation email to {user.email}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to send invitation email. Please check email service configuration."
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error sending invitation email: {str(e)}"
        )

    # Log resend
    try:
        log_activity_from_request(
            session=session,
            request=request,
            user=current_user,
            action=Action.UPDATE,
            resource_type=ResourceType.USER,
            resource_id=user.id,
            details={
                "action_type": "invitation_resend",
                "email": user.email,
                "new_token": user.invitation_token,
                "new_expiration": user.invitation_expires_at.isoformat(),
                "resent_by": current_user.email,
                "previous_status": user.status
            }
        )
    except Exception as e:
        print(f"Failed to log invitation resend: {str(e)}")

    return {
        "message": "Invitation resent successfully",
        "email": user.email,
        "new_token": user.invitation_token,
        "expires_at": user.invitation_expires_at,
        "status": user.status
    }


@router.delete("/invitations/{token}")
async def revoke_invitation(
    token: str,
    request: Request,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_auth)
):
    """Revoke a pending invitation (Admin only)"""
    rbac = RBACService(session)

    # Only admins can revoke invitations
    if not rbac.can_manage_users(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin users can revoke invitations"
        )

    # Get invitation by token
    invitation = session.exec(
        select(User).where(
            User.invitation_token == token,
            User.organization_id == current_user.organization_id,
            User.status == "pending"
        )
    ).first()

    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation not found"
        )

    # Delete the invitation (hard delete since user never activated)
    email = invitation.email
    invitation_id = invitation.id

    session.delete(invitation)
    session.commit()

    # Log revocation
    try:
        log_activity_from_request(
            session=session,
            request=request,
            user=current_user,
            action=Action.DELETE,
            resource_type=ResourceType.USER,
            resource_id=invitation_id,
            details={
                "action_type": "invitation_revoke",
                "email": email,
                "revoked_by": current_user.email
            }
        )
    except Exception as e:
        print(f"Failed to log invitation revocation: {str(e)}")

    return {"message": "Invitation revoked successfully", "email": email}