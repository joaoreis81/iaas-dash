"""
Admin Dashboard - Main Application
A comprehensive admin dashboard for email and hosting services
"""

import os
import uvicorn
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.middleware.sessions import SessionMiddleware
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.database import init_db
from app.api.v1.router import api_router
from app.api.v1.endpoints.auth import router as auth_router
from app.services.routes import router as services_router
from app.core.i18n import setup_i18n, get_translation
from app.core.dashboard_auth import require_dashboard_auth, get_current_user


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    print("🚀 Starting Admin Dashboard...")

    # ========================================================================
    # SECURITY CHECK: Prevent development mode in production
    # ========================================================================
    if settings.DEVELOPMENT_MODE_AUTH:
        if settings.ENVIRONMENT == "production":
            print("\n" + "=" * 80)
            print("🚨 FATAL ERROR: DEVELOPMENT MODE ENABLED IN PRODUCTION")
            print("=" * 80)
            print("❌ DEVELOPMENT_MODE_AUTH=true is NOT allowed in production")
            print("❌ This would create a critical security vulnerability")
            print("❌ Set DEVELOPMENT_MODE_AUTH=false in .env and restart")
            print("=" * 80 + "\n")
            import sys
            sys.exit(1)  # Force exit, refuse to start

        # If in local mode, show warnings
        print("\n" + "=" * 80)
        print("⚠️  DEVELOPMENT MODE AUTHENTICATION ENABLED")
        print("=" * 80)
        print("🔧 This mode bypasses normal security for local testing")
        print("🔧 Session cookies from Dashboard will be ignored")
        if settings.DEVELOPMENT_SESSION_ID:
            print(f"🔧 Using DEVELOPMENT_SESSION_ID: {settings.DEVELOPMENT_SESSION_ID[:20]}...")
        if settings.DEVELOPMENT_TEST_USER_EMAIL:
            print(f"🔧 Using mock user: {settings.DEVELOPMENT_TEST_USER_EMAIL}")
        print("🚨 NEVER enable this in production!")
        print("=" * 80 + "\n")

    await init_db()
    setup_i18n()
    print("✅ Application started successfully")

    yield

    # Shutdown
    print("🛑 Shutting down Admin Dashboard...")


# Create FastAPI application
# Path-based routing configuration:
# - Production (ENVIRONMENT=production): runs at /maillog-dash on main dashboard domain
# - Local (ENVIRONMENT=local): runs at root path for standalone testing
app = FastAPI(
    title="Maillog Dashboard",
    description="Email log query module for Main Dashboard",
    version="0.2.0",
    lifespan=lifespan,
    root_path="/maillog-dash" if settings.ENVIRONMENT == "production" else ""
)

# Add ProxyHeaders middleware (MUST be first to trust X-Forwarded-Proto from ingress)
# This fixes mixed content errors when behind HTTPS reverse proxy
app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=["*"])

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add Session middleware
# IMPORTANT: Use custom cookie name to avoid conflicting with Dashboard's "session" cookie
# This session is ONLY for storing user preferences (timezone, language, theme)
# Authentication uses Dashboard's "session" cookie via get_current_user()
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.COOKIE_SECRET,
    session_cookie="maillog_session",  # Custom name to avoid conflict with Dashboard auth cookie
    max_age=1209600,  # 14 days
    same_site="lax",
    https_only=False  # Set to True in production with HTTPS
)

# Get the directory where this file is located
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Mount static files (relative to this file's directory)
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")

# Setup templates (relative to this file's directory)
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

# Add custom template filters
def create_translate_filter(lang: str = "en"):
    """Create a translation filter for the specified language"""
    def translate_filter(key: str) -> str:
        return get_translation(key, lang)
    return translate_filter

# Default template setup (will be overridden in route handlers)
templates.env.filters["translate"] = create_translate_filter("en")
templates.env.globals["get_translation"] = get_translation
templates.env.globals["dashboard_url"] = settings.DASHBOARD_URL
templates.env.globals["module_base_url"] = settings.MODULE_BASE_URL.rstrip("/")

# Include API router
app.include_router(api_router, prefix="/api/v1")

# Include auth router
app.include_router(auth_router, prefix="/auth")

# Include services router
app.include_router(services_router)


def get_language_from_request_main(request: Request) -> str:
    """
    Extract language from request for main app.

    Priority order:
    1. Session (from Authorization API user preferences) - SOURCE OF TRUTH
    2. Cookie (preferred_language)
    3. Accept-Language header
    4. Default (en-US)

    Returns full language code (e.g., 'en-US', 'pt-BR')
    """
    # Check session for user language preference (from Authorization API) - PRIMARY SOURCE
    try:
        from app.core.user_preferences import UserPreferencesService
        session_lang = UserPreferencesService.get_language(request)
        if session_lang:
            # Use full language code from Authorization API (e.g., 'en-US', 'pt-BR')
            if session_lang in ['en-US', 'pt-BR']:
                return session_lang
            # Fallback: normalize old format if needed (en -> en-US, pt -> pt-BR)
            if session_lang == 'en':
                return 'en-US'
            if session_lang == 'pt':
                return 'pt-BR'
            # If it's a variant we don't support exactly, map to closest
            if session_lang.startswith('en'):
                return 'en-US'
            if session_lang.startswith('pt'):
                return 'pt-BR'
    except Exception:
        pass  # Continue with other methods if session check fails

    # Check cookie
    lang = request.cookies.get('preferred_language')
    if lang in ['en-US', 'pt-BR']:
        return lang
    # Normalize old cookie format
    if lang == 'en':
        return 'en-US'
    if lang == 'pt':
        return 'pt-BR'

    # Check Accept-Language header as fallback
    accept_lang = request.headers.get('accept-language', 'en-US')
    if accept_lang.startswith('pt'):
        return 'pt-BR'
    if accept_lang.startswith('en'):
        return 'en-US'

    return 'en-US'


@app.get("/", response_class=HTMLResponse)
@require_dashboard_auth
async def maillog_home(request: Request):
    """Maillog query page (main page of this module)"""
    from app.core.database import get_session
    from sqlmodel import Session, select
    from app.models.user import User
    from app.core.user_preferences import UserPreferencesService

    current_user_session = await get_current_user(request)

    if not current_user_session:
        return RedirectResponse("/auth/login", status_code=302)

    # Module name already extracted by dashboard_auth.py (with i18n support)
    module_name = current_user_session.get('module_name', 'Module')

    # Get full user data from database
    with next(get_session()) as session:
        user = session.exec(
            select(User).where(User.email == current_user_session["email"])
        ).first()

    # Get user timezone from session preferences
    user_timezone = UserPreferencesService.get_timezone(request)
    user_language = UserPreferencesService.get_language(request)

    # Get language from request (Authorization API is source of truth)
    lang = get_language_from_request_main(request)

    # Create a new template environment with the correct language
    current_templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))
    current_templates.env.filters["translate"] = create_translate_filter(lang)
    current_templates.env.globals["get_translation"] = get_translation
    current_templates.env.globals["dashboard_url"] = settings.DASHBOARD_URL
    current_templates.env.globals["module_base_url"] = settings.MODULE_BASE_URL.rstrip("/")

    return current_templates.TemplateResponse(
        "maillog.html",
        {
            "request": request,
            "title": "Email Log Query",
            "current_page": "maillog",
            "current_lang": lang,
            "current_user": user,
            "user_timezone": user_timezone,
            "user_language": user_language,
            "module_name": module_name
        }
    )


@app.get("/callback")
async def callback_redirect(
    request: Request,
    code: str = None,
    state: str = None,
    error: str = None,
    error_description: str = None
):
    """Handle OAuth callback - forwards to auth callback handler without losing session"""
    print(f"MAIN /callback: Forwarding to auth callback handler, Session keys={list(request.session.keys())}")
    print(f"MAIN /callback: Parameters - code={'present' if code else 'missing'}, state={state}, error={error}")
    # Import here to avoid circular dependency
    from app.api.v1.endpoints.auth import auth_callback as auth_callback_handler
    from app.core.database import get_session as get_db_session

    # Get database session
    db = next(get_db_session())
    try:
        # Call the auth callback handler directly instead of redirecting
        # This preserves the session state (oauth_state) stored in the cookie
        return await auth_callback_handler(
            request=request,
            code=code,
            state=state,
            error=error,
            error_description=error_description,
            session=db
        )
    finally:
        db.close()


@app.get("/maillog", response_class=HTMLResponse)
async def maillog_redirect(request: Request):
    """Redirect /maillog to root / (backward compatibility)"""
    return RedirectResponse("/", status_code=301)


@app.get("/permissions", response_class=HTMLResponse)
@require_dashboard_auth
async def permissions_page(request: Request):
    """Module permissions page"""
    from app.core.database import get_session
    from sqlmodel import Session, select
    from app.models.user import User
    from app.core.user_preferences import UserPreferencesService

    # Get language from request (Authorization API is source of truth)
    lang = get_language_from_request_main(request)

    current_user_session = await get_current_user(request)

    if not current_user_session:
        return RedirectResponse("/auth/login", status_code=302)

    # Module name already extracted by dashboard_auth.py (with i18n support)
    module_name = current_user_session.get('module_name', 'Module')

    # Get full user data from database
    with next(get_session()) as session:
        user = session.exec(
            select(User).where(User.email == current_user_session["email"])
        ).first()

    # Get user preferences from session
    user_timezone = UserPreferencesService.get_timezone(request)
    user_language = UserPreferencesService.get_language(request)
    user_theme = UserPreferencesService.get_theme(request)

    # Create a new template environment with the correct language
    current_templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))
    current_templates.env.filters["translate"] = create_translate_filter(lang)
    current_templates.env.globals["get_translation"] = get_translation
    current_templates.env.globals["dashboard_url"] = settings.DASHBOARD_URL
    current_templates.env.globals["module_base_url"] = settings.MODULE_BASE_URL.rstrip("/")

    return current_templates.TemplateResponse(
        "permissions.html",
        {
            "request": request,
            "title": "Module Permissions",
            "current_page": "permissions",
            "current_lang": lang,
            "current_user": user,
            "user_timezone": user_timezone,
            "user_language": user_language,
            "user_theme": user_theme,
            "module_name": module_name
        }
    )


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "version": "0.1.1"}


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info"
    )
