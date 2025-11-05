"""
Activity Logger Utility
Simplified logging for basic audit trail - logs to Python logger instead of database
"""

from typing import Optional, Dict, Any
from uuid import UUID
from datetime import datetime
from sqlmodel import Session
from fastapi import Request
import logging
import json

from app.models.user import User

logger = logging.getLogger(__name__)


class ActivityLogger:
    """Utility class for logging user activities to Python logger"""

    def __init__(self, session: Session):
        self.session = session

    def log(
        self,
        user: User,
        action: str,
        resource_type: str,
        resource_id: Optional[UUID] = None,
        details: Optional[Dict[str, Any]] = None,
        status: str = "success",
        error_message: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> None:
        """
        Log a user activity to Python logger

        Args:
            user: User performing the action
            action: Action type (create, read, update, delete, login, etc.)
            resource_type: Type of resource (user, service, domain, etc.)
            resource_id: ID of the affected resource (optional)
            details: Additional details as JSON (optional)
            status: Result status (success, failure, error, pending)
            error_message: Error details if action failed (optional)
            ip_address: Client IP address (optional)
            user_agent: Client user agent (optional)
        """
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "user_id": str(user.id),
            "user_email": user.email,
            "organization_id": str(user.organization_id) if user.organization_id else None,
            "action": action,
            "resource_type": resource_type,
            "resource_id": str(resource_id) if resource_id else None,
            "status": status,
            "details": details or {},
            "error_message": error_message,
            "ip_address": ip_address,
            "user_agent": user_agent
        }

        log_message = f"Activity: {action} on {resource_type} by {user.email} - {status}"

        if status == "success":
            logger.info(log_message, extra={"activity": log_data})
        elif status in ["error", "failure"]:
            logger.error(log_message, extra={"activity": log_data})
        else:
            logger.warning(log_message, extra={"activity": log_data})

    def log_from_request(
        self,
        request: Request,
        user: User,
        action: str,
        resource_type: str,
        resource_id: Optional[UUID] = None,
        details: Optional[Dict[str, Any]] = None,
        status: str = "success",
        error_message: Optional[str] = None
    ) -> None:
        """
        Log activity with automatic extraction of request metadata

        Args:
            request: FastAPI Request object
            user: User performing the action
            action: Action type
            resource_type: Type of resource
            resource_id: ID of the affected resource (optional)
            details: Additional details (optional)
            status: Result status
            error_message: Error details (optional)
        """
        # Extract IP address
        ip_address = None
        if request.client:
            ip_address = request.client.host

        # Check for forwarded IP (behind proxy)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            ip_address = forwarded_for.split(",")[0].strip()

        # Extract user agent
        user_agent = request.headers.get("User-Agent")

        self.log(
            user=user,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            status=status,
            error_message=error_message,
            ip_address=ip_address,
            user_agent=user_agent
        )


# Convenience functions
def log_activity(
    session: Session,
    user: User,
    action: str,
    resource_type: str,
    resource_id: Optional[UUID] = None,
    details: Optional[Dict[str, Any]] = None,
    status: str = "success",
    error_message: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None
) -> None:
    """Convenience function to log an activity"""
    activity_logger = ActivityLogger(session)
    activity_logger.log(
        user=user,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        status=status,
        error_message=error_message,
        ip_address=ip_address,
        user_agent=user_agent
    )


def log_activity_from_request(
    session: Session,
    request: Request,
    user: User,
    action: str,
    resource_type: str,
    resource_id: Optional[UUID] = None,
    details: Optional[Dict[str, Any]] = None,
    status: str = "success",
    error_message: Optional[str] = None
) -> None:
    """Convenience function to log activity from request"""
    activity_logger = ActivityLogger(session)
    activity_logger.log_from_request(
        request=request,
        user=user,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        status=status,
        error_message=error_message
    )


# Action type constants for consistency
class Action:
    """Standard action types"""
    # CRUD operations
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"

    # Authentication
    LOGIN = "login"
    LOGOUT = "logout"
    AUTHENTICATE = "authenticate"

    # State changes
    ENABLE = "enable"
    DISABLE = "disable"
    ACTIVATE = "activate"
    DEACTIVATE = "deactivate"

    # Permissions
    GRANT = "grant"
    REVOKE = "revoke"

    # Service operations
    START = "start"
    STOP = "stop"
    REBOOT = "reboot"
    RESTART = "restart"

    # Data operations
    UPLOAD = "upload"
    DOWNLOAD = "download"
    EXPORT = "export"
    IMPORT = "import"

    # Communication
    SEND = "send"
    RECEIVE = "receive"

    # Workflow
    APPROVE = "approve"
    REJECT = "reject"
    CANCEL = "cancel"

    # Other
    OTHER = "other"


# Resource type constants
class ResourceType:
    """Standard resource types"""
    USER = "user"
    ORGANIZATION = "organization"
    SERVICE = "service"
    DOMAIN = "domain"
    DNS_RECORD = "dns_record"
    API_KEY = "api_key"
    WEBHOOK = "webhook"
    CONTACT = "contact"
    CUSTOMER = "customer"
    CONTRACT = "contract"
    INVOICE = "invoice"
    PERMISSION = "permission"
    SETTINGS = "settings"
    MAILLOG_QUERY = "maillog_query"
    OTHER = "other"


# Status constants
class Status:
    """Activity status types"""
    SUCCESS = "success"
    FAILURE = "failure"
    ERROR = "error"
    PENDING = "pending"
