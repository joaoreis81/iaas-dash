"""
Dashboard Session Authentication

This module validates sessions via the Main Dashboard API instead of
directly authenticating with Keycloak.

Flow:
1. User logs into Main Dashboard (dash.intesys.io)
2. Dashboard sets session cookie on dash.intesys.io domain
3. User accesses this module (dash.intesys.io/maillog-dash)
4. Browser automatically sends session cookie (same domain)
5. Module validates session by calling Dashboard API
6. Dashboard returns user context

Cookie Name: "session" (or "session_id" for backward compatibility)
"""

import httpx
from fastapi import Request, HTTPException
from fastapi.responses import RedirectResponse
from functools import wraps
from typing import Optional, Dict, Any
from app.core.config import settings
from sqlmodel import Session, select


async def _fetch_module_name(access_token: Optional[str]) -> Optional[str]:
    """
    Fetch the localized module name from the Authorization API.

    Args:
        access_token: JWT access token from user context

    Returns:
        Localized module name or None if fetch fails
    """
    if not access_token:
        print("DASHBOARD_AUTH: No access token, cannot fetch module name")
        return None

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{settings.AUTHZ_API_URL}/api/v1/authz/modules",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=5.0
            )

            if response.status_code == 200:
                data = response.json()
                modules = data.get('modules', [])

                # Find the current module by MODULE_KEY
                for module in modules:
                    if module.get('key') == settings.MODULE_KEY:
                        module_name = module.get('name')
                        print(f"DASHBOARD_AUTH: Found module '{settings.MODULE_KEY}': {module_name}")
                        return module_name

                print(f"DASHBOARD_AUTH: Module '{settings.MODULE_KEY}' not found in user's accessible modules")
                return None
            else:
                print(f"DASHBOARD_AUTH: Failed to fetch modules, status: {response.status_code}")
                return None

    except Exception as e:
        print(f"DASHBOARD_AUTH: Error fetching module name: {str(e)}")
        return None


async def get_current_user(request: Request) -> Optional[Dict[str, Any]]:
    """
    Get current user from Dashboard session

    Returns:
        User context dict or None if not authenticated
        {
            "user_id": "uuid",
            "email": "user@example.com",
            "organization_id": "uuid",
            "is_admin": bool,
            "name": "User Name",
            "preferences": {...}
        }
    """
    # ========================================================================
    # DEVELOPMENT MODE AUTHENTICATION BYPASS
    # ========================================================================
    # ⚠️ WARNING: Only active when DEVELOPMENT_MODE_AUTH=true and ENVIRONMENT=local
    # This bypasses same-origin policy issues during local development
    if settings.DEVELOPMENT_MODE_AUTH and settings.ENVIRONMENT == "local":
        print("=" * 80)
        print("⚠️  DEVELOPMENT MODE AUTHENTICATION ACTIVE")
        print("=" * 80)
        print("🚨 WARNING: This mode bypasses normal security checks!")
        print("🚨 NEVER use in production - application will refuse to start")
        print("=" * 80)

        # Option 1: Use session ID from Dashboard (realistic testing)
        if settings.DEVELOPMENT_SESSION_ID:
            print(f"🔧 DEV MODE: Using DEVELOPMENT_SESSION_ID from .env")
            session_id = settings.DEVELOPMENT_SESSION_ID
            print(f"🔧 DEV MODE: Session ID: {session_id[:20]}...")

            # Continue with normal validation flow using this session ID
            # (will validate via Dashboard API below)

        # Option 2: Mock user (offline testing, no Dashboard needed)
        elif settings.DEVELOPMENT_TEST_USER_EMAIL:
            print(f"🔧 DEV MODE: Using mock user: {settings.DEVELOPMENT_TEST_USER_EMAIL}")
            print("🔧 DEV MODE: Skipping Dashboard API validation entirely")

            # Return mock user context (bypasses all API calls)
            mock_user = {
                "user_id": "00000000-0000-0000-0000-000000000000",
                "email": settings.DEVELOPMENT_TEST_USER_EMAIL,
                "organization_id": "00000000-0000-0000-0000-000000000000",
                "is_admin": True,  # Mock user has admin access
                "name": "Development Test User",
                "timezone": "UTC",
                "language": "en-US",
                "theme_preference": "auto",
                "access_token": None,
                "preferences": {},
                "module_name": "Email Log Query"  # Hardcoded for dev mode
            }

            # Store preferences in session
            from app.core.user_preferences import UserPreferencesService
            from datetime import datetime
            request.session[UserPreferencesService.SESSION_TIMEZONE] = mock_user["timezone"]
            request.session[UserPreferencesService.SESSION_LANGUAGE] = mock_user["language"]
            request.session[UserPreferencesService.SESSION_THEME] = mock_user["theme_preference"]
            request.session[UserPreferencesService.SESSION_UPDATED_AT] = datetime.now().isoformat()

            print(f"🔧 DEV MODE: ✅ Mock user created - bypassing all authentication")
            print("=" * 80)
            return mock_user

        else:
            print("🔧 DEV MODE: DEVELOPMENT_MODE_AUTH=true but no session ID or test user configured")
            print("🔧 DEV MODE: Set DEVELOPMENT_SESSION_ID or DEVELOPMENT_TEST_USER_EMAIL in .env")
            print("=" * 80)
            # Fall through to normal flow (will likely fail due to missing cookie)

    # ========================================================================
    # NORMAL AUTHENTICATION FLOW
    # ========================================================================

    # Try both cookie names for backward compatibility
    # If development mode set a session_id above, it will be used here
    if settings.DEVELOPMENT_MODE_AUTH and settings.DEVELOPMENT_SESSION_ID:
        session_id = settings.DEVELOPMENT_SESSION_ID  # Use dev session ID
    else:
        session_id = request.cookies.get("session") or request.cookies.get("session_id")

    if not session_id:
        print("DASHBOARD_AUTH: No session cookie found")
        print(f"DASHBOARD_AUTH: Available cookies: {list(request.cookies.keys())}")
        return None

    try:
        print(f"DASHBOARD_AUTH: Validating session via Dashboard API")
        print(f"DASHBOARD_AUTH: Dashboard URL: {settings.AUTHZ_API_URL}")

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{settings.AUTHZ_API_URL}/api/v1/authz/user-context",
                cookies={"session": session_id},  # Use "session" cookie name
                timeout=5.0
            )

            print(f"DASHBOARD_AUTH: Response status: {response.status_code}")

            if response.status_code == 200:
                user_context = response.json()
                print(f"DASHBOARD_AUTH: ✅ Session valid - User: {user_context.get('email')}")
                print(f"DASHBOARD_AUTH: 🔍 RAW API Response - Full user_context:")
                print(f"DASHBOARD_AUTH: {user_context}")

                # ========================================================================
                # NORMALIZE: Map API field names to internal field names
                # ========================================================================
                # Authorization API returns 'id' but we use 'user_id' internally
                if 'id' in user_context and 'user_id' not in user_context:
                    user_context['user_id'] = user_context['id']
                    print(f"DASHBOARD_AUTH: 📝 Normalized 'id' -> 'user_id': {user_context['user_id']}")

                # ========================================================================
                # STRICT VALIDATION: Validate all required fields exist
                # ========================================================================
                required_fields = {
                    'timezone': 'User timezone preference',
                    'language': 'User language preference',
                    'theme_preference': 'User theme preference',
                    'is_admin': 'User admin status',
                    'email': 'User email address',
                    'user_id': 'User ID',
                    'organization_id': 'Organization ID'
                }

                missing_fields = []
                for field, description in required_fields.items():
                    if field not in user_context or user_context[field] is None:
                        missing_fields.append(f"{field} ({description})")

                if missing_fields:
                    print(f"DASHBOARD_AUTH: ❌ Missing required fields from Authorization API:")
                    for field in missing_fields:
                        print(f"DASHBOARD_AUTH:    - {field}")
                    print(f"DASHBOARD_AUTH: User context keys: {list(user_context.keys())}")
                    print(f"DASHBOARD_AUTH: Cannot proceed without all required fields")
                    return None  # Force authentication failure

                # Extract preferences (NO DEFAULTS - fail-fast if missing)
                timezone = user_context['timezone']
                language = user_context['language']
                theme = user_context['theme_preference']

                print(f"DASHBOARD_AUTH: ✅ All required fields present")

                # Store preferences in session for UserPreferencesService
                from app.core.user_preferences import UserPreferencesService
                from datetime import datetime

                request.session[UserPreferencesService.SESSION_TIMEZONE] = timezone
                request.session[UserPreferencesService.SESSION_LANGUAGE] = language
                request.session[UserPreferencesService.SESSION_THEME] = theme
                request.session[UserPreferencesService.SESSION_UPDATED_AT] = datetime.now().isoformat()

                print(f"DASHBOARD_AUTH: 📍 Stored user preferences - Timezone: {timezone}, Language: {language}, Theme: {theme}")

                # ========================================================================
                # FETCH MODULE NAME: Get localized module name from Authorization API
                # ========================================================================
                module_name = await _fetch_module_name(user_context.get('access_token'))
                if module_name:
                    user_context['module_name'] = module_name
                    print(f"DASHBOARD_AUTH: 📦 Module name: {module_name}")
                else:
                    # Fallback to default name if fetch fails
                    user_context['module_name'] = 'Module'
                    print(f"DASHBOARD_AUTH: ⚠️  Could not fetch module name, using fallback: 'Module'")

                # Authentication complete - user has valid session
                print(f"DASHBOARD_AUTH: ✅ Authentication successful for {user_context.get('email')}")
                return user_context
            elif response.status_code == 401:
                print(f"DASHBOARD_AUTH: ❌ Session invalid or expired")
                return None
            else:
                print(f"DASHBOARD_AUTH: ❌ Unexpected status: {response.status_code}")
                return None

    except httpx.TimeoutException:
        print(f"DASHBOARD_AUTH: ❌ Timeout connecting to Dashboard API")
        return None
    except Exception as e:
        print(f"DASHBOARD_AUTH: ❌ Session validation error: {str(e)}")
        return None


def require_dashboard_auth(func):
    """
    Decorator: Require Dashboard session authentication

    If not authenticated, redirects to Dashboard login page.
    The login page will redirect back to this module after authentication.

    Usage:
        @app.get("/")
        @require_dashboard_auth
        async def home(request: Request):
            # User is guaranteed to be authenticated here
            user = await get_current_user(request)
            return {"user": user}
    """
    @wraps(func)
    async def wrapper(request: Request, *args, **kwargs):
        user = await get_current_user(request)

        if not user:
            print(f"DASHBOARD_AUTH: User not authenticated, redirecting to Dashboard login")

            # Store the original URL to return to after login
            original_path = str(request.url.path)
            if request.url.query:
                original_path += f"?{request.url.query}"

            # Build correct return URL based on environment
            if settings.ENVIRONMENT == "local":
                # Local development: use module's actual port
                # Module runs on its own port (8001), different from Dashboard (8000)
                return_url = f"http://dev-server:{settings.PORT}{original_path}"
            else:
                # Production: use the actual request URL (already includes /maillog-dash prefix)
                # Ingress forwards the full path, so no need to reconstruct
                return_url = str(request.url)

            from urllib.parse import quote_plus
            dashboard_login_url = f"{settings.DASHBOARD_URL}/auth/login?redirect_to={quote_plus(return_url)}"

            print(f"DASHBOARD_AUTH: Return URL: {return_url}")
            print(f"DASHBOARD_AUTH: Redirect URL: {dashboard_login_url}")

            return RedirectResponse(dashboard_login_url, status_code=302)

        return await func(request, *args, **kwargs)

    return wrapper


async def require_dashboard_api_auth(request: Request) -> Dict[str, Any]:
    """
    Dependency: Require Dashboard session authentication (for API endpoints)

    Returns user context dict if authenticated, raises HTTPException if not.
    Use this with FastAPI Depends() for API endpoints that need authentication.

    Usage:
        @router.get("/api/v1/data")
        async def get_data(user_context: dict = Depends(require_dashboard_api_auth)):
            user_id = user_context["user_id"]
            return {"data": "..."}
    """
    user = await get_current_user(request)

    if not user:
        print(f"DASHBOARD_AUTH: API auth check - no user session")
        raise HTTPException(status_code=401, detail="Authentication required")

    return user


async def get_current_user_from_db(request: Request):
    """
    Dependency: Get current user from database (for API endpoints that need User model)

    Validates session via Dashboard API, then fetches/creates User from database.
    Returns User model object if authenticated, raises HTTPException if not.

    Usage:
        @router.get("/api/v1/data")
        async def get_data(
            current_user: User = Depends(get_current_user_from_db),
            session: Session = Depends(get_session)
        ):
            return {"user_id": current_user.id}
    """
    from app.models.user import User
    from app.core.database import get_session
    from datetime import datetime

    # Get user context from Dashboard API
    user_context = await get_current_user(request)

    if not user_context:
        print(f"DASHBOARD_AUTH: get_current_user_from_db - no user session")
        raise HTTPException(status_code=401, detail="Authentication required")

    # Get user from database (or create if doesn't exist)
    db_session = next(get_session())
    try:
        user = db_session.exec(
            select(User).where(User.email == user_context["email"])
        ).first()

        if not user:
            # Create user if doesn't exist (first login)
            user = User(
                email=user_context["email"],
                sso_id=user_context.get("user_id", ""),
                name=user_context.get("name", ""),
                organization_id=user_context.get("organization_id"),
                is_admin=user_context.get("is_admin", False),
                status="active"
            )
            db_session.add(user)
            db_session.commit()
            db_session.refresh(user)
            print(f"DASHBOARD_AUTH: Created new user in database: {user.email}")
        else:
            # Update last login
            user.last_login_at = datetime.utcnow()
            db_session.add(user)
            db_session.commit()
            db_session.refresh(user)

        return user
    finally:
        db_session.close()


async def require_admin(request: Request) -> Dict[str, Any]:
    """
    Dependency: Require admin privileges

    Usage:
        @app.get("/admin")
        async def admin_page(user: dict = Depends(require_admin)):
            # user is admin
            return {"message": "Admin panel"}
    """
    user = await get_current_user(request)

    if not user:
        print(f"DASHBOARD_AUTH: Admin check - no user session")
        raise HTTPException(status_code=401, detail="Authentication required")

    if not user.get("is_admin", False):
        print(f"DASHBOARD_AUTH: Admin check - user {user.get('email')} is not admin")
        raise HTTPException(status_code=403, detail="Admin access required")

    print(f"DASHBOARD_AUTH: Admin check - user {user.get('email')} is admin ✅")
    return user


async def check_module_permission(
    request: Request,
    permission_key: str
) -> bool:
    """
    Check if user has specific permission for this module

    Args:
        request: FastAPI request
        permission_key: Permission to check (e.g., "view", "create", "admin")

    Returns:
        True if user has permission, False otherwise
    """
    # Try both cookie names for backward compatibility
    session_id = request.cookies.get("session") or request.cookies.get("session_id")

    if not session_id:
        return False

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{settings.AUTHZ_API_URL}/api/v1/authz/check",
                cookies={"session": session_id},  # Use "session" cookie name
                json={
                    "module_key": settings.MODULE_KEY,
                    "permission_key": permission_key
                },
                timeout=5.0
            )

            if response.status_code == 200:
                has_permission = response.json().get("has_permission", False)
                print(f"DASHBOARD_AUTH: Permission check - {permission_key}: {has_permission}")
                return has_permission
            return False
    except Exception as e:
        print(f"DASHBOARD_AUTH: Permission check error: {e}")
        return False
