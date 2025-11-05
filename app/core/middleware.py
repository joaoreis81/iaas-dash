"""
Middleware for handling onboarding restrictions
"""

from fastapi import Request, HTTPException
from fastapi.responses import RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from typing import Callable
import re


class OnboardingMiddleware(BaseHTTPMiddleware):
    """
    Middleware to restrict access during onboarding process.
    Users who haven't completed onboarding can only access:
    - /onboarding page
    - /api/v1/onboarding/* endpoints
    - /auth/logout
    - /static/* assets
    - Help & Support menu items
    """

    # Routes allowed during onboarding
    ALLOWED_ONBOARDING_ROUTES = [
        "/onboarding",
        "/api/v1/onboarding/",
        "/auth/logout",
        "/auth/demo-new-user",
        "/static/",
        "/health"
    ]

    # Routes that should bypass onboarding check entirely (public/auth routes)
    BYPASS_ROUTES = [
        "/auth/login",
        "/auth/callback",
        "/auth/demo-login",
        "/callback",
        "/static/",
        "/health",
        "/docs",
        "/redoc",
        "/openapi.json"
    ]

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip middleware for bypass routes
        if self._should_bypass(request.url.path):
            return await call_next(request)

        # Get user from database session
        from app.core.keycloak import get_current_user
        user_data = None
        try:
            user_data = get_current_user(request)
        except Exception:
            # If can't get user, let the request through (will be handled by auth)
            return await call_next(request)

        # Skip middleware if user is not logged in
        if not user_data:
            return await call_next(request)

        # Check if user needs onboarding (not yet onboarded)
        is_onboarded = user_data.get("is_onboarded", False)

        if not is_onboarded:
            # User needs onboarding - restrict access
            path = request.url.path

            # Check if current route is allowed during onboarding
            if not self._is_allowed_during_onboarding(path):
                # Block access with 403 for API calls, redirect for pages
                if path.startswith("/api/"):
                    # API endpoints return 403
                    from starlette.responses import JSONResponse
                    return JSONResponse(
                        status_code=403,
                        content={
                            "detail": "Please complete onboarding first",
                            "needs_onboarding": True
                        }
                    )
                else:
                    # Page requests redirect to onboarding
                    return RedirectResponse("/onboarding", status_code=302)

        return await call_next(request)
    
    def _should_bypass(self, path: str) -> bool:
        """Check if path should bypass onboarding middleware entirely"""
        for bypass_route in self.BYPASS_ROUTES:
            if path.startswith(bypass_route):
                return True
        return False

    def _is_allowed_during_onboarding(self, path: str) -> bool:
        """Check if path is allowed during onboarding"""
        for allowed_route in self.ALLOWED_ONBOARDING_ROUTES:
            if path.startswith(allowed_route):
                return True
        return False