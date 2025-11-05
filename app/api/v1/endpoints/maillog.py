"""
Maillog API Endpoints
Endpoints for querying email logs and managing saved queries
"""

from fastapi import APIRouter, Depends, HTTPException, status, Response, Request, Form
from fastapi.responses import StreamingResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from pydantic import BaseModel
from typing import Optional, Dict, Any, List, Set

from sqlalchemy.exc import SQLAlchemyError
from uuid import UUID
from datetime import datetime
import csv
import io
import json
import os

from app.core.database import get_session
from app.core.dashboard_auth import get_current_user_from_db
from app.core.i18n import get_translation
from app.models.user import User
from app.models.maillog_query import SavedQuery, QueryHistory
from app.services.maillog_client import maillog_client
from app.services.domain_permission_service import DomainPermissionService
import httpx


router = APIRouter()


TEMPLATES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../templates"))
templates = Jinja2Templates(directory=TEMPLATES_DIR)


# Register translate filter for templates
def create_translate_filter(lang: str = "en-US"):
    """Create a translation filter for the given language"""
    def translate_filter(key: str) -> str:
        return get_translation(key, lang)
    return translate_filter

# Set default translation filter (will be updated per-request)
templates.env.filters["translate"] = create_translate_filter("en-US")


def get_request_language(request: Request) -> str:
    """Detect language from request (session, query param, or cookie)"""
    # Check session first (set by dashboard authentication)
    from app.core.user_preferences import UserPreferencesService
    lang = request.session.get(UserPreferencesService.SESSION_LANGUAGE)
    if lang:
        return lang

    # Check query parameter
    lang = request.query_params.get("lang")
    if lang:
        return lang

    # Check cookie
    lang = request.cookies.get("language")
    if lang:
        return lang

    # Default to English
    return "en-US"


# ============================================================================
# Pydantic Models
# ============================================================================

class QueryRequest(BaseModel):
    """Request model for maillog queries"""
    endpoint: str  # 'outgoing', 'incoming', 'stats'

    # Common parameters
    email_from: Optional[str] = None
    email_to: Optional[str] = None
    mail_to: Optional[str] = None
    domain_from: Optional[str] = None
    domain_to: Optional[str] = None
    postfix_qid: Optional[str] = None
    message_id: Optional[str] = None
    client_ip: Optional[str] = None
    subject: Optional[str] = None
    initialdate: Optional[str] = None
    finaldate: Optional[str] = None
    timezone: str = "UTC"
    results: int = 100
    no_cache: bool = False

    # Outgoing-specific
    sasl_user: Optional[str] = None
    sasl_domain: Optional[str] = None

    # Stats-specific
    stats_type: Optional[str] = None  # For /stats endpoint
    value: Optional[str] = None  # For /stats endpoint
    unlimited: bool = False  # For /stats endpoint


class SavedQueryCreate(BaseModel):
    """Request model for creating saved query"""
    name: str
    endpoint: str
    query_params: Dict[str, Any]
    description: Optional[str] = None


class SavedQueryResponse(BaseModel):
    """Response model for saved query"""
    id: UUID
    name: str
    endpoint: str
    query_params: Dict[str, Any]
    description: Optional[str]
    created_at: datetime
    updated_at: datetime


# ============================================================================
# Query Endpoints
# ============================================================================

@router.post("/query")
async def execute_query(
    query: QueryRequest,
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """
    Execute a maillog query

    Supports three endpoints:
    - outgoing: Query outgoing messages
    - incoming: Query incoming messages
    - stats: Query email statistics
    """
    try:
        start_time = datetime.utcnow()

        # Execute query based on endpoint
        if query.endpoint == "outgoing":
            result = await maillog_client.query_outgoing(
                email_from=query.email_from,
                email_to=query.email_to,
                mail_to=query.mail_to,
                domain_from=query.domain_from,
                domain_to=query.domain_to,
                postfix_qid=query.postfix_qid,
                message_id=query.message_id,
                sasl_user=query.sasl_user,
                sasl_domain=query.sasl_domain,
                client_ip=query.client_ip,
                subject=query.subject,
                initialdate=query.initialdate,
                finaldate=query.finaldate,
                timezone=query.timezone,
                results=query.results,
                no_cache=query.no_cache
            )
        elif query.endpoint == "incoming":
            result = await maillog_client.query_incoming(
                email_from=query.email_from,
                email_to=query.email_to,
                mail_to=query.mail_to,
                domain_from=query.domain_from,
                domain_to=query.domain_to,
                postfix_qid=query.postfix_qid,
                message_id=query.message_id,
                client_ip=query.client_ip,
                subject=query.subject,
                initialdate=query.initialdate,
                finaldate=query.finaldate,
                timezone=query.timezone,
                results=query.results,
                no_cache=query.no_cache
            )
        elif query.endpoint == "stats":
            if not query.stats_type or not query.value:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="stats_type and value are required for stats endpoint"
                )
            result = await maillog_client.query_stats(
                stats_type=query.stats_type,
                value=query.value,
                subject=query.subject,
                initialdate=query.initialdate,
                finaldate=query.finaldate,
                timezone=query.timezone,
                unlimited=query.unlimited,
                no_cache=query.no_cache
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid endpoint: {query.endpoint}. Must be 'outgoing', 'incoming', or 'stats'"
            )

        # Apply domain permission filtering for incoming/outgoing queries
        if query.endpoint in ("outgoing", "incoming"):
            permission_type = query.endpoint  # 'incoming' or 'outgoing'
            allowed_domains = DomainPermissionService.get_allowed_domains(
                session,
                current_user.id,
                permission_type
            )

            # Extract messages from result
            messages = _extract_messages(result)

            # Filter messages by permission
            filtered_messages = DomainPermissionService.filter_messages_by_permission(
                messages,
                allowed_domains
            )

            # Update result with filtered messages
            if "results" in result:
                result["results"] = filtered_messages
            elif "messages" in result:
                result["messages"] = filtered_messages
            elif "data" in result and isinstance(result["data"], dict):
                if "messages" in result["data"]:
                    result["data"]["messages"] = filtered_messages
                elif "results" in result["data"]:
                    result["data"]["results"] = filtered_messages

            # Update total count
            if "total_results" in result:
                result["total_results"] = len(filtered_messages)

        # Calculate execution time
        end_time = datetime.utcnow()
        execution_time_ms = int((end_time - start_time).total_seconds() * 1000)

        # Log query to history
        if query.endpoint != "stats":
            result_count = len(_extract_messages(result))
        else:
            result_count = None
        was_cached = result.get("cached", False)

        history_entry = None
        try:
            history_entry = QueryHistory(
                user_id=current_user.id,
                endpoint=query.endpoint,
                query_params=query.dict(exclude_none=True),
                result_count=result_count,
                execution_time_ms=execution_time_ms,
                was_cached=was_cached
            )
            session.add(history_entry)
            session.commit()
        except SQLAlchemyError as history_error:
            session.rollback()
            history_entry = None
            print(f"[WARN] Failed to persist query history (JSON endpoint): {history_error}")

        # Add metadata to response
        result["_metadata"] = {
            "execution_time_ms": execution_time_ms,
            "cached": was_cached,
            "query_id": str(history_entry.id) if history_entry else None
        }

        return result

    except httpx.HTTPStatusError as e:
        raise HTTPException(
            status_code=e.response.status_code,
            detail=f"Maillog API error: {e.response.text}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error executing query: {str(e)}"
        )


@router.post("/query-html", response_class=HTMLResponse)
async def execute_query_html(
    request: Request,
    endpoint: str = Form(...),
    timezone: str = Form("UTC"),
    results: int = Form(100),
    email_from: Optional[str] = Form(None),
    email_to: Optional[str] = Form(None),
    domain_from: Optional[str] = Form(None),
    domain_to: Optional[str] = Form(None),
    subject: Optional[str] = Form(None),
    initialdate: Optional[str] = Form(None),
    finaldate: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """
    Execute a maillog query and return formatted HTML
    This endpoint is used by HTMX forms

    Simplified form with only essential fields:
    - Endpoint (incoming/outgoing only)
    - Timezone
    - Results (hidden, enforced max from config)
    - Email From, Email To, Subject
    - Domain From (combo for outgoing, text for incoming)
    - Domain To (combo for incoming only)
    - Start/End dates
    """
    from app.core.config import settings

    print(f"[DEBUG] ========== query-html FORM SUBMISSION ==========")
    print(f"[DEBUG] endpoint={endpoint}")
    print(f"[DEBUG] domain_from={repr(domain_from)}")
    print(f"[DEBUG] domain_to={repr(domain_to)}")
    print(f"[DEBUG] email_from={repr(email_from)}")
    print(f"[DEBUG] email_to={repr(email_to)}")
    print(f"[DEBUG] subject={repr(subject)}")
    print(f"[DEBUG] timezone={timezone}, results={results}")
    print(f"[DEBUG] initialdate={repr(initialdate)}, finaldate={repr(finaldate)}")
    print(f"[DEBUG] current_user.email={current_user.email}, is_admin={current_user.is_admin}")
    print(f"[DEBUG] ==================================================")

    try:
        start_time = datetime.utcnow()

        # Enforce results limit from config
        max_results = settings.RESULTS_LIMIT_MAX
        if results > max_results:
            results = max_results
            print(f"[DEBUG] Results limited to {max_results}")

        # Always use cache (no_cache removed from form)
        no_cache = False

        # Get language for error messages
        lang = get_request_language(request)

        # SECURITY: Enforce required domain selection
        if endpoint == "outgoing":
            # Outgoing queries MUST include domain_from
            if not domain_from or domain_from.strip() == "":
                error_msg = get_translation("maillog.domain_from_required", lang)
                print(f"[SECURITY] Outgoing query blocked: domain_from is empty")
                return HTMLResponse(content=f"""
                    <div class="bg-red-50 border-l-4 border-red-500 p-6 rounded-lg">
                        <div class="flex items-start">
                            <div class="flex-shrink-0">
                                <svg class="h-6 w-6 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                                </svg>
                            </div>
                            <div class="ml-4">
                                <h3 class="text-lg font-semibold text-red-900 mb-2">Query Validation Failed</h3>
                                <p class="text-red-700">{error_msg}</p>
                            </div>
                        </div>
                    </div>
                """)

            # Verify domain_from is in user's allowed outgoing domains (case-insensitive comparison)
            allowed_outgoing = DomainPermissionService.get_allowed_domains(
                session, current_user.id, "outgoing"
            )
            # Normalize both sides for case-insensitive comparison
            allowed_outgoing_normalized = {d.lower() for d in allowed_outgoing}
            domain_from_normalized = domain_from.lower().strip()
            print(f"[DEBUG] Checking domain_from='{domain_from_normalized}' against allowed={allowed_outgoing_normalized}")
            if domain_from_normalized not in allowed_outgoing_normalized:
                error_msg = get_translation("maillog.domain_not_permitted", lang)
                return HTMLResponse(content=f"""
                    <div class="bg-red-50 border-l-4 border-red-500 p-6 rounded-lg">
                        <div class="flex items-start">
                            <div class="flex-shrink-0">
                                <svg class="h-6 w-6 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                                </svg>
                            </div>
                            <div class="ml-4">
                                <h3 class="text-lg font-semibold text-red-900 mb-2">Permission Denied</h3>
                                <p class="text-red-700">{error_msg}: <strong>{domain_from}</strong></p>
                            </div>
                        </div>
                    </div>
                """)

        elif endpoint == "incoming":
            # Incoming queries MUST include domain_to
            if not domain_to or domain_to.strip() == "":
                error_msg = get_translation("maillog.domain_to_required", lang)
                print(f"[SECURITY] Incoming query blocked: domain_to is empty")
                return HTMLResponse(content=f"""
                    <div class="bg-red-50 border-l-4 border-red-500 p-6 rounded-lg">
                        <div class="flex items-start">
                            <div class="flex-shrink-0">
                                <svg class="h-6 w-6 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                                </svg>
                            </div>
                            <div class="ml-4">
                                <h3 class="text-lg font-semibold text-red-900 mb-2">Query Validation Failed</h3>
                                <p class="text-red-700">{error_msg}</p>
                            </div>
                        </div>
                    </div>
                """)

            # Verify domain_to is in user's allowed incoming domains (case-insensitive comparison)
            allowed_incoming = DomainPermissionService.get_allowed_domains(
                session, current_user.id, "incoming"
            )
            # Normalize both sides for case-insensitive comparison
            allowed_incoming_normalized = {d.lower() for d in allowed_incoming}
            domain_to_normalized = domain_to.lower().strip()
            print(f"[DEBUG] Checking domain_to='{domain_to_normalized}' against allowed={allowed_incoming_normalized}")
            if domain_to_normalized not in allowed_incoming_normalized:
                error_msg = get_translation("maillog.domain_not_permitted", lang)
                return HTMLResponse(content=f"""
                    <div class="bg-red-50 border-l-4 border-red-500 p-6 rounded-lg">
                        <div class="flex items-start">
                            <div class="flex-shrink-0">
                                <svg class="h-6 w-6 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                                </svg>
                            </div>
                            <div class="ml-4">
                                <h3 class="text-lg font-semibold text-red-900 mb-2">Permission Denied</h3>
                                <p class="text-red-700">{error_msg}: <strong>{domain_to}</strong></p>
                            </div>
                        </div>
                    </div>
                """)

        # Check domain permissions for incoming/outgoing queries (existing validation)
        if endpoint in ("outgoing", "incoming"):
            validation = DomainPermissionService.validate_query_permissions(
                session=session,
                user_id=current_user.id,
                endpoint=endpoint,
                email_from=email_from,
                domain_from=domain_from,
                email_to=email_to,
                domain_to=domain_to
            )

            if not validation["allowed"]:
                # Log denied query to history
                query_params = {
                    "endpoint": endpoint,
                    "email_from": email_from,
                    "domain_from": domain_from,
                    "email_to": email_to,
                    "domain_to": domain_to
                }
                query_params = {k: v for k, v in query_params.items() if v is not None}

                try:
                    history_entry = QueryHistory(
                        user_id=current_user.id,
                        endpoint=endpoint,
                        query_params=query_params,
                        result_count=0,
                        execution_time_ms=0,
                        was_cached=False,
                        was_denied=True,
                        denial_reason=validation["message"]
                    )
                    session.add(history_entry)
                    session.commit()
                except Exception as e:
                    print(f"[WARN] Failed to log denied query: {e}")
                    session.rollback()

                # Return beautiful denial message
                lang = get_request_language(request)
                templates.env.filters["translate"] = create_translate_filter(lang)

                denial_html = f"""
                    <div class="bg-red-50 border-l-4 border-red-500 p-6 rounded-lg">
                        <div class="flex items-start">
                            <div class="flex-shrink-0">
                                <svg class="h-6 w-6 text-red-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                                </svg>
                            </div>
                            <div class="ml-4 flex-1">
                                <h3 class="text-lg font-semibold text-red-900 mb-2">
                                    Query Denied - Permission Required
                                </h3>
                                <p class="text-red-800 mb-3">
                                    {validation["message"]}
                                </p>
                                <div class="mt-4 p-4 bg-white border border-red-200 rounded">
                                    <p class="text-sm font-medium text-gray-900 mb-2">Your current permissions:</p>
                                    <ul class="list-disc list-inside text-sm text-gray-700 space-y-1">
                """

                # Show user's allowed domains
                allowed_domains = DomainPermissionService.get_allowed_domains(
                    session, current_user.id, endpoint
                )
                if allowed_domains:
                    for domain in sorted(allowed_domains):
                        denial_html += f'<li class="text-green-700">✓ {domain}</li>'
                else:
                    denial_html += '<li class="text-red-700">No domains available</li>'

                denial_html += """
                                    </ul>
                                </div>
                                <p class="mt-4 text-sm text-red-700">
                                    Please contact your administrator to request access to additional domains.
                                </p>
                            </div>
                        </div>
                    </div>
                """

                return HTMLResponse(content=denial_html, status_code=403)

        # Execute query based on endpoint
        if endpoint == "outgoing":
            print(f"[DEBUG] Calling maillog_client.query_outgoing...")
            result = await maillog_client.query_outgoing(
                email_from=email_from,
                email_to=email_to,
                domain_from=domain_from,
                domain_to=domain_to,
                subject=subject,
                initialdate=initialdate,
                finaldate=finaldate,
                timezone=timezone,
                results=results,
                no_cache=no_cache
            )
            print(f"[DEBUG] query_outgoing returned, result has {len(result.get('results', []))} items")
        elif endpoint == "incoming":
            result = await maillog_client.query_incoming(
                email_from=email_from,
                email_to=email_to,
                domain_from=domain_from,
                domain_to=domain_to,
                subject=subject,
                initialdate=initialdate,
                finaldate=finaldate,
                timezone=timezone,
                results=results,
                no_cache=no_cache
            )
        else:
            return HTMLResponse(content=f"""
                <div class="bg-red-50 border-l-4 border-red-400 p-4">
                    <div class="flex">
                        <div class="flex-shrink-0">
                            <svg class="h-5 w-5 text-red-400" fill="currentColor" viewBox="0 0 20 20">
                                <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clip-rule="evenodd" />
                            </svg>
                        </div>
                        <div class="ml-3">
                            <p class="text-sm text-red-700">
                                Invalid endpoint: {endpoint}. Must be 'outgoing' or 'incoming'.
                            </p>
                        </div>
                    </div>
                </div>
            """, status_code=400)

        # Apply domain permission filtering for incoming/outgoing queries
        if endpoint in ("outgoing", "incoming"):
            permission_type = endpoint  # 'incoming' or 'outgoing'
            allowed_domains = DomainPermissionService.get_allowed_domains(
                session,
                current_user.id,
                permission_type
            )
            print(f"[DEBUG] User {current_user.email} has {len(allowed_domains)} allowed domains for {permission_type}: {allowed_domains}")

            # Extract messages from result
            messages_before_filter = _extract_messages(result)
            print(f"[DEBUG] Messages before filtering: {len(messages_before_filter)}")

            # Filter messages by permission (checks correct field based on endpoint)
            filtered_messages = DomainPermissionService.filter_messages_by_permission(
                messages_before_filter,
                allowed_domains,
                endpoint
            )
            print(f"[DEBUG] Messages after filtering: {len(filtered_messages)}")

            # Update result with filtered messages
            if "results" in result:
                result["results"] = filtered_messages
            elif "messages" in result:
                result["messages"] = filtered_messages
            elif "data" in result and isinstance(result["data"], dict):
                if "messages" in result["data"]:
                    result["data"]["messages"] = filtered_messages
                elif "results" in result["data"]:
                    result["data"]["results"] = filtered_messages

            # Update total count
            if "total_results" in result:
                result["total_results"] = len(filtered_messages)

        # Calculate execution time
        end_time = datetime.utcnow()
        execution_time_ms = int((end_time - start_time).total_seconds() * 1000)
        print(f"[DEBUG] Query completed in {execution_time_ms}ms")

        # Determine result counts for history/logging
        print(f"[DEBUG] Result keys: {list(result.keys())}")
        messages = _extract_messages(result)
        print(f"[DEBUG] Extracted {len(messages)} messages for rendering")
        total_results = _extract_total_results(result, messages)
        print(f"[DEBUG] total_results resolved to {total_results}")

        # Log query to history
        result_count = total_results
        was_cached = result.get("cached", False)
        print(f"[DEBUG] result_count={result_count}, was_cached={was_cached}")

        query_params = {
            "endpoint": endpoint,
            "email_from": email_from,
            "email_to": email_to,
            "domain_from": domain_from,
            "domain_to": domain_to,
            "subject": subject,
            "timezone": timezone,
            "results": results
        }
        # Remove None values
        query_params = {k: v for k, v in query_params.items() if v is not None}

        history_entry = None
        try:
            print(f"[DEBUG] Creating history entry...")
            history_entry = QueryHistory(
                user_id=current_user.id,
                endpoint=endpoint,
                query_params=query_params,
                result_count=result_count,
                execution_time_ms=execution_time_ms,
                was_cached=was_cached
            )
            print(f"[DEBUG] Adding history entry to session...")
            session.add(history_entry)
            print(f"[DEBUG] Committing session...")
            session.commit()
            print(f"[DEBUG] Session committed successfully")
        except SQLAlchemyError as history_error:
            print(f"[WARN] Failed to persist query history (HTML endpoint): {history_error}")
            session.rollback()
            history_entry = None

        # Format results as HTML (outgoing/incoming only)
        lang = get_request_language(request)
        html = format_messages_html(result, endpoint, execution_time_ms, was_cached, lang)

        print(f"[DEBUG] Returning HTML response, length: {len(html)} bytes")
        return HTMLResponse(content=html)

    except httpx.HTTPStatusError as e:
        error_html = f"""
            <div class="bg-red-50 border-l-4 border-red-400 p-4">
                <div class="flex">
                    <div class="flex-shrink-0">
                        <svg class="h-5 w-5 text-red-400" fill="currentColor" viewBox="0 0 20 20">
                            <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clip-rule="evenodd" />
                        </svg>
                    </div>
                    <div class="ml-3">
                        <p class="text-sm text-red-700">
                            <strong>Maillog API Error:</strong> {e.response.text}
                        </p>
                    </div>
                </div>
            </div>
        """
        return HTMLResponse(content=error_html, status_code=500)
    except Exception as e:
        import traceback
        print(f"[ERROR] Exception in query-html endpoint: {str(e)}")
        print(f"[ERROR] Traceback: {traceback.format_exc()}")
        error_html = f"""
            <div class="bg-red-50 border-l-4 border-red-400 p-4">
                <div class="flex">
                    <div class="flex-shrink-0">
                        <svg class="h-5 w-5 text-red-400" fill="currentColor" viewBox="0 0 20 20">
                            <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clip-rule="evenodd" />
                        </svg>
                    </div>
                    <div class="ml-3">
                        <p class="text-sm text-red-700">
                            <strong>Error:</strong> {str(e)}
                        </p>
                    </div>
                </div>
            </div>
        """
        return HTMLResponse(content=error_html, status_code=500)


def _extract_messages(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Best-effort extraction of message rows from API responses."""

    candidates: List[Any] = []
    if "messages" in payload:
        candidates.append(payload.get("messages"))
    if "results" in payload:
        candidates.append(payload.get("results"))

    data = payload.get("data")
    if isinstance(data, dict):
        if "messages" in data:
            candidates.append(data.get("messages"))
        if "results" in data:
            candidates.append(data.get("results"))

    for candidate in candidates:
        if isinstance(candidate, list):
            return candidate
        if isinstance(candidate, dict):
            # Nested structure like {"messages": [...]} or {"items": [...]}
            nested = candidate.get("messages") or candidate.get("items") or candidate.get("data")
            if isinstance(nested, list):
                return nested

    return []


def _extract_total_results(
    payload: Dict[str, Any],
    fallback_messages: List[Any],
    *,
    _visited: Optional[Set[int]] = None
) -> int:
    """Extract total results count, falling back to list length."""

    if _visited is None:
        _visited = set()

    payload_id = id(payload)
    if payload_id in _visited:
        return len(fallback_messages)
    _visited.add(payload_id)

    possible_keys = [
        "total_results",
        "total_messages",
        "total",
        "count",
    ]

    for key in possible_keys:
        if key in payload:
            raw_value = payload.get(key)
            if isinstance(raw_value, int):
                return raw_value
            if isinstance(raw_value, str):
                try:
                    return int(raw_value)
                except ValueError:
                    continue

    # Check nested metadata
    metadata = payload.get("metadata") or payload.get("_metadata")
    if isinstance(metadata, dict):
        nested_total = _extract_total_results(metadata, fallback_messages, _visited=_visited)
        if nested_total is not None:
            return nested_total

    return len(fallback_messages)


def format_messages_html(result: Dict[str, Any], endpoint: str, execution_time_ms: int, was_cached: bool, lang: str = "en-US") -> str:
    """Format message results as HTML"""
    messages = _extract_messages(result)
    total_results = _extract_total_results(result, messages)

    if not messages:
        no_results = get_translation("maillog.no_results_found", lang)
        try_adjusting = get_translation("maillog.try_adjusting_filters", lang)
        return f"""
            <div class="text-center py-12">
                <svg class="mx-auto h-16 w-16 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-3.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4" />
                </svg>
                <h3 class="mt-4 text-lg font-medium text-gray-900">{no_results}</h3>
                <p class="mt-2 text-sm text-gray-500">{try_adjusting}</p>
            </div>
        """

    # Header with stats
    cached_text = get_translation("maillog.cached", lang)
    cached_badge = f'<span class="ml-2 inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800">{cached_text}</span>' if was_cached else ''

    # Handle singular/plural for messages
    message_s = "s" if total_results != 1 else ""
    found_msg = get_translation("maillog.found_messages", lang).replace("{count}", str(total_results)).replace("{s}", message_s)
    query_exec = get_translation("maillog.query_executed_in", lang).replace("{time}", str(execution_time_ms))

    html_parts = [f"""
        <div class="mb-4 flex items-center justify-between">
            <div>
                <h3 class="text-lg font-semibold text-gray-900">
                    {found_msg}
                    {cached_badge}
                </h3>
                <p class="text-sm text-gray-500">{query_exec}</p>
            </div>
        </div>
        <div class="space-y-4">
    """]

    # Message cards
    for idx, msg in enumerate(messages):
        delivery = msg.get("delivery_summary", {}) if isinstance(msg, dict) else {}
        recipients = msg.get("recipients", []) if isinstance(msg, dict) else []
        if not isinstance(recipients, list):
            recipients = [recipients]

        # Status badge based on overall delivery
        sent_count = delivery.get("sent", 0) if isinstance(delivery, dict) else 0
        bounced_count = delivery.get("bounced", 0) if isinstance(delivery, dict) else 0
        deferred_count = delivery.get("deferred", 0) if isinstance(delivery, dict) else 0

        sent_text = get_translation("maillog.sent", lang)
        bounced_text = get_translation("maillog.bounced", lang)
        deferred_text = get_translation("maillog.deferred", lang)
        unknown_text = get_translation("maillog.unknown", lang)

        if sent_count and sent_count > 0:
            status_badge = f'<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300">{sent_text}</span>'
        elif bounced_count and bounced_count > 0:
            status_badge = f'<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300">{bounced_text}</span>'
        elif deferred_count and deferred_count > 0:
            status_badge = f'<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-300">{deferred_text}</span>'
        else:
            status_badge = f'<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-300">{unknown_text}</span>'

        no_subject = get_translation("maillog.no_subject", lang)
        subject = no_subject
        if isinstance(msg, dict):
            raw_subject = msg.get("subject")
            if raw_subject:
                subject = raw_subject
        subject_display = subject[:80] + "..." if subject and len(subject) > 80 else subject

        sender = "Unknown"
        from_domain = ""
        if isinstance(msg, dict):
            sender = msg.get("from") or msg.get("from_address") or "Unknown"
            from_domain = msg.get("from_domain", "")
        if not sender:
            sender = "Unknown"

        # Build recipient summary for collapsed view
        recipient_emails = []
        for r in recipients:
            if isinstance(r, dict):
                email = r.get("to") or r.get("email") or r.get("address")
                if email:
                    recipient_emails.append(email)
            else:
                recipient_emails.append(str(r))

        recipient_summary = ", ".join(recipient_emails[:2]) if recipient_emails else "Unknown"
        if len(recipient_emails) > 2:
            more_text = get_translation("maillog.more", lang)
            recipient_summary += f" +{len(recipient_emails) - 2} {more_text}"

        queue_id = "N/A"
        timestamp = "N/A"
        server = "N/A"
        instance = "N/A"
        message_id = "N/A"
        client_ip = "N/A"
        sasl_user = ""
        total_recipients = len(recipients)

        if isinstance(msg, dict):
            queue_id = msg.get("postfix_qid") or msg.get("queue_id") or "N/A"
            timestamp = msg.get("datetime") or msg.get("timestamp") or "N/A"
            server = msg.get("server") or msg.get("host") or "N/A"
            instance = msg.get("instance", "N/A")
            message_id = msg.get("message_id", "N/A")
            client_ip = msg.get("client_ip", "N/A")
            sasl_user = msg.get("sasl_user", "")

        # Build detailed recipients HTML
        recipients_detail_html = ""
        if recipients:
            recipients_delivery_title = get_translation("maillog.recipients_delivery_details", lang)
            recipients_detail_html = '<div class="mt-4 space-y-3">'
            recipients_detail_html += f'<h4 class="text-sm font-semibold text-gray-900 dark:text-gray-100 mb-2">{recipients_delivery_title}</h4>'

            for recipient in recipients:
                if not isinstance(recipient, dict):
                    continue

                rcpt_email = recipient.get("to") or recipient.get("email") or "Unknown"
                rcpt_domain = recipient.get("to_domain", "")
                rcpt_action = recipient.get("action", "unknown")
                rcpt_datetime = recipient.get("datetime", "")
                rcpt_delay = recipient.get("delay", "")
                rcpt_relay_msg = recipient.get("relay_msg", "")
                rcpt_relay_hostname = recipient.get("relay_hostname", "")
                rcpt_relay_ip = recipient.get("relay_ip", "")

                # Status badge for individual recipient
                status_sent_icon = get_translation("maillog.status_sent", lang)
                status_bounced_icon = get_translation("maillog.status_bounced", lang)
                status_deferred_icon = get_translation("maillog.status_deferred", lang)
                status_unknown_icon = get_translation("maillog.status_unknown", lang)

                if rcpt_action == "sent":
                    rcpt_badge = f'<span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300">{status_sent_icon}</span>'
                    border_color = "border-green-200 dark:border-green-800"
                    bg_color = "bg-green-50 dark:bg-green-900/10"
                elif rcpt_action == "bounced":
                    rcpt_badge = f'<span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300">{status_bounced_icon}</span>'
                    border_color = "border-red-200 dark:border-red-800"
                    bg_color = "bg-red-50 dark:bg-red-900/10"
                elif rcpt_action == "deferred":
                    rcpt_badge = f'<span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-yellow-100 text-yellow-800 dark:bg-yellow-900/30 dark:text-yellow-300">{status_deferred_icon}</span>'
                    border_color = "border-yellow-200 dark:border-yellow-800"
                    bg_color = "bg-yellow-50 dark:bg-yellow-900/10"
                else:
                    rcpt_badge = f'<span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-gray-100 text-gray-800 dark:bg-gray-700 dark:text-gray-300">{status_unknown_icon}</span>'
                    border_color = "border-gray-200 dark:border-gray-700"
                    bg_color = "bg-gray-50 dark:bg-gray-800/50"

                # Get label translations
                delivered_label = get_translation("maillog.delivered_label", lang)
                delay_label = get_translation("maillog.delay_label", lang)
                relay_label = get_translation("maillog.relay_label", lang)
                response_label = get_translation("maillog.response_label", lang)

                recipients_detail_html += f'''
                    <div class="border {border_color} {bg_color} rounded-lg p-3">
                        <div class="flex items-start justify-between mb-2">
                            <div class="flex-1">
                                <div class="font-medium text-gray-900 dark:text-gray-100">{rcpt_email}</div>
                                {f'<div class="text-xs text-gray-500 dark:text-gray-400">{rcpt_domain}</div>' if rcpt_domain else ''}
                            </div>
                            {rcpt_badge}
                        </div>
                        <div class="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
                            {f'<div><span class="text-gray-600 dark:text-gray-400">{delivered_label}</span> <span class="text-gray-900 dark:text-gray-100">{rcpt_datetime}</span></div>' if rcpt_datetime else ''}
                            {f'<div><span class="text-gray-600 dark:text-gray-400">{delay_label}</span> <span class="text-gray-900 dark:text-gray-100 font-mono">{rcpt_delay}s</span></div>' if rcpt_delay else ''}
                            {f'<div class="col-span-full"><span class="text-gray-600 dark:text-gray-400">{relay_label}</span> <span class="text-gray-900 dark:text-gray-100">{rcpt_relay_hostname or rcpt_relay_ip}</span></div>' if (rcpt_relay_hostname or rcpt_relay_ip) else ''}
                            {f'<div class="col-span-full"><span class="text-gray-600 dark:text-gray-400">{response_label}</span> <span class="text-gray-900 dark:text-gray-100 text-xs">{rcpt_relay_msg[:150]}{"..." if len(rcpt_relay_msg) > 150 else ""}</span></div>' if rcpt_relay_msg else ''}
                        </div>
                    </div>
                '''
            recipients_detail_html += '</div>'

        # Get all label translations for the card
        queue_id_label = get_translation("maillog.queue_id_label", lang)
        time_label = get_translation("maillog.time_label", lang)
        server_label = get_translation("maillog.server_label", lang)
        recipients_label = get_translation("maillog.recipients_label", lang)
        message_details_title = get_translation("maillog.message_details", lang)
        from_label = get_translation("maillog.from_label", lang)
        instance_label = get_translation("maillog.instance_label", lang)
        message_id_label = get_translation("maillog.message_id_label", lang)
        client_ip_label = get_translation("maillog.client_ip_label", lang)
        sasl_user_label = get_translation("maillog.sasl_user_label", lang)
        subject_label = get_translation("maillog.subject_label", lang)

        html_parts.append(f"""
            <div x-data="{{expanded: false}}" class="bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg overflow-hidden hover:shadow-md transition-shadow">
                <!-- Summary (always visible) -->
                <div class="p-4 cursor-pointer" @click="expanded = !expanded">
                    <div class="flex items-start justify-between mb-3">
                        <div class="flex-1">
                            <div class="flex items-center space-x-2 mb-1">
                                <span class="font-medium text-gray-900 dark:text-gray-100">{sender}</span>
                                <svg class="h-4 w-4 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 7l5 5m0 0l-5 5m5-5H6" />
                                </svg>
                                <span class="text-gray-600 dark:text-gray-300">{recipient_summary}</span>
                            </div>
                            <p class="text-sm text-gray-700 dark:text-gray-300 font-medium">{subject_display}</p>
                        </div>
                        <div class="flex items-center space-x-2 ml-4">
                            {status_badge}
                            <!-- Expand/Collapse Icon -->
                            <svg x-show="!expanded" class="h-5 w-5 text-gray-400 dark:text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" />
                            </svg>
                            <svg x-show="expanded" class="h-5 w-5 text-gray-400 dark:text-gray-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" style="display: none;">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 15l7-7 7 7" />
                            </svg>
                        </div>
                    </div>
                    <div class="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                        <div>
                            <span class="text-gray-500 dark:text-gray-400">{queue_id_label}</span>
                            <span class="ml-1 font-mono text-gray-900 dark:text-gray-100">{queue_id}</span>
                        </div>
                        <div>
                            <span class="text-gray-500 dark:text-gray-400">{time_label}</span>
                            <span class="ml-1 text-gray-900 dark:text-gray-100">{timestamp}</span>
                        </div>
                        <div>
                            <span class="text-gray-500 dark:text-gray-400">{server_label}</span>
                            <span class="ml-1 text-gray-900 dark:text-gray-100">{server}</span>
                        </div>
                        <div>
                            <span class="text-gray-500 dark:text-gray-400">{recipients_label}</span>
                            <span class="ml-1 text-gray-900 dark:text-gray-100">{total_recipients}</span>
                        </div>
                    </div>
                </div>

                <!-- Expanded Details -->
                <div x-show="expanded" x-collapse style="display: none;">
                    <div class="border-t border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800 p-4">
                        <!-- Full Message Details -->
                        <div class="mb-4">
                            <h4 class="text-sm font-semibold text-gray-900 dark:text-gray-100 mb-2">{message_details_title}</h4>
                            <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                                <div>
                                    <span class="text-gray-600 dark:text-gray-400">{from_label}</span>
                                    <span class="ml-1 text-gray-900 dark:text-gray-100">{sender}</span>
                                    {f'<span class="text-gray-500 dark:text-gray-400"> ({from_domain})</span>' if from_domain else ''}
                                </div>
                                <div>
                                    <span class="text-gray-600 dark:text-gray-400">{queue_id_label}</span>
                                    <span class="ml-1 font-mono text-gray-900 dark:text-gray-100">{queue_id}</span>
                                </div>
                                <div>
                                    <span class="text-gray-600 dark:text-gray-400">{server_label}</span>
                                    <span class="ml-1 text-gray-900 dark:text-gray-100">{server}</span>
                                </div>
                                <div>
                                    <span class="text-gray-600 dark:text-gray-400">{instance_label}</span>
                                    <span class="ml-1 text-gray-900 dark:text-gray-100">{instance}</span>
                                </div>
                                {f'<div><span class="text-gray-600 dark:text-gray-400">{message_id_label}</span> <span class="ml-1 font-mono text-gray-900 dark:text-gray-100 text-xs break-all">{message_id}</span></div>' if message_id != "N/A" else ''}
                                {f'<div><span class="text-gray-600 dark:text-gray-400">{client_ip_label}</span> <span class="ml-1 text-gray-900 dark:text-gray-100">{client_ip}</span></div>' if client_ip != "N/A" else ''}
                                {f'<div><span class="text-gray-600 dark:text-gray-400">{sasl_user_label}</span> <span class="ml-1 text-gray-900 dark:text-gray-100">{sasl_user}</span></div>' if sasl_user else ''}
                                <div class="col-span-full">
                                    <span class="text-gray-600 dark:text-gray-400">{subject_label}</span>
                                    <span class="ml-1 text-gray-900 dark:text-gray-100">{subject}</span>
                                </div>
                            </div>
                        </div>

                        <!-- Recipients Details -->
                        {recipients_detail_html}
                    </div>
                </div>
            </div>
        """)

    html_parts.append("</div>")
    return "".join(html_parts)


def format_stats_html(result: Dict[str, Any], execution_time_ms: int, was_cached: bool) -> str:
    """Format stats results as beautiful HTML cards"""

    # Extract statistics data
    stats = result.get("statistics", {})
    args = result.get("args", {})

    # Extract key metrics
    total_messages = stats.get("total_messages", 0)
    total_recipients = stats.get("total_recipients", 0)
    delivery_status = stats.get("delivery_status", {})

    # Extract delivery status counts
    sent = delivery_status.get("sent", {})
    sent_messages = sent.get("messages", 0)
    sent_recipients = sent.get("recipients", 0)

    bounced = delivery_status.get("bounced", {})
    bounced_messages = bounced.get("messages", 0)
    bounced_recipients = bounced.get("recipients", 0)

    deferred = delivery_status.get("deferred", {})
    deferred_messages = deferred.get("messages", 0)
    deferred_recipients = deferred.get("recipients", 0)

    other = delivery_status.get("other", {})
    other_messages = other.get("messages", 0)
    other_recipients = other.get("recipients", 0)

    # Calculate percentages for visual bars
    sent_pct = (sent_messages / total_messages * 100) if total_messages > 0 else 0
    bounced_pct = (bounced_messages / total_messages * 100) if total_messages > 0 else 0
    deferred_pct = (deferred_messages / total_messages * 100) if total_messages > 0 else 0
    other_pct = (other_messages / total_messages * 100) if total_messages > 0 else 0

    # Format query parameters
    query_type = args.get("type", "Unknown")
    query_value = args.get("value", "N/A")
    query_timezone = args.get("timezone", "UTC")
    query_unlimited = "Yes" if args.get("unlimited") == "true" else "No"
    query_no_cache = "Yes" if args.get("no_cache") == "true" else "No"

    html = f"""
    <div class="space-y-6">
        <!-- Header with Query Info -->
        <div class="bg-gradient-to-r from-blue-500 to-blue-600 rounded-lg shadow-md p-6 text-white">
            <div class="flex items-center justify-between">
                <div>
                    <h3 class="text-2xl font-bold">Statistics Report</h3>
                    <p class="mt-1 text-blue-100">Aggregated by: <span class="font-semibold">{query_type}</span></p>
                    <p class="mt-1 text-blue-100">Value: <span class="font-semibold">{query_value}</span></p>
                </div>
                <div class="text-right">
                    <div class="text-3xl font-bold">{total_messages:,}</div>
                    <div class="text-sm text-blue-100">Total Messages</div>
                </div>
            </div>
        </div>

        <!-- Summary Cards -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <!-- Total Messages Card -->
            <div class="bg-white rounded-lg shadow-md p-6 border-l-4 border-blue-500">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm font-medium text-gray-500 uppercase">Total Messages</p>
                        <p class="mt-2 text-3xl font-bold text-gray-900">{total_messages:,}</p>
                    </div>
                    <div class="p-3 bg-blue-100 rounded-full">
                        <svg class="h-8 w-8 text-blue-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
                        </svg>
                    </div>
                </div>
            </div>

            <!-- Total Recipients Card -->
            <div class="bg-white rounded-lg shadow-md p-6 border-l-4 border-purple-500">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm font-medium text-gray-500 uppercase">Total Recipients</p>
                        <p class="mt-2 text-3xl font-bold text-gray-900">{total_recipients:,}</p>
                    </div>
                    <div class="p-3 bg-purple-100 rounded-full">
                        <svg class="h-8 w-8 text-purple-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
                        </svg>
                    </div>
                </div>
            </div>
        </div>

        <!-- Delivery Status Breakdown -->
        <div class="bg-white rounded-lg shadow-md p-6">
            <h4 class="text-lg font-semibold text-gray-900 mb-6 flex items-center">
                <svg class="h-5 w-5 mr-2 text-gray-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
                </svg>
                Delivery Status Breakdown
            </h4>

            <div class="space-y-4">
                <!-- Sent Status -->
                <div class="border border-green-200 rounded-lg p-4 bg-green-50">
                    <div class="flex items-center justify-between mb-2">
                        <div class="flex items-center">
                            <div class="w-3 h-3 bg-green-500 rounded-full mr-3"></div>
                            <span class="font-semibold text-gray-900">Sent</span>
                        </div>
                        <div class="text-right">
                            <div class="text-lg font-bold text-green-700">{sent_messages:,}</div>
                            <div class="text-xs text-gray-500">{sent_recipients:,} recipients</div>
                        </div>
                    </div>
                    <div class="w-full bg-gray-200 rounded-full h-2">
                        <div class="bg-green-500 h-2 rounded-full" style="width: {sent_pct:.1f}%"></div>
                    </div>
                    <div class="mt-1 text-xs text-gray-600 text-right">{sent_pct:.1f}%</div>
                </div>

                <!-- Bounced Status -->
                <div class="border border-red-200 rounded-lg p-4 bg-red-50">
                    <div class="flex items-center justify-between mb-2">
                        <div class="flex items-center">
                            <div class="w-3 h-3 bg-red-500 rounded-full mr-3"></div>
                            <span class="font-semibold text-gray-900">Bounced</span>
                        </div>
                        <div class="text-right">
                            <div class="text-lg font-bold text-red-700">{bounced_messages:,}</div>
                            <div class="text-xs text-gray-500">{bounced_recipients:,} recipients</div>
                        </div>
                    </div>
                    <div class="w-full bg-gray-200 rounded-full h-2">
                        <div class="bg-red-500 h-2 rounded-full" style="width: {bounced_pct:.1f}%"></div>
                    </div>
                    <div class="mt-1 text-xs text-gray-600 text-right">{bounced_pct:.1f}%</div>
                </div>

                <!-- Deferred Status -->
                <div class="border border-yellow-200 rounded-lg p-4 bg-yellow-50">
                    <div class="flex items-center justify-between mb-2">
                        <div class="flex items-center">
                            <div class="w-3 h-3 bg-yellow-500 rounded-full mr-3"></div>
                            <span class="font-semibold text-gray-900">Deferred</span>
                        </div>
                        <div class="text-right">
                            <div class="text-lg font-bold text-yellow-700">{deferred_messages:,}</div>
                            <div class="text-xs text-gray-500">{deferred_recipients:,} recipients</div>
                        </div>
                    </div>
                    <div class="w-full bg-gray-200 rounded-full h-2">
                        <div class="bg-yellow-500 h-2 rounded-full" style="width: {deferred_pct:.1f}%"></div>
                    </div>
                    <div class="mt-1 text-xs text-gray-600 text-right">{deferred_pct:.1f}%</div>
                </div>

                <!-- Other Status -->
                <div class="border border-gray-200 rounded-lg p-4 bg-gray-50">
                    <div class="flex items-center justify-between mb-2">
                        <div class="flex items-center">
                            <div class="w-3 h-3 bg-gray-500 rounded-full mr-3"></div>
                            <span class="font-semibold text-gray-900">Other</span>
                        </div>
                        <div class="text-right">
                            <div class="text-lg font-bold text-gray-700">{other_messages:,}</div>
                            <div class="text-xs text-gray-500">{other_recipients:,} recipients</div>
                        </div>
                    </div>
                    <div class="w-full bg-gray-200 rounded-full h-2">
                        <div class="bg-gray-500 h-2 rounded-full" style="width: {other_pct:.1f}%"></div>
                    </div>
                    <div class="mt-1 text-xs text-gray-600 text-right">{other_pct:.1f}%</div>
                </div>
            </div>
        </div>

        <!-- Query Parameters -->
        <div class="bg-gray-50 rounded-lg border border-gray-200 p-4">
            <h5 class="text-sm font-semibold text-gray-700 mb-3">Query Parameters</h5>
            <div class="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
                <div>
                    <span class="text-gray-500">Timezone:</span>
                    <span class="ml-2 font-medium text-gray-900">{query_timezone}</span>
                </div>
                <div>
                    <span class="text-gray-500">Unlimited:</span>
                    <span class="ml-2 font-medium text-gray-900">{query_unlimited}</span>
                </div>
                <div>
                    <span class="text-gray-500">No Cache:</span>
                    <span class="ml-2 font-medium text-gray-900">{query_no_cache}</span>
                </div>
                <div>
                    <span class="text-gray-500">Execution:</span>
                    <span class="ml-2 font-medium text-gray-900">{execution_time_ms}ms</span>
                    {' <span class="text-blue-600 text-xs">(cached)</span>' if was_cached else ''}
                </div>
            </div>
        </div>
    </div>
    """

    return html


def _wants_html(request: Request) -> bool:
    """Determine if the caller expects HTML (HTMX or Accept header)."""
    if request.headers.get("HX-Request", "").lower() == "true":
        return True

    accept = request.headers.get("accept", "")
    return "text/html" in accept.lower()


ENDPOINT_LABELS = {
    "outgoing": "Outgoing Messages",
    "incoming": "Incoming Messages",
    "stats": "Statistics",
}


def _format_datetime(dt: Optional[datetime]) -> str:
    if not dt:
        return "–"
    return dt.strftime("%Y-%m-%d %H:%M:%S UTC")


def _format_filter_badges(params: Optional[Dict[str, Any]], lang: str = "en") -> List[str]:
    """
    Format query parameters as human-readable badges with translations.

    Args:
        params: Query parameters dictionary
        lang: Language code for translations (en, pt, etc.)

    Returns:
        List of formatted badge strings
    """
    if not params:
        return []

    # Mapping of parameter keys to translation keys
    filter_translations = {
        "results": "maillog.filter_results",
        "endpoint": "maillog.filter_endpoint",
        "timezone": "maillog.filter_timezone",
        "initialdate": "maillog.filter_initialdate",
        "finaldate": "maillog.filter_finaldate",
        "email_from": "maillog.filter_email_from",
        "email_to": "maillog.filter_email_to",
        "domain_from": "maillog.filter_domain_from",
        "domain_to": "maillog.filter_domain_to",
        "subject": "maillog.filter_subject",
        "message_id": "maillog.filter_message_id",
        "client_ip": "maillog.filter_client_ip",
        "sasl_user": "maillog.filter_sasl_user",
        "sasl_domain": "maillog.filter_sasl_domain",
        "postfix_qid": "maillog.filter_postfix_qid",
        "no_cache": "maillog.filter_no_cache",
    }

    badges: List[str] = []
    for key, value in params.items():
        if value in (None, "", [], {}, False):
            continue
        if isinstance(value, bool):
            value = "Yes" if value else "No"

        # Get translated label or fallback to title case
        translation_key = filter_translations.get(key)
        if translation_key:
            label = get_translation(translation_key, lang)
        else:
            label = key.replace('_', ' ').title()

        badges.append(f"{label}: {value}")
        if len(badges) >= 6:
            break
    return badges


def _generate_query_name(params: Optional[Dict[str, Any]], endpoint: str) -> str:
    """
    Generate a descriptive name for a query based on its parameters.
    Prioritizes the most significant search criteria.
    """
    if not params:
        return "Empty Query"

    # Priority order for generating name
    priority_fields = {
        "email_from": "From: {value}",
        "email_to": "To: {value}",
        "subject": "Subject: {value}",
        "domain_from": "Domain: {value}",
        "domain_to": "Domain: {value}",
        "sasl_user": "SASL: {value}",
        "message_id": "Message ID: {value}",
        "postfix_qid": "Queue ID: {value}",
    }

    # Find the first meaningful parameter
    for field, template in priority_fields.items():
        value = params.get(field)
        if value and value not in ("", None):
            # Truncate long values
            if len(str(value)) > 40:
                value = str(value)[:37] + "..."
            return template.format(value=value)

    # If date range is specified
    if params.get("initialdate") or params.get("finaldate"):
        initial = params.get("initialdate", "")
        final = params.get("finaldate", "")
        if initial and final:
            return f"Date Range: {initial} - {final}"
        elif initial:
            return f"From: {initial}"
        elif final:
            return f"Until: {final}"

    # Fallback to endpoint type
    return f"{endpoint.title()} Query"


def _serialize_saved_query(query: SavedQuery, lang: str = "en") -> Dict[str, Any]:
    # Translate endpoint label
    endpoint_translation_keys = {
        "outgoing": "maillog.outgoing_messages",
        "incoming": "maillog.incoming_messages",
        "stats": "maillog.statistics",
    }
    endpoint_key = endpoint_translation_keys.get(query.endpoint)
    endpoint_label = get_translation(endpoint_key, lang) if endpoint_key else query.endpoint.title()

    return {
        "id": str(query.id),
        "name": query.name,
        "endpoint": query.endpoint,
        "endpoint_label": endpoint_label,
        "description": query.description,
        "saved_at": _format_datetime(query.created_at),
        "filters": _format_filter_badges(query.query_params, lang),
        "query_params": query.query_params,  # Include for JavaScript form loading
    }


def _serialize_history_entry(entry: QueryHistory, lang: str = "en") -> Dict[str, Any]:
    # Translate endpoint label
    endpoint_translation_keys = {
        "outgoing": "maillog.outgoing_messages",
        "incoming": "maillog.incoming_messages",
        "stats": "maillog.statistics",
    }
    endpoint_key = endpoint_translation_keys.get(entry.endpoint)
    endpoint_label = get_translation(endpoint_key, lang) if endpoint_key else entry.endpoint.title()

    return {
        "id": str(entry.id),
        "endpoint": entry.endpoint,
        "endpoint_label": endpoint_label,
        "query_name": _generate_query_name(entry.query_params, entry.endpoint),
        "result_count": entry.result_count,
        "execution_time_ms": entry.execution_time_ms,
        "was_cached": entry.was_cached,
        "was_denied": entry.was_denied,
        "denial_reason": entry.denial_reason,
        "executed_at": _format_datetime(entry.executed_at),
        "filters": _format_filter_badges(entry.query_params, lang),
    }


@router.get("/health")
async def check_maillog_api_health():
    """Check maillog API health"""
    try:
        return await maillog_client.health_check()
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Maillog API is unavailable: {str(e)}"
        )


# ============================================================================
# Export Endpoints
# ============================================================================

@router.post("/export-csv")
async def export_to_csv(
    endpoint: str = Form(...),
    timezone: str = Form("UTC"),
    results: int = Form(100),
    email_from: Optional[str] = Form(None),
    email_to: Optional[str] = Form(None),
    domain_from: Optional[str] = Form(None),
    domain_to: Optional[str] = Form(None),
    subject: Optional[str] = Form(None),
    initialdate: Optional[str] = Form(None),
    finaldate: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """Export query results to CSV"""
    from app.core.config import settings

    try:
        # Enforce results limit
        max_results = settings.RESULTS_LIMIT_MAX
        if results > max_results:
            results = max_results

        # Security: Enforce domain validation (same as query-html)
        if endpoint == "outgoing":
            if not domain_from or domain_from.strip() == "":
                raise HTTPException(400, "Domain From is required for outgoing queries")

            allowed_outgoing = DomainPermissionService.get_allowed_domains(session, current_user.id, "outgoing")
            allowed_outgoing_normalized = {d.lower() for d in allowed_outgoing}
            if domain_from.lower().strip() not in allowed_outgoing_normalized:
                raise HTTPException(403, f"You do not have permission to query domain: {domain_from}")

        elif endpoint == "incoming":
            if not domain_to or domain_to.strip() == "":
                raise HTTPException(400, "Domain To is required for incoming queries")

            allowed_incoming = DomainPermissionService.get_allowed_domains(session, current_user.id, "incoming")
            allowed_incoming_normalized = {d.lower() for d in allowed_incoming}
            if domain_to.lower().strip() not in allowed_incoming_normalized:
                raise HTTPException(403, f"You do not have permission to query domain: {domain_to}")

        # Execute query
        if endpoint == "outgoing":
            result = await maillog_client.query_outgoing(
                email_from=email_from,
                email_to=email_to,
                domain_from=domain_from,
                domain_to=domain_to,
                subject=subject,
                initialdate=initialdate,
                finaldate=finaldate,
                timezone=timezone,
                results=results,
                no_cache=False
            )
        elif endpoint == "incoming":
            result = await maillog_client.query_incoming(
                email_from=email_from,
                email_to=email_to,
                domain_from=domain_from,
                domain_to=domain_to,
                subject=subject,
                initialdate=initialdate,
                finaldate=finaldate,
                timezone=timezone,
                results=results,
                no_cache=False
            )
        else:
            raise HTTPException(400, "CSV export only supported for outgoing/incoming")

        # Apply domain permission filtering
        messages = _extract_messages(result)
        allowed_domains = DomainPermissionService.get_allowed_domains(session, current_user.id, endpoint)
        filtered_messages = DomainPermissionService.filter_messages_by_permission(messages, allowed_domains, endpoint)

        # Create CSV in memory
        output = io.StringIO()
        if filtered_messages:
            # Get all unique keys from messages
            fieldnames = set()
            for msg in filtered_messages:
                fieldnames.update(msg.keys())
            fieldnames = sorted(list(fieldnames))

            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(filtered_messages)

        # Return as downloadable file
        output.seek(0)
        filename = f"maillog_export_{endpoint}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"

        return StreamingResponse(
            io.BytesIO(output.getvalue().encode('utf-8')),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Export failed: {str(e)}")


@router.post("/export-json")
async def export_to_json(
    endpoint: str = Form(...),
    timezone: str = Form("UTC"),
    results: int = Form(100),
    email_from: Optional[str] = Form(None),
    email_to: Optional[str] = Form(None),
    domain_from: Optional[str] = Form(None),
    domain_to: Optional[str] = Form(None),
    subject: Optional[str] = Form(None),
    initialdate: Optional[str] = Form(None),
    finaldate: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """Export query results to JSON"""
    from app.core.config import settings

    try:
        # Enforce results limit
        max_results = settings.RESULTS_LIMIT_MAX
        if results > max_results:
            results = max_results

        # Security: Enforce domain validation (same as query-html)
        if endpoint == "outgoing":
            if not domain_from or domain_from.strip() == "":
                raise HTTPException(400, "Domain From is required for outgoing queries")

            allowed_outgoing = DomainPermissionService.get_allowed_domains(session, current_user.id, "outgoing")
            allowed_outgoing_normalized = {d.lower() for d in allowed_outgoing}
            if domain_from.lower().strip() not in allowed_outgoing_normalized:
                raise HTTPException(403, f"You do not have permission to query domain: {domain_from}")

        elif endpoint == "incoming":
            if not domain_to or domain_to.strip() == "":
                raise HTTPException(400, "Domain To is required for incoming queries")

            allowed_incoming = DomainPermissionService.get_allowed_domains(session, current_user.id, "incoming")
            allowed_incoming_normalized = {d.lower() for d in allowed_incoming}
            if domain_to.lower().strip() not in allowed_incoming_normalized:
                raise HTTPException(403, f"You do not have permission to query domain: {domain_to}")

        # Execute query
        if endpoint == "outgoing":
            result = await maillog_client.query_outgoing(
                email_from=email_from,
                email_to=email_to,
                domain_from=domain_from,
                domain_to=domain_to,
                subject=subject,
                initialdate=initialdate,
                finaldate=finaldate,
                timezone=timezone,
                results=results,
                no_cache=False
            )
        elif endpoint == "incoming":
            result = await maillog_client.query_incoming(
                email_from=email_from,
                email_to=email_to,
                domain_from=domain_from,
                domain_to=domain_to,
                subject=subject,
                initialdate=initialdate,
                finaldate=finaldate,
                timezone=timezone,
                results=results,
                no_cache=False
            )
        else:
            raise HTTPException(400, "JSON export only supported for outgoing/incoming")

        # Apply domain permission filtering
        messages = _extract_messages(result)
        allowed_domains = DomainPermissionService.get_allowed_domains(session, current_user.id, endpoint)
        filtered_messages = DomainPermissionService.filter_messages_by_permission(messages, allowed_domains, endpoint)

        # Update result with filtered messages
        export_data = {
            "endpoint": endpoint,
            "total_results": len(filtered_messages),
            "cached": result.get("cached", False),
            "query_parameters": {
                "endpoint": endpoint,
                "email_from": email_from,
                "email_to": email_to,
                "domain_from": domain_from,
                "domain_to": domain_to,
                "subject": subject,
                "initialdate": initialdate,
                "finaldate": finaldate,
                "timezone": timezone,
                "results": results
            },
            "messages": filtered_messages
        }

        # Return as downloadable file
        filename = f"maillog_export_{endpoint}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        json_str = json.dumps(export_data, indent=2, default=str)

        return StreamingResponse(
            io.BytesIO(json_str.encode('utf-8')),
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Export failed: {str(e)}")


# ============================================================================
# Saved Queries Endpoints
# ============================================================================

@router.get("/saved-queries")
async def list_saved_queries(
    request: Request,
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """List user's saved queries"""
    queries = session.exec(
        select(SavedQuery)
        .where(
            SavedQuery.user_id == current_user.id,
            SavedQuery.is_deleted == False
        )
        .order_by(SavedQuery.created_at.desc())
    ).all()

    if _wants_html(request):
        # Set language for translation
        lang = get_request_language(request)
        templates.env.filters["translate"] = create_translate_filter(lang)

        rendered_queries = [_serialize_saved_query(q, lang) for q in queries]
        return templates.TemplateResponse(
            "partials/saved_queries_list.html",
            {"request": request, "queries": rendered_queries}
        )

    return [SavedQueryResponse.model_validate(q.model_dump()) for q in queries]


@router.post("/saved-queries", response_model=SavedQueryResponse, status_code=status.HTTP_201_CREATED)
async def create_saved_query(
    query_data: SavedQueryCreate,
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """Save a query for later use"""
    saved_query = SavedQuery(
        user_id=current_user.id,
        name=query_data.name,
        endpoint=query_data.endpoint,
        query_params=query_data.query_params,
        description=query_data.description
    )

    session.add(saved_query)
    session.commit()
    session.refresh(saved_query)

    return saved_query


@router.delete("/saved-queries/{query_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saved_query(
    query_id: UUID,
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """Delete a saved query (soft delete)"""
    query = session.exec(
        select(SavedQuery)
        .where(
            SavedQuery.id == query_id,
            SavedQuery.user_id == current_user.id,
            SavedQuery.is_deleted == False
        )
    ).first()

    if not query:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved query not found"
        )

    # Soft delete: mark as deleted instead of removing from database
    query.is_deleted = True
    query.deleted_at = datetime.utcnow()
    session.add(query)
    session.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ============================================================================
# Query History Endpoints
# ============================================================================

@router.get("/history")
async def get_query_history(
    request: Request,
    limit: int = 20,
    current_user: User = Depends(get_current_user_from_db),
    session: Session = Depends(get_session)
):
    """Get user's recent query history"""
    history = session.exec(
        select(QueryHistory)
        .where(QueryHistory.user_id == current_user.id)
        .order_by(QueryHistory.executed_at.desc())
        .limit(limit)
    ).all()

    if _wants_html(request):
        # Set language for translation
        lang = get_request_language(request)
        templates.env.filters["translate"] = create_translate_filter(lang)

        rendered_history = [_serialize_history_entry(h, lang) for h in history]
        return templates.TemplateResponse(
            "partials/query_history_list.html",
            {"request": request, "history": rendered_history}
        )

    return {
        "history": [
            {
                "id": str(h.id),
                "endpoint": h.endpoint,
                "query_params": h.query_params,
                "result_count": h.result_count,
                "execution_time_ms": h.execution_time_ms,
                "was_cached": h.was_cached,
                "executed_at": h.executed_at.isoformat()
            }
            for h in history
        ]
    }
