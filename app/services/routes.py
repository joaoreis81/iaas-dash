"""
Service Route Handlers
Connects frontend templates to backend APIs

This module provides core application routes for authentication, onboarding,
user management, and settings. Service-specific routes (domains, hosting, etc.)
should be added as separate modules when integrated.
"""

from fastapi import APIRouter, Request, Depends, HTTPException, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from typing import Optional

from app.core.database import get_session
from app.core.i18n import get_translation
from app.core.keycloak import get_current_user
from app.core.access_control import AccessControl
from app.models.user import User
from datetime import date
from decimal import Decimal

# Initialize templates with translation support
templates = Jinja2Templates(directory="app/templates")

# Add custom template filters
def create_translate_filter(lang: str = "en"):
    """Create a translation filter for the specified language"""
    def translate_filter(key: str) -> str:
        return get_translation(key, lang)
    return translate_filter

# Default template setup (will be overridden in route handlers)
templates.env.filters["translate"] = create_translate_filter("en")
templates.env.globals["get_translation"] = get_translation

# Create router
router = APIRouter()

def get_language_from_request(request: Request) -> str:
    """
    Extract language from request.
    Returns full language code (e.g., 'en-US', 'pt-BR')
    """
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

def get_template_context(request: Request, session: Session, lang: str):
    """Get common template context with user and organization data"""
    current_user_session = get_current_user(request)
    if not current_user_session:
        return None, None, None

    # Get user from database
    user = session.exec(
        select(User).where(User.email == current_user_session["email"])
    ).first()

    # Get organization if user exists
    organization = None
    if user and user.organization_id:
        organization = session.exec(
            select(Organization).where(Organization.id == user.organization_id)
        ).first()

    return user, organization, lang

def render_template_with_language(template_name: str, request: Request, context: dict = None):
    """Render template with proper language support from Authorization API"""
    from fastapi.responses import HTMLResponse

    if context is None:
        context = {}

    # Get language from request (Authorization API is source of truth)
    lang = get_language_from_request(request)

    # Create a new template environment with the correct language
    current_templates = Jinja2Templates(directory="app/templates")
    current_templates.env.filters["translate"] = create_translate_filter(lang)
    current_templates.env.globals["get_translation"] = get_translation

    # Get current user from session
    current_user = get_current_user(request)

    # Add request, language and user to context
    context.update({
        "request": request,
        "current_lang": lang,
        "current_user": current_user
    })

    # Get the template response
    response = current_templates.TemplateResponse(template_name, context)

    return response


@router.get("/onboarding", response_class=HTMLResponse)
async def onboarding_page(
    request: Request,
    session: Session = Depends(get_session)
):
    """Onboarding page for new users"""
    current_user_session = get_current_user(request)
    if not current_user_session:
        return RedirectResponse("/auth/login", status_code=302)

    # Create a user object compatible with the template expectations
    template_user = {
        "first_name": current_user_session.get("first_name"),
        "last_name": current_user_session.get("last_name"),
        "email": current_user_session.get("email")
    }

    # Use render_template_with_language to apply Authorization API preferences
    try:
        return render_template_with_language(
            "onboarding.html",
            request,
            {
                "title": "Welcome to Your Dashboard",
                "current_page": "onboarding",
                "current_user": template_user,
                "user": template_user  # Also provide as 'user' for compatibility
            }
        )
    except Exception as e:
        print(f"Onboarding template error: {e}")
        raise HTTPException(status_code=500, detail=f"Template error: {str(e)}")

@router.get("/settings", response_class=HTMLResponse)
async def settings_page(
    request: Request,
    session: Session = Depends(get_session)
):
    """User settings page"""
    current_user_session = get_current_user(request)
    if not current_user_session:
        return RedirectResponse("/auth/login", status_code=302)

    lang = get_language_from_request(request)

    # Get user and organization data
    user, organization, lang = get_template_context(request, session, lang)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # User preferences are stored directly on User model
    # Set defaults if not set
    if not user.language:
        user.language = lang
    if not user.timezone:
        user.timezone = "UTC"

    # Create preferences object for template compatibility
    preferences = type('obj', (object,), {
        'language': user.language or lang,
        'timezone': user.timezone or "UTC"
    })

    return render_template_with_language(
        "profile.html",
        request,
        {
            "title": get_translation("settings.title", lang),
            "current_page": "settings",
            "current_user": user,
            "current_organization": organization,
            "user": user,  # Keep for backward compatibility
            "preferences": preferences
        }
    )

@router.post("/settings", response_class=HTMLResponse)
async def update_settings(
    request: Request,
    session: Session = Depends(get_session),
    language: str = Form(...),
    timezone: str = Form(...)
):
    """Update user settings"""
    current_user_session = get_current_user(request)
    if not current_user_session:
        return RedirectResponse("/auth/login", status_code=302)

    # Get current user
    statement = select(User).where(User.email == current_user_session["email"])
    user = session.exec(statement).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Update user preferences (stored directly on user model)
    user.language = language
    user.timezone = timezone

    session.add(user)
    session.commit()

    # Redirect to settings with success message
    return RedirectResponse("/settings?updated=true", status_code=302)

@router.get("/profile", response_class=HTMLResponse)
async def profile_page(
    request: Request,
    session: Session = Depends(get_session)
):
    """User profile page"""
    from zoneinfo import available_timezones
    from app.core.user_preferences import UserPreferencesService
    from app.core.sessions import SessionService
    from fastapi import Response as FastAPIResponse

    current_user_session = get_current_user(request)
    if not current_user_session:
        return RedirectResponse("/auth/login", status_code=302)

    lang = get_language_from_request(request)

    # Get user and organization data
    user, organization, lang = get_template_context(request, session, lang)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Refresh user preferences from Authorization API if needed
    try:
        session_id = request.session.get("session_id")
        if session_id:
            user_session = SessionService.get_session(session, session_id)
            if user_session and user_session.access_token:
                temp_response = FastAPIResponse()
                refreshed = await UserPreferencesService.refresh_if_needed(
                    request, temp_response, user_session.access_token, force=False
                )
                if refreshed:
                    print(f"Profile: Refreshed user preferences for {user.email}")
    except Exception as e:
        print(f"Profile: Warning - Failed to refresh preferences: {str(e)}")

    # Get preferences from Authorization API (via session cache)
    user_prefs = UserPreferencesService.get_all(request)

    # Create preferences object for template compatibility
    preferences = type('obj', (object,), {
        'language': user_prefs['language'],
        'timezone': user_prefs['timezone'],
        'theme': user_prefs['theme']
    })

    # Get all available timezones
    timezones = sorted(available_timezones())

    return render_template_with_language(
        "profile.html",
        request,
        {
            "title": get_translation("user.profile", lang),
            "current_page": "profile",
            "current_user": user,
            "current_organization": organization,
            "user": user,  # Keep for backward compatibility
            "preferences": preferences,
            "timezones": timezones
        }
    )

@router.post("/profile", response_class=HTMLResponse)
async def update_profile(
    request: Request,
    session: Session = Depends(get_session),
    name: str = Form(...),
    language: str = Form(...),
    timezone: str = Form(...)
):
    """Update user profile"""
    from app.core.activity_logger import log_activity_from_request, Action, ResourceType

    current_user_session = get_current_user(request)
    if not current_user_session:
        return RedirectResponse("/auth/login", status_code=302)

    # Get current user
    statement = select(User).where(User.email == current_user_session["email"])
    user = session.exec(statement).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Track changes for activity log
    changes = {}

    # Update name if changed
    if user.name != name:
        changes['name'] = {'old': user.name, 'new': name}
        user.name = name

    # Update language if changed
    if user.language != language:
        changes['language'] = {'old': user.language, 'new': language}
        user.language = language

    # Update timezone if changed
    if user.timezone != timezone:
        changes['timezone'] = {'old': user.timezone, 'new': timezone}
        user.timezone = timezone

    # Save changes
    session.add(user)
    session.commit()

    # Log activity
    if changes:
        log_activity_from_request(
            session=session,
            request=request,
            user=user,
            action=Action.UPDATE,
            resource_type=ResourceType.USER,
            resource_id=user.id,
            details={"changes": changes}
        )

    # Redirect to profile with success message
    # Note: Language changes should be made in the main dashboard (Authorization API)
    return RedirectResponse("/profile?updated=true", status_code=302)

@router.get("/users", response_class=HTMLResponse)
async def users_page(
    request: Request,
    session: Session = Depends(get_session)
):
    """User management page (Manager only)"""
    current_user_session = get_current_user(request)
    if not current_user_session:
        return RedirectResponse("/auth/login", status_code=302)

    lang = get_language_from_request(request)

    # Get user and organization data
    user, organization, lang = get_template_context(request, session, lang)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Only managers (admins) can access user management
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Only managers can access user management")

    return render_template_with_language(
        "users.html",
        request,
        {
            "title": get_translation("users.title", lang),
            "current_page": "users",
            "current_user": user,
            "current_organization": organization
        }
    )

@router.get("/auth/activate/{token}", response_class=HTMLResponse)
async def activation_page(
    token: str,
    request: Request,
    session: Session = Depends(get_session)
):
    """User activation page (public - no authentication required)"""
    lang = get_language_from_request(request)

    return render_template_with_language(
        "activate.html",
        request,
        {
            "title": get_translation("activation.title", lang),
            "current_page": "activate",
            "token": token
        }
    )

@router.get("/billing", response_class=HTMLResponse)
async def billing_page(
    request: Request,
    session: Session = Depends(get_session)
):
    """Billing & Contracts page"""
    current_user_session = get_current_user(request)
    if not current_user_session:
        return RedirectResponse("/auth/login", status_code=302)

    lang = get_language_from_request(request)

    # Get user and organization data
    user, organization, lang = get_template_context(request, session, lang)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Query contracts with related services
    contracts_query = session.exec(
        select(Contract)
        .join(Contract.service_id == Service.id, isouter=True)
        .where(Contract.organization_id == user.organization_id)
        .where(Contract.status == "active")
        .order_by(Contract.start_date.desc())
    ).all()

    # Query invoices with related contracts and services
    invoices_query = session.exec(
        select(Invoice, Contract)
        .join(Contract, Invoice.contract_id == Contract.id, isouter=True)
        .join(Contract.service_id == Service.id, isouter=True)
        .where(Invoice.organization_id == user.organization_id)
        .order_by(Invoice.due_date.desc())
    ).all()

    # Format contracts data
    contracts_data = []
    for contract, service in contracts_query:
        # Count invoices for this contract
        invoice_count = session.exec(
            select(Invoice)
            .where(Invoice.contract_id == contract.id)
        ).all()

        contracts_data.append({
            'id': contract.id,
            'name': contract.name,
            'service_name': service.name if service else "Unknown Service",
            'start_date': contract.start_date,
            'end_date': contract.end_date,
            'status': contract.status,
            'invoice_count': len(invoice_count)
        })

    # Format invoices data
    invoices_data = []
    today = date.today()
    for invoice, contract, service in invoices_query:
        is_overdue = (invoice.due_date and
                     invoice.due_date < today and
                     invoice.paid_date is None)

        # Format amount
        amount_formatted = f"€{invoice.amount:,.2f}"

        invoices_data.append({
            'id': invoice.id,
            'invoice_number': invoice.invoice_number,
            'contract_name': contract.name if contract else None,
            'service_name': service.name if service else "Unknown Service",
            'amount': invoice.amount,
            'amount_formatted': amount_formatted,
            'due_date': invoice.due_date,
            'paid_date': invoice.paid_date,
            'is_overdue': is_overdue
        })

    # Calculate statistics
    active_contracts = len(contracts_data)

    # Total paid (sum of paid invoices)
    total_paid = Decimal('0.00')
    pending_invoices = 0
    overdue_invoices = 0

    for invoice_data in invoices_data:
        if invoice_data['paid_date']:
            total_paid += invoice_data['amount']
        elif invoice_data['is_overdue']:
            overdue_invoices += 1
        else:
            pending_invoices += 1

    total_paid_formatted = f"€{total_paid:,.2f}"

    stats = {
        'active_contracts': active_contracts,
        'total_paid': total_paid,
        'total_paid_formatted': total_paid_formatted,
        'pending_invoices': pending_invoices,
        'overdue_invoices': overdue_invoices
    }

    return render_template_with_language(
        "billing.html",
        request,
        {
            "title": get_translation("billing.title", lang),
            "current_page": "billing",
            "current_user": user,
            "current_organization": organization,
            "contracts": contracts_data,
            "invoices": invoices_data,
            "stats": stats
        }
    )

# HTML partials for HTMX dynamic content

@router.get("/partials/services-nav", response_class=HTMLResponse)
async def services_nav_html(
    request: Request,
    session: Session = Depends(get_session),
    enabled_only: bool = True
):
    """HTML endpoint for services navigation sidebar - STUBBED"""
    return HTMLResponse('')

@router.get("/partials/active-services", response_class=HTMLResponse)
async def active_services_html(
    request: Request,
    session: Session = Depends(get_session),
    enabled_only: bool = True
):
    """HTML endpoint for active services card - STUBBED"""
    return HTMLResponse('')

@router.get("/partials/service-cards", response_class=HTMLResponse)
async def service_cards(request: Request, session: Session = Depends(get_session)):
    """Get service cards for dashboard - STUBBED"""
    return HTMLResponse('')
