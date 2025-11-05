"""
Authentication and Authorization Module
Mock Keycloak integration with JWT validation
"""

import jwt
import secrets
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from fastapi import HTTPException, status, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlmodel import Session, select

from app.core.config import settings
from app.core.database import get_session
from app.models.user import User


# Security scheme
security = HTTPBearer(auto_error=False)


class AuthenticationError(HTTPException):
    """Authentication error exception"""
    def __init__(self, detail: str = "Authentication failed"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"},
        )


class AuthorizationError(HTTPException):
    """Authorization error exception"""
    def __init__(self, detail: str = "Insufficient permissions"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
        )


class MockKeycloakClient:
    """Mock Keycloak client for development"""
    
    def __init__(self):
        self.secret_key = settings.SECRET_KEY
        self.algorithm = settings.ALGORITHM
        
        # Mock users for development
        self.mock_users = {
            "admin@example.com": {
                "id": "user_admin",
                "email": "admin@example.com",
                "keycloak_id": "kc_admin_123",
                "first_name": "Admin",
                "last_name": "User",
                "organization_id": "org_default",
                "roles": ["admin"],
                "is_active": True
            },
            "user@example.com": {
                "id": "user_demo",
                "email": "user@example.com",
                "keycloak_id": "kc_user_456",
                "first_name": "Demo",
                "last_name": "User",
                "organization_id": "org_default",
                "roles": ["user"],
                "is_active": True
            }
        }
    
    def create_access_token(self, user_data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
        """Create JWT access token"""
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        
        to_encode = {
            "sub": user_data["email"],
            "user_id": user_data["id"],
            "keycloak_id": user_data["keycloak_id"],
            "organization_id": user_data["organization_id"],
            "roles": user_data["roles"],
            "exp": expire,
            "iat": datetime.utcnow(),
            "iss": "admin-dashboard-mock",
            "aud": "admin-dashboard"
        }
        
        return jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
    
    def verify_token(self, token: str) -> Dict[str, Any]:
        """Verify JWT token"""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            
            # Check if token is expired
            if datetime.utcnow() > datetime.fromtimestamp(payload["exp"]):
                raise AuthenticationError("Token has expired")
            
            return payload
        except jwt.InvalidTokenError:
            raise AuthenticationError("Invalid token")
    
    def authenticate_user(self, email: str, password: str) -> Optional[Dict[str, Any]]:
        """Mock user authentication"""
        user = self.mock_users.get(email)
        if user and user["is_active"]:
            # In a real implementation, verify password hash
            # For demo purposes, accept any password
            return user
        return None
    
    def get_user_by_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Get user data from token"""
        try:
            payload = self.verify_token(token)
            email = payload.get("sub")
            return self.mock_users.get(email)
        except AuthenticationError:
            return None


# Global mock Keycloak client
keycloak_client = MockKeycloakClient()


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    session: Session = Depends(get_session)
) -> Optional[User]:
    """Get current authenticated user from session or token"""

    # First try session-based auth (for frontend templates)
    try:
        from app.core.keycloak import get_current_user as get_session_user
        session_user = get_session_user(request)

        if session_user and session_user.get("email"):
            # Get user from database by email
            from sqlmodel import select
            statement = select(User).where(User.email == session_user["email"])
            user = session.exec(statement).first()

            if user and user.status == "active":
                return user
    except Exception:
        pass

    # Fallback to token-based auth (for API calls with Bearer tokens)
    if credentials:
        try:
            # Verify token
            payload = keycloak_client.verify_token(credentials.credentials)
            user_id = payload.get("user_id")

            if user_id:
                # Get user from database
                user = session.get(User, user_id)
                if user and user.status == "active":
                    return user
        except AuthenticationError:
            pass

    return None


def require_auth(
    current_user: Optional[User] = Depends(get_current_user)
) -> User:
    """Require authentication"""
    if not current_user:
        raise AuthenticationError("Authentication required")
    return current_user


def require_role(required_role: str):
    """Require specific role"""
    def role_checker(current_user: User = Depends(require_auth)) -> User:
        # In a real implementation, check user roles from database
        # For demo purposes, assume admin users have all roles
        if current_user.email == "admin@example.com":
            return current_user
        
        # Check if user has required role (mock implementation)
        user_roles = ["user"]  # Default role
        if current_user.email == "admin@example.com":
            user_roles.append("admin")
        
        if required_role not in user_roles:
            raise AuthorizationError(f"Role '{required_role}' required")
        
        return current_user
    
    return role_checker


def require_organization_access(organization_id: str):
    """Require access to specific organization"""
    def org_checker(current_user: User = Depends(require_auth)) -> User:
        if str(current_user.organization_id) != organization_id:
            raise AuthorizationError("Access to organization denied")
        return current_user

    return org_checker


class AuthMiddleware:
    """Authentication middleware"""
    
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            request = Request(scope, receive)
            
            # Skip auth for public endpoints
            public_paths = ["/", "/health", "/docs", "/redoc", "/openapi.json"]
            if request.url.path in public_paths:
                await self.app(scope, receive, send)
                return
            
            # Skip auth for static files
            if request.url.path.startswith("/static/"):
                await self.app(scope, receive, send)
                return
            
            # Extract token from Authorization header
            auth_header = request.headers.get("authorization")
            if auth_header and auth_header.startswith("Bearer "):
                token = auth_header.split(" ")[1]
                try:
                    # Verify token and add user info to request state
                    payload = keycloak_client.verify_token(token)
                    scope["user"] = payload
                except AuthenticationError:
                    pass
        
        await self.app(scope, receive, send)


def create_demo_token(email: str = "admin@example.com") -> str:
    """Create demo token for testing"""
    user_data = keycloak_client.mock_users.get(email)
    if not user_data:
        raise ValueError(f"Demo user {email} not found")
    
    return keycloak_client.create_access_token(user_data)


def get_user_permissions(user: User) -> Dict[str, bool]:
    """Get user permissions"""
    # Mock permissions based on user email or is_admin flag
    if user.is_admin or user.email == "admin@example.com":
        return {
            "can_manage_domains": True,
            "can_manage_email": True,
            "can_manage_compute": True,
            "can_manage_transactional": True,
            "can_manage_billing": True,
            "can_manage_users": True,
            "can_view_activity": True,
            "can_manage_organization": True
        }
    else:
        return {
            "can_manage_domains": True,
            "can_manage_email": True,
            "can_manage_compute": True,
            "can_manage_transactional": True,
            "can_manage_billing": False,
            "can_manage_users": False,
            "can_view_activity": True,
            "can_manage_organization": False
        }


def check_permission(permission: str):
    """Check if user has specific permission"""
    def permission_checker(current_user: User = Depends(require_auth)) -> User:
        permissions = get_user_permissions(current_user)
        if not permissions.get(permission, False):
            raise AuthorizationError(f"Permission '{permission}' required")
        return current_user
    
    return permission_checker


# Utility functions for templates
def get_current_user_context(request: Request) -> Optional[Dict[str, Any]]:
    """Get current user context for templates"""
    user_data = getattr(request.state, "user", None)
    if user_data:
        return {
            "id": user_data.get("user_id"),
            "email": user_data.get("sub"),
            "organization_id": user_data.get("organization_id"),
            "roles": user_data.get("roles", [])
        }
    return None


def is_authenticated(request: Request) -> bool:
    """Check if request is authenticated"""
    return hasattr(request.state, "user") and request.state.user is not None

