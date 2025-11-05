"""
Keycloak Authentication Module
"""

import json
import httpx
from functools import wraps
from typing import Optional, Dict, Any
from fastapi import Request, HTTPException, Depends
from fastapi.responses import RedirectResponse
from authlib.integrations.httpx_client import AsyncOAuth2Client
from authlib.jose import jwt, JsonWebKey
from app.core.config import settings
from sqlmodel import Session


class KeycloakAuth:
    """Keycloak authentication handler"""
    
    def __init__(self):
        self.client_id = settings.KEYCLOAK_CLIENT_ID
        self.client_secret = settings.KEYCLOAK_CLIENT_SECRET
        self.base_url = settings.KEYCLOAK_BASE_URL
        self.redirect_uri = settings.KEYCLOAK_REDIRECT_URI
        self.jwks_url = settings.KEYCLOAK_JWKS_URL
        self.issuer = settings.KEYCLOAK_ISSUER
        self.introspect_url = settings.KEYCLOAK_INTROSPECT_URL
        
        # OAuth client
        self.oauth_client = AsyncOAuth2Client(
            client_id=self.client_id,
            client_secret=self.client_secret,
            authorize_url=f"{self.base_url}/protocol/openid-connect/auth",
            access_token_url=f"{self.base_url}/protocol/openid-connect/token",
        )
    
    async def get_authorization_url(
        self,
        request: Optional['Request'] = None,
        prompt: Optional[str] = None
    ) -> tuple[str, str]:
        """
        Get Keycloak authorization URL

        Args:
            request: FastAPI request object for session storage
            prompt: OAuth prompt parameter
                - "none": Silent authentication (no UI), fails if no SSO session
                - None: Normal authentication (shows login UI if needed)

        Returns:
            Tuple of (authorization_url, state)
        """
        # Build authorization URL parameters
        auth_params = {
            "redirect_uri": self.redirect_uri,
            "scope": "openid email profile"
        }

        # Add prompt parameter if specified (for silent authentication)
        if prompt is not None:
            auth_params["prompt"] = prompt

        authorization_url, state = self.oauth_client.create_authorization_url(
            url=f"{self.base_url}/protocol/openid-connect/auth",
            **auth_params
        )

        # Store state in session if request is provided
        if request:
            request.session['oauth_state'] = state
            # Store whether this is a silent auth attempt
            request.session['silent_auth'] = (prompt == "none")

        return authorization_url, state
    
    async def handle_callback(self, code: str, state: str = None, request: Optional['Request'] = None) -> Dict[str, Any]:
        """Handle OAuth callback and get tokens"""
        # Validate state if provided
        if request and state:
            stored_state = request.session.get('oauth_state')
            if not stored_state or stored_state != state:
                raise ValueError("Invalid OAuth state parameter")
            # Clear the stored state
            request.session.pop('oauth_state', None)
        
        token_response = await self.oauth_client.fetch_token(
            url=f"{self.base_url}/protocol/openid-connect/token",
            redirect_uri=self.redirect_uri,
            code=code
        )
        
        # Get user info
        user_info = await self.get_user_info(token_response["access_token"])
        
        return {
            "access_token": token_response.get("access_token"),
            "id_token": token_response.get("id_token"),
            "refresh_token": token_response.get("refresh_token"),
            "user_info": user_info
        }
    
    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        """Get user information from Keycloak"""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/protocol/openid-connect/userinfo",
                headers={"Authorization": f"Bearer {access_token}"}
            )
            response.raise_for_status()
            return response.json()
    
    async def validate_id_token(self, id_token: str) -> Dict[str, Any]:
        """Validate JWT ID token"""
        try:
            # Fetch Keycloak public keys
            async with httpx.AsyncClient() as client:
                resp = await client.get(self.jwks_url)
                jwks = resp.json()
            
            # Decode and validate token
            claims = jwt.decode(id_token, JsonWebKey.import_key_set(jwks))
            claims.validate()  # Raises if expired or invalid
            
            # Check issuer
            if claims.get("iss") != self.issuer:
                raise ValueError("Invalid issuer")
            
            return claims
        except Exception as e:
            print(f"Token validation error: {str(e)}")
            # Don't raise HTTPException here - let the calling code handle it
            raise ValueError(f"Token validation failed: {str(e)}")
    
    async def is_session_active(self, access_token: str) -> bool:
        """Check if access token is still active"""
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    self.introspect_url,
                    data={
                        "token": access_token,
                        "token_type_hint": "access_token",
                    },
                    auth=(self.client_id, self.client_secret)
                )
                data = resp.json()
                return data.get("active", False)
        except Exception:
            return False
    
    def get_logout_url(self, id_token: str) -> str:
        """Get Keycloak logout URL"""
        return (
            f"{self.base_url}/protocol/openid-connect/logout"
            f"?id_token_hint={id_token}"
            f"&post_logout_redirect_uri={settings.LOGOUT_REDIRECT}"
        )


# Global instance
keycloak_auth = KeycloakAuth()


def login_required(func):
    """Decorator to require authentication using server-side sessions"""
    @wraps(func)
    async def wrapper(request: Request, *args, **kwargs):
        from app.core.sessions import SessionService
        from app.core.database import get_session as get_db_session

        print(f"@login_required: Path={request.url.path}, Session keys={list(request.session.keys())}")

        # Get session_id from cookie
        session_id = request.session.get("session_id")
        if not session_id:
            print(f"@login_required: No session_id in cookie, redirecting to login")
            # Store the original URL the user wanted to access
            original_path = str(request.url.path)
            if request.url.query:
                original_path += f"?{request.url.query}"
            request.session['next_url'] = original_path
            return RedirectResponse("/auth/login", status_code=302)

        # Get server-side session
        db = next(get_db_session())
        try:
            user_session = SessionService.get_session(db, session_id)

            if not user_session:
                print(f"@login_required: Server-side session not found or expired, redirecting to login")
                # Store the original URL before clearing session
                original_path = str(request.url.path)
                if request.url.query:
                    original_path += f"?{request.url.query}"
                request.session.clear()
                request.session['next_url'] = original_path
                return RedirectResponse("/auth/login", status_code=302)

            # Skip validation for demo tokens
            if user_session.id_token != "demo-id-token" and user_session.access_token != "demo-token":
                try:
                    # Validate ID token
                    await keycloak_auth.validate_id_token(user_session.id_token)

                    # Check if session is still active
                    if not await keycloak_auth.is_session_active(user_session.access_token):
                        print("Session is no longer active")
                        SessionService.delete_session(db, session_id)
                        # Store the original URL before clearing session
                        original_path = str(request.url.path)
                        if request.url.query:
                            original_path += f"?{request.url.query}"
                        request.session.clear()
                        request.session['next_url'] = original_path
                        return RedirectResponse("/auth/login", status_code=302)

                except Exception as e:
                    print(f"Authentication validation failed: {str(e)}")
                    SessionService.delete_session(db, session_id)
                    # Store the original URL before clearing session
                    original_path = str(request.url.path)
                    if request.url.query:
                        original_path += f"?{request.url.query}"
                    request.session.clear()
                    request.session['next_url'] = original_path
                    return RedirectResponse("/auth/login", status_code=302)

            return await func(request, *args, **kwargs)
        finally:
            db.close()

    return wrapper


def get_current_user(request: Request) -> Optional[Dict[str, Any]]:
    """Get current user from server-side session"""
    from app.core.sessions import SessionService
    from app.core.database import get_session as get_db_session

    session_id = request.session.get("session_id")
    if not session_id:
        return None

    db = next(get_db_session())
    try:
        return SessionService.get_user_from_session(db, session_id)
    finally:
        db.close()


def get_user_keycloak_id(request: Request) -> Optional[str]:
    """Get current user's Keycloak ID (SSO ID) from server-side session"""
    from app.core.sessions import SessionService
    from app.core.database import get_session as get_db_session

    session_id = request.session.get("session_id")
    if not session_id:
        return None

    db = next(get_db_session())
    try:
        user_session = SessionService.get_session(db, session_id)
        if user_session:
            # Get the user's sso_id from the database
            from app.models.user import DashboardUser
            user = db.get(DashboardUser, user_session.user_id)
            return user.sso_id if user else None
        return None
    finally:
        db.close()