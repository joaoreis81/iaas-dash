"""
Role-based Access Control System (Legacy Wrapper)
This provides backward compatibility while using the new RBAC system
"""

from typing import List, Optional, Dict, Any
from sqlmodel import Session, select
from app.models.user import User
from app.core.rbac import RBACService


class AccessControl:
    """Legacy access control wrapper - uses new RBAC system internally"""
    
    def __init__(self, session: Session):
        self.session = session
        self.rbac = RBACService(session)
    
    def is_admin(self, user: User) -> bool:
        """Check if user is an admin (manager)"""
        return user.is_admin
    
    def get_user_accessible_organizations(self, user: User) -> List[str]:
        """Get organizations the user can access - organization-scoped only"""
        return self.rbac.get_accessible_organizations(user)
    
    def get_user_accessible_services(self, user: User) -> List[str]:
        """Get services the user can access based on their role"""
        return self.rbac.get_user_accessible_services(user)
    
    def can_access_service(self, user: User, service_id: str) -> bool:
        """Check if user can access a specific service"""
        return self.rbac.can_access_service(user, service_id)

    def filter_organizations_by_access(self, user: User, query_statement):
        """Filter organization query by user access - organization-scoped only"""
        # All users can only access their own organization
        return query_statement.where(Organization.id == user.organization_id)
    
    def get_user_permissions(self, user: User) -> Dict[str, bool]:
        """Get comprehensive user permissions based on role"""
        accessible_services = self.get_user_accessible_services(user)

        return {
            "can_manage_billing": self.rbac.can_access_billing(user),
            "can_manage_users": self.rbac.can_manage_users(user),
            "can_view_activity": True,  # All users can view activity
            "can_manage_organization": self.rbac.can_manage_organization(user),
            "can_access_all_organizations": False,  # No cross-organization access
            "can_manage_services": False,  # Service configuration is global
            "is_admin": user.is_admin,
            "is_manager": user.is_admin,  # Manager = Admin
            "is_agent": not user.is_admin,  # Agent = Non-admin
            "accessible_services": accessible_services  # List of service IDs user can access
        }


def require_service_access(service_id: str):
    """Decorator to require access to a specific service"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            # Extract user and session from function parameters
            user = kwargs.get('current_user')
            session = kwargs.get('session')
            
            if not user or not session:
                from fastapi import HTTPException
                raise HTTPException(status_code=401, detail="Authentication required")
            
            access_control = AccessControl(session)
            if not access_control.can_access_service(user, service_id):
                from fastapi import HTTPException
                raise HTTPException(status_code=403, detail="Access to service denied")
            
            return await func(*args, **kwargs)
        return wrapper
    return decorator


def require_organization_access(func):
    """Decorator to require authentication and organization membership"""
    async def wrapper(*args, **kwargs):
        # Extract user from function parameters
        user = kwargs.get('current_user')
        
        if not user:
            from fastapi import HTTPException
            raise HTTPException(status_code=401, detail="Authentication required")
        
        if not user.organization_id:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Organization membership required")
        
        return await func(*args, **kwargs)
    return wrapper