"""
Role-Based Access Control (RBAC) System
Simplified permissions based on Keycloak is_admin flag
"""

from typing import List, Optional, Dict, Any
from enum import Enum
from sqlmodel import Session, select
from fastapi import HTTPException, status

from app.models.user import User


class Permission(str, Enum):
    """System permissions"""
    # Organization management
    MANAGE_ORGANIZATION = "manage_organization"
    VIEW_ORGANIZATION = "view_organization"
    
    # User management
    MANAGE_USERS = "manage_users"
    VIEW_USERS = "view_users"
    
    # Service access
    ACCESS_ALL_SERVICES = "access_all_services"
    ACCESS_SPECIFIC_SERVICES = "access_specific_services"
    
    # Billing and contracts
    ACCESS_BILLING = "access_billing"
    MANAGE_BILLING = "manage_billing"
    
    # General permissions
    READ_ONLY = "read_only"


# Admin permissions - all system permissions
ADMIN_PERMISSIONS = [
    Permission.MANAGE_ORGANIZATION,
    Permission.VIEW_ORGANIZATION,
    Permission.MANAGE_USERS,
    Permission.VIEW_USERS,
    Permission.ACCESS_ALL_SERVICES,
    Permission.ACCESS_BILLING,
    Permission.MANAGE_BILLING,
]

# Limited user base permissions (always granted)
LIMITED_USER_BASE_PERMISSIONS = [
    Permission.VIEW_ORGANIZATION,
    Permission.VIEW_USERS,
]


class RBACService:
    """Role-Based Access Control Service - Simplified"""

    def __init__(self, session: Session):
        self.session = session

    def get_user_permissions(self, user: User) -> List[Permission]:
        """Get all permissions for a user based on is_admin flag"""
        if not user.organization_id:
            return []  # User not linked to organization

        # Admin users get all permissions
        if user.is_admin:
            return ADMIN_PERMISSIONS.copy()

        # Regular users get base permissions
        return LIMITED_USER_BASE_PERMISSIONS.copy()

    def user_has_permission(self, user: User, permission: Permission) -> bool:
        """Check if user has a specific permission"""
        user_permissions = self.get_user_permissions(user)
        return permission in user_permissions

    def require_permission(self, user: User, permission: Permission):
        """Require user to have a specific permission, raise exception if not"""
        if not self.user_has_permission(user, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission '{permission.value}' required"
            )

    def can_manage_organization(self, user: User) -> bool:
        """Check if user can manage organization settings"""
        return user.is_admin

    def can_manage_users(self, user: User) -> bool:
        """Check if user can manage other users"""
        return user.is_admin

    def can_access_billing(self, user: User) -> bool:
        """Check if user can access billing information"""
        return user.is_admin
    
    def get_accessible_organizations(self, user: User) -> List[str]:
        """Get list of organization IDs the user can access"""
        if user.organization_id:
            return [str(user.organization_id)]
        return []

    def is_organization_manager(self, user: User) -> bool:
        """Check if user is an admin"""
        return user.is_admin