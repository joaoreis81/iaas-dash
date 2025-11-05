"""
Server-Side Session Service

Manages user sessions stored in PostgreSQL to avoid cookie size limits.
Only a small session_id is stored in the browser cookie.
"""

from sqlmodel import Session, select
from app.models.session import UserSession
from app.models.user import User
from datetime import datetime, timezone, timedelta
from uuid import UUID
from typing import Optional
import secrets


class SessionService:
    """Manages server-side user sessions"""

    # Session expiry: 14 days (matches current cookie max_age)
    SESSION_EXPIRY_DAYS = 14

    @staticmethod
    def create_session(
        db: Session,
        user: User,
        access_token: str,
        id_token: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> UserSession:
        """
        Create a new server-side session

        Returns the session with a unique session_id to store in browser cookie
        """
        # Generate secure random session ID
        session_id = secrets.token_urlsafe(32)  # 256-bit security

        # Calculate expiry
        expires_at = datetime.now(timezone.utc) + timedelta(days=SessionService.SESSION_EXPIRY_DAYS)

        # Create session
        session = UserSession(
            session_id=session_id,
            user_id=user.id,
            organization_id=user.organization_id,
            access_token=access_token,
            id_token=id_token,
            user_email=user.email,
            user_name=user.name,
            is_admin=user.is_admin,
            created_at=datetime.now(timezone.utc),
            last_accessed=datetime.now(timezone.utc),
            expires_at=expires_at,
            ip_address=ip_address,
            user_agent=user_agent
        )

        db.add(session)
        db.commit()
        db.refresh(session)

        print(f"SESSION: Created session {session_id[:16]}... for user {user.email}")
        return session

    @staticmethod
    def get_session(db: Session, session_id: str) -> Optional[UserSession]:
        """
        Get session by ID and update last_accessed timestamp

        Returns None if session doesn't exist or is expired
        """
        statement = select(UserSession).where(UserSession.session_id == session_id)
        session = db.exec(statement).first()

        if not session:
            return None

        # Check if expired
        if session.expires_at < datetime.now(timezone.utc):
            print(f"SESSION: Session {session_id[:16]}... expired")
            # Delete expired session
            db.delete(session)
            db.commit()
            return None

        # Update last accessed
        session.last_accessed = datetime.now(timezone.utc)
        db.add(session)
        db.commit()

        return session

    @staticmethod
    def delete_session(db: Session, session_id: str) -> bool:
        """
        Delete a session (logout)

        Returns True if session was deleted, False if not found
        """
        statement = select(UserSession).where(UserSession.session_id == session_id)
        session = db.exec(statement).first()

        if session:
            print(f"SESSION: Deleting session {session_id[:16]}... for user {session.user_email}")
            db.delete(session)
            db.commit()
            return True

        return False

    @staticmethod
    def delete_user_sessions(db: Session, user_id: UUID) -> int:
        """
        Delete all sessions for a user (e.g., after password change)

        Returns number of sessions deleted
        """
        statement = select(UserSession).where(UserSession.user_id == user_id)
        sessions = db.exec(statement).all()

        count = len(sessions)
        for session in sessions:
            db.delete(session)

        db.commit()
        print(f"SESSION: Deleted {count} session(s) for user {user_id}")
        return count

    @staticmethod
    def cleanup_expired_sessions(db: Session) -> int:
        """
        Clean up all expired sessions

        Should be run periodically (e.g., daily cron job)
        Returns number of sessions cleaned up
        """
        now = datetime.now(timezone.utc)
        statement = select(UserSession).where(UserSession.expires_at < now)
        expired_sessions = db.exec(statement).all()

        count = len(expired_sessions)
        for session in expired_sessions:
            db.delete(session)

        db.commit()
        print(f"SESSION: Cleaned up {count} expired session(s)")
        return count

    @staticmethod
    def get_user_from_session(db: Session, session_id: str) -> Optional[dict]:
        """
        Get user data from session for authentication

        Returns dict with user data or None if session invalid
        """
        session = SessionService.get_session(db, session_id)

        if not session:
            return None

        # Get the full user record to include sso_id and is_onboarded
        user = db.get(User, session.user_id)
        if not user:
            return None

        # Return user data with all necessary fields
        return {
            "id": str(session.user_id),
            "email": session.user_email,
            "name": session.user_name,
            "sso_id": user.sso_id,  # Required for onboarding
            "organization_id": str(session.organization_id) if session.organization_id else None,
            "is_admin": session.is_admin,
            "is_onboarded": user.is_onboarded,  # Required for middleware
            "role": "manager" if session.is_admin else "agent"
        }
