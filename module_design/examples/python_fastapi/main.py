"""
External Module - FastAPI Integration Example
Purpose: Complete working example of integrating the module_design system

Features:
- Session-based authentication via Main Dashboard API
- Theme preference management (cookies)
- Language preference management (cookies)
- Server-side i18n with JSON translation files
- Dark mode support (Tailwind CSS)
- HTMX integration
- Protected routes with session validation

Requirements:
- Python 3.11+
- FastAPI
- Jinja2
- httpx (async HTTP client)

Setup:
1. Copy all module_design files to your project
2. Install dependencies: pip install -r requirements.txt
3. Create locales/ directory with en-US.json and pt-BR.json
4. Update MAIN_DASHBOARD_URL with your dashboard URL
5. Run: uvicorn main:app --reload
"""

from fastapi import FastAPI, Request, Response, Depends, Cookie
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
import httpx
import json
from typing import Optional
from pathlib import Path

# ============================================================================
# CONFIGURATION
# ============================================================================

MAIN_DASHBOARD_URL = "http://localhost:8000"  # Update with your dashboard URL
MODULE_KEY = "your_module_key"  # Your module identifier (from dashboard)
SECRET_KEY = "your-secret-key-change-in-production"  # Change in production
DEBUG = True

# ============================================================================
# APP INITIALIZATION
# ============================================================================

app = FastAPI(title="External Module Example", debug=DEBUG)

# Session middleware for cookie management
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

# Static files (CSS, JS, images)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Templates
templates = Jinja2Templates(directory="templates")

# ============================================================================
# I18N SYSTEM (Translation)
# ============================================================================

def load_translations(language: str) -> dict:
    """Load translation file for specified language"""
    locale_path = Path("locales") / f"{language}.json"
    if not locale_path.exists():
        locale_path = Path("locales") / "en-US.json"  # Fallback

    with open(locale_path, "r", encoding="utf-8") as f:
        return json.load(f)

def translate(key: str, language: str, **replacements) -> str:
    """
    Translate a key to the target language

    Args:
        key: Dot-notation key (e.g., "dashboard.welcome")
        language: Language code (e.g., "en-US", "pt-BR")
        **replacements: Placeholder replacements (e.g., name="John")

    Returns:
        Translated string with placeholders replaced
    """
    translations = load_translations(language)
    keys = key.split(".")
    value = translations

    try:
        for k in keys:
            value = value[k]

        # Replace placeholders {name} with values
        for placeholder, replacement in replacements.items():
            value = value.replace(f"{{{placeholder}}}", str(replacement))

        return value
    except (KeyError, TypeError):
        return key  # Return key if translation not found

# Jinja2 custom filter
def translate_filter(key: str, **kwargs) -> str:
    """Jinja2 filter for translations"""
    language = kwargs.get('language', 'en-US')
    return translate(key, language, **kwargs)

templates.env.filters['translate'] = translate_filter

# ============================================================================
# PREFERENCE MANAGEMENT (Theme & Language)
# ============================================================================

def get_preferred_language(request: Request) -> str:
    """Get user's preferred language from cookie or Accept-Language header"""
    # Priority: cookie > Accept-Language header > default
    preferred_language = request.cookies.get("preferred_language")

    if not preferred_language:
        accept_language = request.headers.get("Accept-Language", "en-US")
        preferred_language = accept_language.split(",")[0].strip()

    # Normalize to supported languages
    if preferred_language.startswith("pt"):
        return "pt-BR"
    return "en-US"

def get_preferred_theme(request: Request) -> str:
    """Get user's preferred theme from cookie"""
    return request.cookies.get("preferred_theme", "auto")

# ============================================================================
# AUTHENTICATION MIDDLEWARE
# ============================================================================

async def validate_session(request: Request) -> Optional[dict]:
    """
    Validate session with Main Dashboard API

    Returns:
        User context dict if session is valid, None otherwise
    """
    session_id = request.cookies.get("session_id")

    if not session_id:
        return None

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{MAIN_DASHBOARD_URL}/api/v1/authz/user-context",
                cookies={"session_id": session_id},
                timeout=5.0
            )

            if response.status_code == 200:
                return response.json()
            else:
                return None
    except Exception as e:
        print(f"Session validation error: {e}")
        return None

async def require_auth(request: Request) -> dict:
    """
    Dependency: Require valid authentication
    Redirects to Main Dashboard login if not authenticated
    """
    user_context = await validate_session(request)

    if not user_context:
        # Redirect to Main Dashboard login
        return RedirectResponse(
            url=f"{MAIN_DASHBOARD_URL}/auth/login?redirect_uri={request.url}",
            status_code=302
        )

    return user_context

# ============================================================================
# PERMISSION CHECK (Optional)
# ============================================================================

async def check_permission(
    request: Request,
    permission_key: str
) -> bool:
    """
    Check if user has specific permission for this module

    Args:
        request: FastAPI request object
        permission_key: Permission to check (e.g., "view", "create", "admin")

    Returns:
        True if user has permission, False otherwise
    """
    session_id = request.cookies.get("session_id")

    if not session_id:
        return False

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{MAIN_DASHBOARD_URL}/api/v1/authz/check",
                cookies={"session_id": session_id},
                json={
                    "module_key": MODULE_KEY,
                    "permission_key": permission_key
                },
                timeout=5.0
            )

            if response.status_code == 200:
                result = response.json()
                return result.get("has_permission", False)
            else:
                return False
    except Exception as e:
        print(f"Permission check error: {e}")
        return False

# ============================================================================
# ROUTES
# ============================================================================

@app.get("/", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    user: dict = Depends(require_auth)
):
    """Dashboard home page"""
    language = get_preferred_language(request)
    theme = get_preferred_theme(request)

    # Example data
    stats = {
        "total_services": 42,
        "active_users": 128,
        "revenue": "24,500",
        "pending_tasks": 7
    }

    recent_services = [
        {"id": 1, "name": "Service A", "is_active": True, "type": "API"},
        {"id": 2, "name": "Service B", "is_active": False, "type": "Web"},
    ]

    recent_activity = [
        {"description": "User John created Service C", "timestamp": "2 hours ago"},
        {"description": "Service B was deactivated", "timestamp": "5 hours ago"},
    ]

    return templates.TemplateResponse(
        "dashboard_example.html",
        {
            "request": request,
            "user": user,
            "language": language,
            "theme": theme,
            "stats": stats,
            "recent_services": recent_services,
            "recent_activity": recent_activity
        }
    )

@app.get("/services", response_class=HTMLResponse)
async def services(
    request: Request,
    user: dict = Depends(require_auth)
):
    """Services listing page"""
    language = get_preferred_language(request)
    theme = get_preferred_theme(request)

    # Check permission
    has_view_permission = await check_permission(request, "view")

    if not has_view_permission:
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "error": "You don't have permission to view services",
                "language": language,
                "theme": theme
            }
        )

    # Fetch services (example)
    services = [
        {"id": 1, "name": "Service A", "is_active": True, "type": "API"},
        {"id": 2, "name": "Service B", "is_active": False, "type": "Web"},
    ]

    return templates.TemplateResponse(
        "services.html",
        {
            "request": request,
            "user": user,
            "services": services,
            "language": language,
            "theme": theme
        }
    )

# ============================================================================
# PREFERENCE API ENDPOINTS
# ============================================================================

@app.post("/api/preferences/theme")
async def update_theme(request: Request):
    """Update theme preference (cookie-based)"""
    data = await request.json()
    new_theme = data.get("theme", "auto")

    # Validate theme
    if new_theme not in ["light", "dark", "auto"]:
        return JSONResponse(
            {"error": "Invalid theme"},
            status_code=400
        )

    response = JSONResponse({"theme": new_theme})
    response.set_cookie(
        key="preferred_theme",
        value=new_theme,
        max_age=31536000,  # 1 year
        httponly=False,  # Allow JS access
        samesite="lax"
    )

    return response

@app.post("/api/preferences/language")
async def update_language(request: Request):
    """Update language preference (cookie-based)"""
    data = await request.json()
    new_language = data.get("language", "en-US")

    # Validate language
    if new_language not in ["en-US", "pt-BR"]:
        return JSONResponse(
            {"error": "Invalid language"},
            status_code=400
        )

    response = JSONResponse({"language": new_language})
    response.set_cookie(
        key="preferred_language",
        value=new_language,
        max_age=31536000,  # 1 year
        httponly=False,  # Allow JS access
        samesite="lax"
    )

    return response

# ============================================================================
# HEALTH CHECK
# ============================================================================

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "ok", "module": MODULE_KEY}

# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    """Custom 404 page"""
    language = get_preferred_language(request)
    theme = get_preferred_theme(request)

    return templates.TemplateResponse(
        "error.html",
        {
            "request": request,
            "error": translate("errors.not_found", language),
            "language": language,
            "theme": theme
        },
        status_code=404
    )

# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8001,  # Use different port than main dashboard
        reload=DEBUG
    )
