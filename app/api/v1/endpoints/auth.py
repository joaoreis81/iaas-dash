"""
Authentication API endpoints
"""

from fastapi import APIRouter, Request, Depends, HTTPException, status, Response
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from pydantic import BaseModel, EmailStr
from app.core.database import get_session
from app.core.config import settings
from app.core.keycloak import keycloak_auth, get_current_user
from app.core.sessions import SessionService
from app.models.user import User, DashboardUser
from app.core.activity_logger import log_activity, Action, ResourceType
from app.core.email import email_service
from uuid import uuid4, UUID
from datetime import datetime, timezone, timedelta
from typing import Optional
import os
import json

router = APIRouter()

# Setup templates
# From app/api/v1/endpoints/auth.py, go up 4 levels to reach app/ directory
templates_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "templates")
templates = Jinja2Templates(directory=templates_dir)


# Pydantic models
class ActivationRequest(BaseModel):
    """User activation request"""
    name: str
    timezone: Optional[str] = "UTC"
    language: Optional[str] = "en"
    password: Optional[str] = None  # For password-based activation
    use_sso: bool = False  # If true, activate via SSO


class ActivationResponse(BaseModel):
    """Activation response"""
    success: bool
    message: str
    email: str
    organization_name: Optional[str] = None


@router.get("/activate/{token}", response_class=HTMLResponse)
async def activate_user_with_token(
    token: str,
    request: Request,
    session: Session = Depends(get_session)
):
    """
    Activate user account with invitation token

    Automatically activates the user and shows success page.
    """
    # Find user by invitation token (pending status)
    user = session.exec(
        select(User).where(
            User.invitation_token == token,
            User.status == "pending"
        )
    ).first()

    if not user:
        return templates.TemplateResponse(
            "activation_error.html",
            {
                "request": request,
                "error_title": "Invalid Invitation",
                "error_message": "This invitation link is invalid or has already been used.",
                "show_contact": True
            }
        )

    # Check if token is expired
    if user.invitation_expires_at and user.invitation_expires_at < datetime.now(timezone.utc):
        return templates.TemplateResponse(
            "activation_error.html",
            {
                "request": request,
                "error_title": "Invitation Expired",
                "error_message": "This invitation link has expired. Please contact your administrator for a new invitation.",
                "show_contact": True
            }
        )

    # Get organization details
    organization = session.get(user.organization_id)
    organization_name = organization.companyname if organization else "Organization"

    # Get inviter details
    inviter = session.get(User, user.invited_by_id) if user.invited_by_id else None
    inviter_name = inviter.name or inviter.email if inviter else "Administrator"

    # Activate the user
    user.status = "active"
    user.is_onboarded = True
    user.activated_at = datetime.now(timezone.utc)
    user.updated_at = datetime.now(timezone.utc)
    # Keep the invitation token for now (will be cleared on first login)

    session.add(user)
    session.commit()
    session.refresh(user)

    # Log activation
    try:
        log_activity(
            session=session,
            user=user,
            action=Action.ACTIVATE,
            resource_type=ResourceType.USER,
            resource_id=user.id,
            details={
                "action_type": "user_activation",
                "email": user.email,
                "activation_method": "invitation_link"
            },
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent")
        )
    except Exception as e:
        print(f"Failed to log activation: {str(e)}")

    # Send activation confirmation email
    try:
        await email_service.send_activation_confirmation_email(
            to_email=user.email,
            user_name=user.name or user.email,
            organization_name=organization_name,
            language=user.language or "en"
        )
    except Exception as e:
        print(f"Failed to send activation confirmation email: {str(e)}")

    # Return success page
    return templates.TemplateResponse(
        "activation_success.html",
        {
            "request": request,
            "email": user.email,
            "organization_name": organization_name,
            "invited_by": inviter_name,
            "is_admin": user.is_admin
        }
    )


@router.post("/activate/{token}", response_model=ActivationResponse)
async def activate_user_account(
    token: str,
    activation_data: ActivationRequest,
    request: Request,
    session: Session = Depends(get_session)
):
    """
    Activate user account with invitation token

    Completes the invitation flow by setting user details and marking as activated.
    """
    # Find user by invitation token (pending status)
    user = session.exec(
        select(User).where(
            User.invitation_token == token,
            User.status == "pending"
        )
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid invitation token"
        )

    # Check if token is expired
    if user.invitation_expires_at and user.invitation_expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invitation has expired"
        )

    # Update user details
    user.name = activation_data.name
    user.timezone = activation_data.timezone
    user.language = activation_data.language
    user.is_onboarded = True
    user.status = "active"  # Change status from pending to active
    user.invitation_token = None  # Clear token after use
    user.activated_at = datetime.now(timezone.utc)
    user.updated_at = datetime.now(timezone.utc)

    # If using SSO, generate SSO ID placeholder (will be updated on first SSO login)
    if activation_data.use_sso:
        user.sso_id = f"pending_sso_{uuid4()}"
    else:
        # For password-based activation, set a manual SSO ID
        user.sso_id = f"manual_{user.id}"

    session.add(user)
    session.commit()
    session.refresh(user)

    # Get organization details for confirmation email
    organization = session.get(user.organization_id)
    organization_name = organization.companyname if organization else "Organization"

    # Send activation confirmation email
    try:
        await email_service.send_activation_confirmation_email(
            to_email=user.email,
            user_name=user.name,
            organization_name=organization_name,
            language=user.language or "en"
        )
    except Exception as e:
        print(f"Failed to send activation confirmation email: {str(e)}")

    # Log activation
    try:
        log_activity(
            session=session,
            user=user,
            action=Action.CREATE,
            resource_type=ResourceType.USER,
            resource_id=user.id,
            details={
                "action_type": "user_activate",
                "email": user.email,
                "name": user.name,
                "activation_method": "sso" if activation_data.use_sso else "password"
            },
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("User-Agent")
        )
    except Exception as e:
        print(f"Failed to log activation: {str(e)}")

    return ActivationResponse(
        success=True,
        message="Account activated successfully",
        email=user.email,
        organization_name=organization_name
    )


@router.get("/login")
async def login(request: Request):
    """
    Begin authentication using silent SSO (prompt=none).

    Since we use the same 'dashboard' client as Main Dashboard, if user is already
    logged into Main Dashboard, the SSO session exists and silent auth will succeed.

    If silent auth fails (no SSO session), the callback will redirect to Main Dashboard
    for authentication.
    """
    print("LOGIN: Attempting silent SSO authentication with 'dashboard' client (prompt=none)")
    print(f"LOGIN: Using client_id={settings.KEYCLOAK_CLIENT_ID}")
    authorization_url, state = await keycloak_auth.get_authorization_url(request, prompt="none")
    print(f"LOGIN: Redirecting to Keycloak (silent): {authorization_url[:150]}...")
    print(f"LOGIN: OAuth state: {state}")
    print(f"LOGIN: If SSO session exists → automatic login")
    print(f"LOGIN: If no SSO session → error=login_required → redirect to Main Dashboard")

    return RedirectResponse(authorization_url, status_code=302)


@router.get("/callback")
async def auth_callback(
    request: Request,
    code: str = None,
    state: str = None,
    error: str = None,
    error_description: str = None,
    session: Session = Depends(get_session)
):
    """
    Handle OAuth callback from Keycloak

    This endpoint receives the OAuth callback after Keycloak authentication.
    It handles both successful callbacks (with code) and error callbacks (e.g., from silent auth failure).

    Args:
        request: FastAPI request object
        code: OAuth authorization code (present on success)
        state: OAuth state parameter for CSRF protection
        error: OAuth error code (e.g., "login_required" when prompt=none fails)
        error_description: Human-readable error description
        session: Database session
    """
    try:
        print(f"CALLBACK: Received OAuth callback")
        print(f"CALLBACK: state={state}, code={'present' if code else 'missing'}, error={error}")
        print(f"CALLBACK: Full request URL: {request.url}")
        print(f"CALLBACK: Query params: {dict(request.query_params)}")

        # Handle OAuth errors (e.g., from silent auth failure)
        if error:
            print(f"CALLBACK: ❌ OAuth error: {error}")
            print(f"CALLBACK: Error description: {error_description}")

            # Silent auth failed - redirect to Main Dashboard for authentication
            if error in ["login_required", "interaction_required", "consent_required"]:
                print(f"CALLBACK: Silent SSO failed - {error}")
                print(f"CALLBACK: Reason: {error_description}")
                print(f"CALLBACK: ⚠️  This suggests:")
                if error == "login_required":
                    print(f"CALLBACK:    - No active Keycloak SSO session exists")
                    print(f"CALLBACK:    - User not logged into Main Dashboard yet")
                elif error == "interaction_required":
                    print(f"CALLBACK:    - User interaction needed (MFA, terms, etc.)")
                elif error == "consent_required":
                    print(f"CALLBACK:    - Client consent required (shouldn't happen with same client)")

                # Redirect to Main Dashboard for authentication
                from urllib.parse import quote_plus

                # After Main Dashboard login, return to maillog-dash root
                return_url = str(request.url_for("dashboard_home"))
                dashboard_login_url = f"{settings.DASHBOARD_URL}/auth/login?redirect_to={quote_plus(return_url)}"

                print(f"CALLBACK: Redirecting to Main Dashboard for authentication")
                print(f"CALLBACK: Main Dashboard will handle login, then redirect back to: {return_url}")
                print(f"CALLBACK: Redirect URL: {dashboard_login_url}")

                return RedirectResponse(dashboard_login_url, status_code=302)

            # Other errors
            raise HTTPException(
                status_code=400,
                detail=f"Authentication failed: {error_description or error}"
            )

        # If no code is provided, something went wrong - redirect to login
        if not code:
            print("CALLBACK: No OAuth code provided, redirecting to login")
            return RedirectResponse("/auth/login?force_login=true", status_code=302)

        # Get tokens and user info from Keycloak
        print("CALLBACK: Exchanging OAuth code for tokens with Keycloak...")
        token_data = await keycloak_auth.handle_callback(code, state, request)
        print("CALLBACK: Token exchange successful")
        user_info = token_data["user_info"]
        
        # Extract standard user data
        email = user_info.get("email")
        sso_id = user_info.get("sub")  # Subject from Keycloak (SSO ID)
        first_name = user_info.get("given_name", "")
        last_name = user_info.get("family_name", "")
        # Combine first and last name into single name field
        name = f"{first_name} {last_name}".strip() or email.split("@")[0]
        username = user_info.get("preferred_username")
        email_verified = user_info.get("email_verified", False)

        # Extract custom Keycloak attributes
        keycloak_org_id = user_info.get("organization_id")  # UUID from Keycloak
        keycloak_user_id = user_info.get("user_id")  # UUID from Keycloak
        is_admin_str = user_info.get("is_admin", "false")  # String "true" or "false"
        is_admin = is_admin_str.lower() == "true" if isinstance(is_admin_str, str) else bool(is_admin_str)

        # Debug logging
        print(f"Keycloak user info: {user_info}")
        print(f"Extracted - Email: {email}, SSO ID: {sso_id}")
        print(f"Name: {name} (from {first_name} {last_name})")
        print(f"Organization ID: {keycloak_org_id}, Is Admin: {is_admin}")

        if not email or not sso_id:
            raise HTTPException(status_code=400, detail="Missing required user information")
        
        # Check if user already exists in organization_users table by sso_id or email
        existing_user = await find_dashboard_user_by_sso_id(session, sso_id)
        if not existing_user:
            existing_user = await find_dashboard_user_by_email(session, email)

        if existing_user:
            # Update user data from Keycloak (sync organization_id and is_admin)
            updated = False

            if existing_user.sso_id != sso_id:
                existing_user.sso_id = sso_id
                updated = True

            # Sync organization_id from Keycloak if available
            if keycloak_org_id and str(existing_user.organization_id) != keycloak_org_id:
                from uuid import UUID
                from app.models.organization import Organization

                # Check if organization exists, create if it doesn't
                org_uuid = UUID(keycloak_org_id)
                org = session.get(Organization, org_uuid)

                if not org:
                    # Create organization from Keycloak data
                    # Try to get organization name from user_info
                    org_name = user_info.get("organization_name") or f"Organization {keycloak_org_id[:8]}"

                    org = Organization(
                        id=org_uuid,
                        name=org_name
                    )
                    session.add(org)
                    session.commit()
                    session.refresh(org)
                    print(f"Created organization {org.id} ({org.name}) from Keycloak")

                # Now update user's organization_id
                existing_user.organization_id = org_uuid
                updated = True
                print(f"Synced organization_id for {existing_user.email}: {keycloak_org_id}")

            # Sync is_admin from Keycloak
            if existing_user.is_admin != is_admin:
                existing_user.is_admin = is_admin
                updated = True
                print(f"Synced is_admin for {existing_user.email}: {is_admin}")

            # Update name if changed
            if existing_user.name != name:
                existing_user.name = name
                updated = True

            if updated:
                existing_user.updated_at = datetime.utcnow()
                session.add(existing_user)
                session.commit()
                session.refresh(existing_user)
                print(f"Updated user {existing_user.email} with Keycloak data")

            # Check user status - handle pending and inactive users
            if existing_user.organization_id:  # User is attached to an organization
                if existing_user.status == "pending":
                    # Pending user - create server-side session and redirect to pending page
                    user_session = SessionService.create_session(
                        db=session,
                        user=existing_user,
                        access_token=token_data["access_token"],
                        id_token=token_data["id_token"],
                        ip_address=request.client.host if request.client else None,
                        user_agent=request.headers.get("User-Agent")
                    )

                    # Store session ID and pending user flag
                    request.session["session_id"] = user_session.session_id
                    request.session["pending_user"] = {
                        "id": str(existing_user.id),
                        "email": existing_user.email,
                        "organization_id": str(existing_user.organization_id)
                    }

                    # Redirect to pending page
                    return RedirectResponse("/auth/pending", status_code=302)
                elif existing_user.status == "inactive":
                    # Inactive user - create server-side session for logout capability
                    user_session = SessionService.create_session(
                        db=session,
                        user=existing_user,
                        access_token=token_data["access_token"],
                        id_token=token_data["id_token"],
                        ip_address=request.client.host if request.client else None,
                        user_agent=request.headers.get("User-Agent")
                    )

                    request.session.clear()

                    # Store session ID and inactive user info
                    request.session["session_id"] = user_session.session_id
                    request.session["inactive_user"] = {
                        "email": existing_user.email
                    }

                    # Redirect to inactive page (will show logout link)
                    return RedirectResponse("/auth/inactive", status_code=302)

            # All users come from Main Dashboard with complete profiles (including organization_id)
            # No onboarding needed since Main Dashboard handles user setup

            # Create server-side session (stores tokens in PostgreSQL, not cookie)
            user_session = SessionService.create_session(
                db=session,
                user=existing_user,
                access_token=token_data["access_token"],
                id_token=token_data["id_token"],
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent")
            )

            # Store only the small session_id in the browser cookie (< 100 bytes)
            request.session["session_id"] = user_session.session_id

            print(f"CALLBACK: Server-side session created for user {existing_user.email}")
            print(f"CALLBACK: Session ID: {user_session.session_id[:16]}...")

            # Fetch and store user preferences from Authorization API
            try:
                from app.core.user_preferences import UserPreferencesService
                # Create a temporary response object to capture cookies
                temp_response = Response()
                await UserPreferencesService.fetch_and_store(
                    request,
                    temp_response,
                    token_data["access_token"]
                )
                print(f"CALLBACK: User preferences fetched and stored successfully")
            except Exception as e:
                print(f"CALLBACK: Warning - Failed to fetch user preferences: {str(e)}")
                # Continue login even if preferences fail

            # Log successful login (only if user has organization)
            if existing_user.organization_id:
                try:
                    log_activity(
                        session=session,
                        user=existing_user,
                        action=Action.LOGIN,
                        resource_type=ResourceType.USER,
                        resource_id=existing_user.id,
                        details={"method": "keycloak_sso", "email": email},
                        ip_address=request.client.host if request.client else None,
                        user_agent=request.headers.get("User-Agent")
                    )
                except Exception as e:
                    print(f"Failed to log login activity: {str(e)}")

            # Determine redirect URL - go to the page user originally wanted
            next_url = request.session.get('next_url', '/')
            # Clean up the stored URL
            if 'next_url' in request.session:
                request.session.pop('next_url')
            redirect_url = next_url

            print(f"CALLBACK: Redirecting user to: {redirect_url}")

            # Create HTML response manually with delayed redirect
            # This ensures proper middleware processing and session cookie setting
            html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Redirecting...</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gray-50">
    <div class="min-h-screen flex items-center justify-center">
        <div class="text-center">
            <div class="inline-block w-16 h-16 border-4 border-blue-500 border-t-transparent rounded-full animate-spin mb-4"></div>
            <p class="text-lg text-gray-700">Logging you in...</p>
        </div>
    </div>
    <script>
        // Delay redirect to ensure session cookie is processed
        setTimeout(function() {{
            window.location.href = '{redirect_url}';
        }}, 500);
    </script>
</body>
</html>
"""
            # Create response and copy preference cookies
            html_response = HTMLResponse(content=html_content)
            if 'temp_response' in locals() and hasattr(temp_response, 'headers'):
                # Copy Set-Cookie headers from temp_response
                for header_name, header_value in temp_response.headers.items():
                    if header_name.lower() == 'set-cookie':
                        html_response.headers.append(header_name, header_value)

            return html_response
        else:
            # New user - create with data from Keycloak
            from uuid import UUID
            from app.models.organization import Organization

            # If Keycloak provides organization_id, ensure organization exists
            org_id = None
            if keycloak_org_id:
                org_uuid = UUID(keycloak_org_id)
                org = session.get(Organization, org_uuid)

                if not org:
                    # Create organization from Keycloak data
                    org_name = user_info.get("organization_name") or f"Organization {keycloak_org_id[:8]}"

                    org = Organization(
                        id=org_uuid,
                        name=org_name
                    )
                    session.add(org)
                    session.commit()
                    session.refresh(org)
                    print(f"Created organization {org.id} ({org.name}) from Keycloak")

                org_id = org_uuid

            new_user = DashboardUser(
                id=uuid4(),
                email=email,
                sso_id=sso_id,
                name=name,
                is_admin=is_admin,  # From Keycloak
                status="active",
                organization_id=org_id  # Only set if organization exists or was created
            )
            session.add(new_user)
            session.commit()
            session.refresh(new_user)
            print(f"Created new user in database: {new_user.email} with ID: {new_user.id}")

            # Create server-side session for new user (stores tokens in PostgreSQL, not cookie)
            user_session = SessionService.create_session(
                db=session,
                user=new_user,
                access_token=token_data["access_token"],
                id_token=token_data["id_token"],
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent")
            )

            # Store only the small session_id in the browser cookie (< 100 bytes)
            request.session["session_id"] = user_session.session_id

            print(f"CALLBACK: Server-side session created for new user {new_user.email}")
            print(f"CALLBACK: Session ID: {user_session.session_id[:16]}...")

            # Fetch and store user preferences from Authorization API
            try:
                from app.core.user_preferences import UserPreferencesService
                # Create a temporary response object to capture cookies
                temp_response = Response()
                await UserPreferencesService.fetch_and_store(
                    request,
                    temp_response,
                    token_data["access_token"]
                )
                print(f"CALLBACK: User preferences fetched and stored successfully")
            except Exception as e:
                print(f"CALLBACK: Warning - Failed to fetch user preferences: {str(e)}")
                # Continue login even if preferences fail

            # Determine redirect URL - go to the page user originally wanted
            next_url = request.session.get('next_url', '/')
            # Clean up the stored URL
            if 'next_url' in request.session:
                request.session.pop('next_url')
            redirect_url = next_url

            print(f"CALLBACK: New user created, redirecting to: {redirect_url}")

            # Create HTML response manually with delayed redirect
            html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Redirecting...</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gray-50">
    <div class="min-h-screen flex items-center justify-center">
        <div class="text-center">
            <div class="inline-block w-16 h-16 border-4 border-blue-500 border-t-transparent rounded-full animate-spin mb-4"></div>
            <p class="text-lg text-gray-700">Logging you in...</p>
        </div>
    </div>
    <script>
        setTimeout(function() {{
            window.location.href = '{redirect_url}';
        }}, 500);
    </script>
</body>
</html>
"""
            # Create response and copy preference cookies
            html_response = HTMLResponse(content=html_content)
            if 'temp_response' in locals() and hasattr(temp_response, 'headers'):
                # Copy Set-Cookie headers from temp_response
                for header_name, header_value in temp_response.headers.items():
                    if header_name.lower() == 'set-cookie':
                        html_response.headers.append(header_name, header_value)

            return html_response

    except Exception as e:
        print(f"CALLBACK ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=f"Authentication failed: {str(e)}")


@router.get("/logout")
async def logout(request: Request, session: Session = Depends(get_session)):
    """
    Logout user and redirect to Main Dashboard logout

    Main Dashboard logout will:
    1. Clear Main Dashboard session
    2. Clear Keycloak SSO session (logs out from ALL clients in realm)
    3. Redirect user to login page

    This ensures single logout - when user logs out from maillog-dash,
    they're also logged out from Main Dashboard and all other modules.
    """
    session_id = request.session.get("session_id")

    if session_id:
        # Get session data from server-side before deleting
        user_session = SessionService.get_session(session, session_id)

        if user_session:
            # Log logout activity before clearing session
            try:
                user = session.get(DashboardUser, user_session.user_id)
                if user and user.organization_id:
                    log_activity(
                        session=session,
                        user=user,
                        action=Action.LOGOUT,
                        resource_type=ResourceType.USER,
                        resource_id=user.id,
                        details={"method": "manual_logout", "email": user.email, "via": "maillog_dash"},
                        ip_address=request.client.host if request.client else None,
                        user_agent=request.headers.get("User-Agent")
                    )
            except Exception as e:
                print(f"Failed to log logout activity: {str(e)}")

            # Delete maillog-dash server-side session
            SessionService.delete_session(session, session_id)

    # Clear browser cookie session
    request.session.clear()

    # Redirect to Main Dashboard logout
    # Main Dashboard will handle Keycloak SSO logout for all clients
    print(f"LOGOUT: Redirecting to Main Dashboard logout")
    print(f"LOGOUT: Main Dashboard will clear Keycloak SSO session")
    return RedirectResponse(f"{settings.DASHBOARD_URL}/auth/logout", status_code=302)


@router.get("/demo-login")
async def demo_login(
    request: Request,
    email: str = "joao@intesys.com.br",
    session: Session = Depends(get_session)
):
    """Demo login for testing (REMOVE IN PRODUCTION)"""
    # Find user in dashboard_users table
    statement = select(DashboardUser).where(DashboardUser.email == email)
    user = session.exec(statement).first()

    if not user:
        raise HTTPException(status_code=404, detail=f"User {email} not found in database")

    # Check user status - handle pending and inactive users
    if user.organization_id:  # User is attached to an organization
        if user.status == "pending":
            # Pending user - create server-side session and redirect to pending page
            user_session = SessionService.create_session(
                db=session,
                user=user,
                access_token="demo-token",
                id_token="demo-id-token",
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent")
            )

            # Store session ID and pending user flag
            request.session["session_id"] = user_session.session_id
            request.session["pending_user"] = {
                "id": str(user.id),
                "email": user.email,
                "organization_id": str(user.organization_id)
            }

            return RedirectResponse("/auth/pending", status_code=302)
        elif user.status == "inactive":
            # Inactive user - create server-side session for logout capability
            user_session = SessionService.create_session(
                db=session,
                user=user,
                access_token="demo-token",
                id_token="demo-id-token",
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent")
            )

            request.session.clear()

            # Store session ID and inactive user info
            request.session["session_id"] = user_session.session_id
            request.session["inactive_user"] = {
                "email": user.email
            }

            return RedirectResponse("/auth/inactive", status_code=302)

    # Create server-side session for demo login (stores tokens in PostgreSQL, not cookie)
    user_session = SessionService.create_session(
        db=session,
        user=user,
        access_token="demo-token",
        id_token="demo-id-token",
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent")
    )

    # Store only the small session_id in the browser cookie (< 100 bytes)
    request.session["session_id"] = user_session.session_id

    print(f"DEMO-LOGIN: Server-side session created for user {user.email}")
    print(f"DEMO-LOGIN: Session ID: {user_session.session_id[:16]}...")

    # Log demo login (only if user has organization)
    if user.organization_id:
        try:
            log_activity(
                session=session,
                user=user,
                action=Action.LOGIN,
                resource_type=ResourceType.USER,
                resource_id=user.id,
                details={"method": "demo_login", "email": email},
                ip_address=request.client.host if request.client else None,
                user_agent=request.headers.get("User-Agent")
            )
        except Exception as e:
            print(f"Failed to log demo login activity: {str(e)}")

    return {"message": f"Demo login successful for {email}", "user": user.email}


@router.get("/demo-new-user")
async def demo_new_user(
    request: Request,
    email: str = "newuser@example.com",
    session: Session = Depends(get_session)
):
    """Demo new user for testing (REMOVE IN PRODUCTION)"""
    # Check if user already exists
    existing_user = await find_dashboard_user_by_email(session, email)
    if existing_user:
        return {"message": f"User {email} already exists", "created": False}
    
    # Create actual user in users table
    new_user = DashboardUser(
        id=uuid4(),
        email=email,
        sso_id=f"demo_sso_{uuid4()}",
        name="Demo User",
        is_admin=False,
        status="active",
        organization_id=None  # No organization for demo
    )
    session.add(new_user)
    session.commit()
    session.refresh(new_user)

    # Create server-side session for new user that needs onboarding
    user_session = SessionService.create_session(
        db=session,
        user=new_user,
        access_token="demo-token",
        id_token="demo-id-token",
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent")
    )

    # Store only the small session_id in the browser cookie (< 100 bytes)
    request.session["session_id"] = user_session.session_id

    print(f"DEMO-NEW-USER: Server-side session created for user {new_user.email}")
    print(f"DEMO-NEW-USER: Session ID: {user_session.session_id[:16]}...")

    return {"message": f"Demo new user created for {email}", "created": True}


@router.get("/me")
async def get_current_user_info(request: Request):
    """Get current user information from Dashboard session"""
    from app.core.dashboard_auth import get_current_user as get_dashboard_user
    from app.models.user import User as UserModel

    # Get user context from Dashboard API
    user_context = await get_dashboard_user(request)
    if not user_context:
        raise HTTPException(status_code=401, detail="Not authenticated")

    # Get full user data from database
    with next(get_session()) as session:
        user = session.exec(
            select(UserModel).where(UserModel.email == user_context["email"])
        ).first()

    # Return combined user info
    return {
        "id": str(user.id) if user else None,
        "email": user_context.get("email"),
        "name": user.name if user else user_context.get("name"),
        "is_admin": user.is_admin if user else False,
        "organization_id": str(user.organization_id) if user and user.organization_id else None,
        "status": user.status if user else "unknown",
        "preferences": user_context.get("preferences", {})
    }


@router.get("/pending", response_class=HTMLResponse)
async def pending_status_page(
    request: Request,
    session: Session = Depends(get_session)
):
    """Show pending user page with option to resend activation email"""
    pending_user_data = request.session.get("pending_user")

    if not pending_user_data:
        return RedirectResponse("/auth/login", status_code=302)

    # Get user details
    user = session.get(User, UUID(pending_user_data["id"]))

    if not user:
        request.session.pop("pending_user", None)
        return RedirectResponse("/auth/login", status_code=302)

    # Get organization details
    organization = session.get(user.organization_id) if user.organization_id else None
    organization_name = organization.companyname if organization else "Organization"

    return templates.TemplateResponse(
        "auth_pending.html",
        {
            "request": request,
            "email": user.email,
            "organization_name": organization_name,
            "user_id": str(user.id)
        }
    )


@router.post("/resend-my-activation")
async def resend_my_activation(
    request: Request,
    session: Session = Depends(get_session)
):
    """Allow pending user to resend their own activation email"""
    pending_user_data = request.session.get("pending_user")

    if not pending_user_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No pending user session found"
        )

    # Get user
    user = session.get(User, UUID(pending_user_data["id"]))

    if not user or user.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User not found or not in pending status"
        )

    # Get organization details
    organization = session.get(user.organization_id) if user.organization_id else None
    organization_name = organization.companyname if organization else "Organization"

    # Get inviter details
    inviter = session.get(User, user.invited_by_id) if user.invited_by_id else None
    inviter_name = inviter.name or inviter.email if inviter else "Administrator"

    # Send activation email
    try:
        email_sent = await email_service.send_invitation_email(
            to_email=user.email,
            inviter_name=inviter_name,
            organization_name=organization_name,
            invitation_token=user.invitation_token,
            language=user.language or "en"
        )

        if not email_sent:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to send activation email"
            )

        return {
            "success": True,
            "message": f"Activation email resent to {user.email}"
        }
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error resending activation email: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error sending activation email: {str(e)}"
        )


@router.get("/inactive", response_class=HTMLResponse)
async def inactive_status_page(
    request: Request
):
    """Show inactive user page with contact admin message"""
    inactive_user_data = request.session.get("inactive_user")

    if not inactive_user_data:
        return RedirectResponse("/auth/login", status_code=302)

    return templates.TemplateResponse(
        "auth_inactive.html",
        {
            "request": request,
            "email": inactive_user_data.get("email", "")
        }
    )




async def find_dashboard_user_by_sso_id(session: Session, sso_id: str) -> DashboardUser:
    """Find dashboard user by SSO ID"""
    from app.models.user import User
    statement = select(User).where(User.sso_id == sso_id)
    return session.exec(statement).first()


async def find_dashboard_user_by_email(session: Session, email: str) -> DashboardUser:
    """Find dashboard user by email"""
    from app.models.user import User
    statement = select(User).where(User.email == email)
    return session.exec(statement).first()


# Legacy functions for backward compatibility
async def find_user_by_keycloak_id(session: Session, keycloak_id: str) -> DashboardUser:
    """Find user by Keycloak ID - legacy function - now uses sso_id"""
    return await find_dashboard_user_by_sso_id(session, keycloak_id)


async def find_user_by_email(session: Session, email: str) -> DashboardUser:
    """Find user by email - legacy function"""
    return await find_dashboard_user_by_email(session, email)

