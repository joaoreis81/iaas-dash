"""
Module Permissions API Endpoints
API endpoints for modules and permissions from the Authorization API
"""

from fastapi import APIRouter, Depends, Request, HTTPException
from app.core.auth import require_auth
from app.core.database import get_session as get_db_session
from app.core.sessions import SessionService
from app.models.user import User
from app.services.authz_client import authz_client
import httpx
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/debug")
async def debug_permissions(
    request: Request,
    current_user: User = Depends(require_auth)
):
    """
    Debug endpoint to troubleshoot authorization API integration
    """
    try:
        # Get session_id from cookie
        session_id = request.session.get("session_id")
        if not session_id:
            raise HTTPException(status_code=401, detail="No session found")

        # Get server-side session
        db = next(get_db_session())
        try:
            user_session = SessionService.get_session(db, session_id)

            if not user_session or not user_session.access_token:
                raise HTTPException(status_code=401, detail="No valid session found")

            debug_info = {
                "authz_api_url": authz_client.base_url,
                "access_token_present": bool(user_session.access_token),
                "access_token_preview": user_session.access_token[:50] + "..." if user_session.access_token else None,
                "endpoints_tested": {}
            }

            # Test each endpoint
            try:
                user_context = await authz_client.get_user_context(user_session.access_token)
                debug_info["endpoints_tested"]["user_context"] = {
                    "status": "success",
                    "data": user_context
                }
            except Exception as e:
                debug_info["endpoints_tested"]["user_context"] = {
                    "status": "error",
                    "error": str(e)
                }

            try:
                modules = await authz_client.get_accessible_modules(user_session.access_token)
                debug_info["endpoints_tested"]["modules"] = {
                    "status": "success",
                    "count": len(modules.get("modules", [])),
                    "data": modules
                }
            except Exception as e:
                debug_info["endpoints_tested"]["modules"] = {
                    "status": "error",
                    "error": str(e)
                }

            return {"status": "success", "debug_info": debug_info}

        finally:
            db.close()

    except Exception as e:
        logger.error(f"Debug error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Debug error: {str(e)}")


@router.get("/user-context")
async def get_user_context(
    request: Request,
    current_user: User = Depends(require_auth)
):
    """
    Get extended user information from Authorization API

    Returns user context including:
    - Basic info: id, email, name, is_admin, status
    - Preferences: timezone, language, theme_preference
    - Organization: organization_id, organization_name
    """
    try:
        # Get session_id from cookie
        session_id = request.session.get("session_id")
        if not session_id:
            raise HTTPException(status_code=401, detail="No session found")

        # Get server-side session
        db = next(get_db_session())
        try:
            user_session = SessionService.get_session(db, session_id)

            if not user_session or not user_session.access_token:
                raise HTTPException(status_code=401, detail="No valid session found")

            # Call authorization API to get user context
            user_context = await authz_client.get_user_context(user_session.access_token)

            logger.info(f"Successfully fetched user context for user: {user_context.get('email')}")
            return {"status": "success", "user": user_context}

        finally:
            db.close()

    except httpx.HTTPStatusError as e:
        logger.error(f"Authorization API error: {e.response.status_code} - {e.response.text}")
        raise HTTPException(
            status_code=e.response.status_code,
            detail=f"Authorization API error: {e.response.text}"
        )
    except Exception as e:
        logger.error(f"Error fetching user context: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error fetching user context: {str(e)}")


@router.get("/preferences/verify")
async def verify_preferences(
    request: Request,
    current_user: User = Depends(require_auth)
):
    """
    Verify user preferences from both Authorization API and local session/cookies.
    This endpoint helps debug and verify that preferences are being applied correctly.

    Returns comparison between:
    - Authorization API (source of truth)
    - Session (server-side cache)
    - Cookies (client-side)
    """
    try:
        from app.core.user_preferences import UserPreferencesService

        # Get session_id from cookie
        session_id = request.session.get("session_id")
        if not session_id:
            raise HTTPException(status_code=401, detail="No session found")

        # Get server-side session
        db = next(get_db_session())
        try:
            user_session = SessionService.get_session(db, session_id)

            if not user_session or not user_session.access_token:
                raise HTTPException(status_code=401, detail="No valid session found")

            # Fetch fresh data from Authorization API (source of truth)
            authz_context = await authz_client.get_user_context(user_session.access_token)

            # Get preferences from session (cached)
            session_prefs = UserPreferencesService.get_all(request)

            # Get preferences from cookies
            cookie_theme = request.cookies.get('theme')
            cookie_language = request.cookies.get('language')

            # Check if preferences are expired
            preferences_expired = UserPreferencesService.is_expired(request)
            preferences_exist = UserPreferencesService.exists(request)

            # Get timestamp
            updated_at = request.session.get(UserPreferencesService.SESSION_UPDATED_AT)

            return {
                "status": "success",
                "source_of_truth": {
                    "source": "Authorization API",
                    "timezone": authz_context.get('timezone'),
                    "language": authz_context.get('language'),
                    "theme": authz_context.get('theme_preference')
                },
                "session_cache": {
                    "source": "Session (server-side)",
                    "timezone": session_prefs['timezone'],
                    "language": session_prefs['language'],
                    "theme": session_prefs['theme'],
                    "updated_at": updated_at,
                    "exists": preferences_exist,
                    "expired": preferences_expired
                },
                "cookies": {
                    "source": "Cookies (client-side)",
                    "theme": cookie_theme,
                    "language": cookie_language
                },
                "in_sync": {
                    "timezone": authz_context.get('timezone') == session_prefs['timezone'],
                    "language": authz_context.get('language') == session_prefs['language'],
                    "theme": authz_context.get('theme_preference') == session_prefs['theme']
                },
                "recommendation": (
                    "✅ All preferences are in sync"
                    if all([
                        authz_context.get('timezone') == session_prefs['timezone'],
                        authz_context.get('language') == session_prefs['language'],
                        authz_context.get('theme_preference') == session_prefs['theme']
                    ])
                    else "⚠️ Preferences are out of sync - refresh recommended"
                )
            }

        finally:
            db.close()

    except Exception as e:
        logger.error(f"Error verifying preferences: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error verifying preferences: {str(e)}")


@router.get("/modules")
async def get_accessible_modules(
    request: Request,
    current_user: User = Depends(require_auth)
):
    """
    Get all accessible modules from the Authorization API
    Always includes extended user context in response
    """
    try:
        # Get session_id from cookie
        session_id = request.session.get("session_id")
        if not session_id:
            logger.error("No session_id found in cookie")
            raise HTTPException(status_code=401, detail="No session found")

        logger.debug(f"Session ID: {session_id}")

        # Get server-side session
        db = next(get_db_session())
        try:
            user_session = SessionService.get_session(db, session_id)

            if not user_session:
                logger.error(f"Server-side session not found for session_id: {session_id}")
                raise HTTPException(status_code=401, detail="No valid session found")

            if not user_session.access_token:
                logger.error("No access_token in session")
                raise HTTPException(status_code=401, detail="No access token in session")

            logger.debug(f"Access token found (first 20 chars): {user_session.access_token[:20]}...")
            logger.debug(f"Calling authz API at: {authz_client.base_url}/modules")

            # Call authorization API - always includes user context
            result = await authz_client.get_accessible_modules(user_session.access_token)

            # Debug logging to see what we're getting
            logger.info(f"Authz API returned type: {type(result)}")
            logger.info(f"Authz API returned content (first 500 chars): {str(result)[:500]}")

            # Handle both response formats for compatibility
            if isinstance(result, dict):
                # Expected format: {"modules": [...], "user": {...}}
                logger.info(f"Successfully fetched {len(result.get('modules', []))} modules with user context")
                return {"status": "success", **result}
            elif isinstance(result, list):
                # Backward compatibility: if authz API returns just a list
                logger.warning(f"Authz API returned bare list instead of dict with user context")
                return {"status": "success", "modules": result, "user": None}
            else:
                logger.error(f"Unexpected response type from authz API: {type(result)}")
                raise HTTPException(status_code=500, detail=f"Unexpected response format from authz API")

        finally:
            db.close()

    except httpx.HTTPStatusError as e:
        logger.error(f"Authorization API HTTP error: {e.response.status_code}")
        logger.error(f"Response body: {e.response.text}")
        raise HTTPException(
            status_code=e.response.status_code,
            detail=f"Authorization API error: {e.response.text}"
        )
    except httpx.RequestError as e:
        logger.error(f"Authorization API connection error: {str(e)}")
        raise HTTPException(
            status_code=503,
            detail=f"Cannot connect to authorization API: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Error fetching modules: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching modules: {str(e)}")


@router.get("/modules/{module_key}")
async def get_module_permissions(
    module_key: str,
    request: Request,
    current_user: User = Depends(require_auth)
):
    """
    Get all permissions for a specific module from the Authorization API
    Always includes extended user context in response

    Args:
        module_key: Module identifier (e.g., "email_log_tool")
    """
    try:
        # Get session_id from cookie
        session_id = request.session.get("session_id")
        if not session_id:
            raise HTTPException(status_code=401, detail="No session found")

        # Get server-side session
        db = next(get_db_session())
        try:
            user_session = SessionService.get_session(db, session_id)

            if not user_session or not user_session.access_token:
                raise HTTPException(status_code=401, detail="No valid session found")

            # Call authorization API - always includes user context
            result = await authz_client.get_module_permissions(
                user_session.access_token,
                module_key
            )

            # Debug logging to see what we're getting
            logger.info(f"Authz API returned type: {type(result)}")
            logger.info(f"Authz API returned content: {result}")

            # Handle both response formats for compatibility
            if isinstance(result, dict):
                # Expected format: {"permissions": [...], "user": {...}}
                logger.info(f"Successfully fetched permissions for {module_key} with user context")
                return {"status": "success", **result}
            elif isinstance(result, list):
                # Backward compatibility: if authz API returns just a list
                logger.warning(f"Authz API returned bare list instead of dict with user context")
                return {"status": "success", "permissions": result, "user": None}
            else:
                logger.error(f"Unexpected response type from authz API: {type(result)}")
                raise HTTPException(status_code=500, detail=f"Unexpected response format from authz API")

        finally:
            db.close()

    except httpx.HTTPStatusError as e:
        logger.error(f"Authorization API error: {e.response.status_code} - {e.response.text}")
        raise HTTPException(
            status_code=e.response.status_code,
            detail=f"Authorization API error: {e.response.text}"
        )
    except Exception as e:
        logger.error(f"Error fetching permissions: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching permissions: {str(e)}")


@router.post("/check")
async def check_permission(
    request: Request,
    current_user: User = Depends(require_auth)
):
    """
    Check a single permission
    Always includes extended user context in response
    """
    try:
        # Get request body
        body = await request.json()
        module_key = body.get("module_key")
        permission_key = body.get("permission_key")
        resource_context = body.get("resource_context")

        if not module_key or not permission_key:
            raise HTTPException(
                status_code=400,
                detail="module_key and permission_key are required"
            )

        # Get session_id from cookie
        session_id = request.session.get("session_id")
        if not session_id:
            raise HTTPException(status_code=401, detail="No session found")

        # Get server-side session
        db = next(get_db_session())
        try:
            user_session = SessionService.get_session(db, session_id)

            if not user_session or not user_session.access_token:
                raise HTTPException(status_code=401, detail="No valid session found")

            # Call authorization API - always includes user context
            result = await authz_client.check_permission(
                user_session.access_token,
                module_key,
                permission_key,
                resource_context
            )

            # Response format: {"allowed": bool, "reason": str, "resource_scope": dict, "user": {...}}
            return {"status": "success", "result": result}

        finally:
            db.close()

    except httpx.HTTPStatusError as e:
        logger.error(f"Authorization API error: {e.response.status_code} - {e.response.text}")
        raise HTTPException(
            status_code=e.response.status_code,
            detail=f"Authorization API error: {e.response.text}"
        )
    except Exception as e:
        logger.error(f"Error checking permission: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error checking permission: {str(e)}")
