"""
User Preferences Service

Manages user preferences (timezone, language, theme) from Authorization API.
Stores preferences in session and cookies for persistence.
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from fastapi import Request, Response
from app.services.authz_client import authz_client
import logging

logger = logging.getLogger(__name__)


class UserPreferencesService:
    """Service to manage user preferences from Authorization API"""

    # Session keys
    SESSION_TIMEZONE = 'user_timezone'
    SESSION_LANGUAGE = 'user_language'
    SESSION_THEME = 'user_theme'
    SESSION_UPDATED_AT = 'preferences_updated_at'

    # Cookie keys
    COOKIE_THEME = 'theme'
    COOKIE_LANGUAGE = 'preferred_language'

    # Default values
    DEFAULT_TIMEZONE = 'UTC'
    DEFAULT_LANGUAGE = 'en-US'
    DEFAULT_THEME = 'auto'

    # Cache duration (1 hour)
    CACHE_MAX_AGE_HOURS = 1

    @staticmethod
    async def fetch_and_store(
        request: Request,
        response: Response,
        access_token: str
    ) -> Dict[str, Any]:
        """
        Fetch user context from Authorization API and store in session/cookies.

        Args:
            request: FastAPI request object
            response: FastAPI response object (to set cookies)
            access_token: JWT access token for authz API

        Returns:
            User context dictionary with all preferences
        """
        try:
            # Fetch user context from Authorization API
            user_context = await authz_client.get_user_context(access_token)

            logger.info(f"Fetched user context for: {user_context.get('email')}")

            # Extract preferences
            timezone = user_context.get('timezone', UserPreferencesService.DEFAULT_TIMEZONE)
            language = user_context.get('language', UserPreferencesService.DEFAULT_LANGUAGE)
            theme = user_context.get('theme_preference', UserPreferencesService.DEFAULT_THEME)

            # Log what preferences are being extracted and used
            print(f"\n[USER_PREFS] ========== EXTRACTING USER PREFERENCES ==========")
            print(f"[USER_PREFS] Extracted from user context:")
            print(f"[USER_PREFS]   - Timezone: {timezone} (from: {user_context.get('timezone')}, default: {UserPreferencesService.DEFAULT_TIMEZONE})")
            print(f"[USER_PREFS]   - Language: {language} (from: {user_context.get('language')}, default: {UserPreferencesService.DEFAULT_LANGUAGE})")
            print(f"[USER_PREFS]   - Theme: {theme} (from: {user_context.get('theme_preference')}, default: {UserPreferencesService.DEFAULT_THEME})")
            print(f"[USER_PREFS] Fields NOT being used (available but ignored):")
            print(f"[USER_PREFS]   - id: {user_context.get('id')}")
            print(f"[USER_PREFS]   - name: {user_context.get('name')}")
            print(f"[USER_PREFS]   - is_admin: {user_context.get('is_admin')}")
            print(f"[USER_PREFS]   - status: {user_context.get('status')}")
            print(f"[USER_PREFS]   - organization_id: {user_context.get('organization_id')}")
            print(f"[USER_PREFS]   - organization_name: {user_context.get('organization_name')}")
            print(f"[USER_PREFS] ======================================================\n")

            # Store in session (server-side)
            request.session[UserPreferencesService.SESSION_TIMEZONE] = timezone
            request.session[UserPreferencesService.SESSION_LANGUAGE] = language
            request.session[UserPreferencesService.SESSION_THEME] = theme
            request.session[UserPreferencesService.SESSION_UPDATED_AT] = datetime.now().isoformat()

            logger.info(f"Stored preferences in session: timezone={timezone}, language={language}, theme={theme}")

            # Store in cookies (client-side)
            # Theme cookie - needed for immediate CSS application
            response.set_cookie(
                key=UserPreferencesService.COOKIE_THEME,
                value=theme,
                max_age=30 * 24 * 3600,  # 30 days
                httponly=False,  # Allow JavaScript access
                secure=False,  # Set to True in production with HTTPS
                samesite='lax'
            )

            # Language cookie - for client-side i18n
            response.set_cookie(
                key=UserPreferencesService.COOKIE_LANGUAGE,
                value=language,
                max_age=30 * 24 * 3600,  # 30 days
                httponly=False,  # Allow JavaScript access
                secure=False,  # Set to True in production with HTTPS
                samesite='lax'
            )

            logger.info(f"Set cookies: theme={theme}, language={language}")

            return user_context

        except Exception as e:
            logger.error(f"Error fetching user preferences: {str(e)}")
            # Set defaults on error
            UserPreferencesService._set_defaults(request, response)
            raise

    @staticmethod
    def _set_defaults(request: Request, response: Response):
        """Set default preferences when authz API fails"""
        request.session[UserPreferencesService.SESSION_TIMEZONE] = UserPreferencesService.DEFAULT_TIMEZONE
        request.session[UserPreferencesService.SESSION_LANGUAGE] = UserPreferencesService.DEFAULT_LANGUAGE
        request.session[UserPreferencesService.SESSION_THEME] = UserPreferencesService.DEFAULT_THEME
        request.session[UserPreferencesService.SESSION_UPDATED_AT] = datetime.now().isoformat()

        response.set_cookie(
            key=UserPreferencesService.COOKIE_THEME,
            value=UserPreferencesService.DEFAULT_THEME,
            max_age=30 * 24 * 3600,
            httponly=False,
            secure=False,
            samesite='lax'
        )

        response.set_cookie(
            key=UserPreferencesService.COOKIE_LANGUAGE,
            value=UserPreferencesService.DEFAULT_LANGUAGE,
            max_age=30 * 24 * 3600,
            httponly=False,
            secure=False,
            samesite='lax'
        )

    @staticmethod
    def get_timezone(request: Request) -> str:
        """
        Get user's timezone from session.

        Returns timezone if exists in session, raises ValueError if missing.
        Preferences should always exist after authentication (Phase 2).
        """
        timezone = request.session.get(UserPreferencesService.SESSION_TIMEZONE)
        if not timezone:
            logger.error("PREFERENCES: Timezone not found in session - authentication may have failed")
            raise ValueError("User timezone not found in session. Authentication required.")
        return timezone

    @staticmethod
    def get_language(request: Request) -> str:
        """
        Get user's language from session.

        Returns language if exists in session, raises ValueError if missing.
        Preferences should always exist after authentication (Phase 2).
        """
        language = request.session.get(UserPreferencesService.SESSION_LANGUAGE)
        if not language:
            logger.error("PREFERENCES: Language not found in session - authentication may have failed")
            raise ValueError("User language not found in session. Authentication required.")
        return language

    @staticmethod
    def get_theme(request: Request) -> str:
        """
        Get user's theme from session.

        Returns theme if exists in session, raises ValueError if missing.
        Preferences should always exist after authentication (Phase 2).
        """
        theme = request.session.get(UserPreferencesService.SESSION_THEME)
        if not theme:
            logger.error("PREFERENCES: Theme not found in session - authentication may have failed")
            raise ValueError("User theme not found in session. Authentication required.")
        return theme

    @staticmethod
    def is_expired(request: Request, max_age_hours: Optional[int] = None) -> bool:
        """
        Check if preferences are older than max_age_hours.

        Args:
            request: FastAPI request object
            max_age_hours: Maximum age in hours (default: CACHE_MAX_AGE_HOURS)

        Returns:
            True if preferences are expired or missing, False otherwise
        """
        if max_age_hours is None:
            max_age_hours = UserPreferencesService.CACHE_MAX_AGE_HOURS

        updated_at_str = request.session.get(UserPreferencesService.SESSION_UPDATED_AT)

        if not updated_at_str:
            logger.debug("No preferences timestamp found - expired")
            return True

        try:
            updated_at = datetime.fromisoformat(updated_at_str)
            age = datetime.now() - updated_at
            is_expired = age > timedelta(hours=max_age_hours)

            logger.debug(f"Preferences age: {age.total_seconds() / 3600:.2f} hours, expired: {is_expired}")

            return is_expired
        except (ValueError, TypeError) as e:
            logger.warning(f"Invalid preferences timestamp: {updated_at_str}, error: {e}")
            return True

    @staticmethod
    def exists(request: Request) -> bool:
        """Check if preferences exist in session"""
        return all([
            request.session.get(UserPreferencesService.SESSION_TIMEZONE),
            request.session.get(UserPreferencesService.SESSION_LANGUAGE),
            request.session.get(UserPreferencesService.SESSION_THEME),
            request.session.get(UserPreferencesService.SESSION_UPDATED_AT)
        ])

    @staticmethod
    async def refresh_if_needed(
        request: Request,
        response: Response,
        access_token: str,
        force: bool = False
    ) -> Optional[Dict[str, Any]]:
        """
        Refresh preferences if expired or missing.

        Args:
            request: FastAPI request object
            response: FastAPI response object
            access_token: JWT access token for authz API
            force: Force refresh even if not expired

        Returns:
            User context if refreshed, None if already fresh
        """
        if force or not UserPreferencesService.exists(request) or UserPreferencesService.is_expired(request):
            logger.info("Refreshing user preferences from authz API")
            return await UserPreferencesService.fetch_and_store(request, response, access_token)

        logger.debug("Preferences are fresh, no refresh needed")
        return None

    @staticmethod
    def get_all(request: Request) -> Dict[str, str]:
        """
        Get all preferences from session.

        Returns:
            Dictionary with timezone, language, theme
        """
        return {
            'timezone': UserPreferencesService.get_timezone(request),
            'language': UserPreferencesService.get_language(request),
            'theme': UserPreferencesService.get_theme(request)
        }

    @staticmethod
    def clear(request: Request):
        """Clear all preferences from session"""
        keys_to_clear = [
            UserPreferencesService.SESSION_TIMEZONE,
            UserPreferencesService.SESSION_LANGUAGE,
            UserPreferencesService.SESSION_THEME,
            UserPreferencesService.SESSION_UPDATED_AT
        ]

        for key in keys_to_clear:
            request.session.pop(key, None)

        logger.info("Cleared user preferences from session")
