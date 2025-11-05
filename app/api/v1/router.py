"""
Main API Router

This router includes all API endpoints for the application.
New service modules can be added here by importing and including their routers.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    users,
    maillog,
    permissions,
    domain_permissions
)

# Create main API router
api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(
    users.router,
    prefix="/users",
    tags=["users"]
)

api_router.include_router(
    maillog.router,
    prefix="/maillog",
    tags=["maillog"]
)

api_router.include_router(
    permissions.router,
    prefix="/permissions",
    tags=["permissions"]
)

api_router.include_router(
    domain_permissions.router,
    prefix="/domain-permissions",
    tags=["domain-permissions"]
)

# NOTE: Service-specific endpoints (like domains, hosting, etc.)
# should be added here when new modules are integrated

