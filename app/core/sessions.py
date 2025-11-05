"""
Session Service
Manages server-side user sessions stored in PostgreSQL
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from uuid import uuid4
from sqlmodel import Session, select

from app.models.user import User, UserSession
from app.core.config import settings


class SessionService:
    """Service for managing user sessions"""

    @staticmethod
    def create_session(
        db: Session,
        user: User,
        access_token: str,
        id_token: str,
        refresh_token: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> UserSession:
        """Create a new session for a user"""
        # Generate unique session ID
        session_id = str(uuid4())

        # Calculate expiration (14 days from now)
        expires_at = datetime.utcnow() + timedelta(days=14)

        # Update user's last login
        user.last_login_at = datetime.utcnow()
        db.add(user)

        # Create session
        user_session = UserSession(
            session_id=session_id,
            user_id=user.id,
            access_token=access_token,
            id_token=id_token,
            refresh_token=refresh_token,
            ip_address=ip_address,
            user_agent=user_agent,
            expires_at=expires_at
        )

        db.add(user_session)
        db.commit()
        db.refresh(user_session)

        return user_session

    @staticmethod
    def get_session(db: Session, session_id: str) -> Optional[UserSession]:
        """Get a session by session ID"""
        statement = select(UserSession).where(
            UserSession.session_id == session_id,
            UserSession.expires_at > datetime.utcnow()
        )
        return db.exec(statement).first()

    @staticmethod
    def get_user_from_session(db: Session, session_id: str) -> Optional[Dict[str, Any]]:
        """Get user data from session"""
        user_session = SessionService.get_session(db, session_id)

        if not user_session:
            return None

        # Get full user data
        user = db.get(User, user_session.user_id)

        if not user or user.status != "active":
            return None

        return {
            "id": str(user.id),
            "email": user.email,
            "name": user.name,
            "sso_id": user.sso_id,
            "organization_id": str(user.organization_id) if user.organization_id else None,
            "is_admin": user.is_admin
        }

    @staticmethod
    def delete_session(db: Session, session_id: str):
        """Delete a session"""
        statement = select(UserSession).where(UserSession.session_id == session_id)
        user_session = db.exec(statement).first()

        if user_session:
            db.delete(user_session)
            db.commit()

    @staticmethod
    def cleanup_expired_sessions(db: Session):
        """Delete all expired sessions"""
        statement = select(UserSession).where(UserSession.expires_at <= datetime.utcnow())
        expired_sessions = db.exec(statement).all()

        for session in expired_sessions:
            db.delete(session)

        db.commit()
        return len(expired_sessions)
