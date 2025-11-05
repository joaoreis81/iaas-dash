"""
Background Tasks Module

Handles periodic tasks like cleaning up expired invitations.
"""

import logging
from datetime import datetime
from sqlmodel import Session, select, delete
from app.core.database import engine
from app.models.user import User

logger = logging.getLogger(__name__)


async def cleanup_expired_invitations():
    """
    Clean up expired invitations

    Removes invitation records that have expired and were never activated.
    This should be run periodically (e.g., every hour via cron or scheduler).
    """
    try:
        with Session(engine) as session:
            # Find all expired invitations
            expired_invitations = session.exec(
                select(User).where(
                    User.invitation_pending == True,
                    User.invitation_expires_at < datetime.utcnow()
                )
            ).all()

            if not expired_invitations:
                logger.info("No expired invitations to clean up")
                return 0

            # Delete expired invitations
            count = 0
            for invitation in expired_invitations:
                email = invitation.email
                try:
                    session.delete(invitation)
                    count += 1
                    logger.info(f"Deleted expired invitation for {email}")
                except Exception as e:
                    logger.error(f"Failed to delete expired invitation for {email}: {str(e)}")

            session.commit()
            logger.info(f"Cleaned up {count} expired invitations")
            return count

    except Exception as e:
        logger.error(f"Error during invitation cleanup: {str(e)}")
        return 0


def cleanup_expired_invitations_sync():
    """
    Synchronous version of cleanup_expired_invitations

    Use this for cron jobs or simple schedulers that don't support async.
    """
    try:
        with Session(engine) as session:
            # Find all expired invitations
            expired_invitations = session.exec(
                select(User).where(
                    User.invitation_pending == True,
                    User.invitation_expires_at < datetime.utcnow()
                )
            ).all()

            if not expired_invitations:
                logger.info("No expired invitations to clean up")
                return 0

            # Delete expired invitations
            count = 0
            for invitation in expired_invitations:
                email = invitation.email
                try:
                    session.delete(invitation)
                    count += 1
                    logger.info(f"Deleted expired invitation for {email}")
                except Exception as e:
                    logger.error(f"Failed to delete expired invitation for {email}: {str(e)}")

            session.commit()
            logger.info(f"Cleaned up {count} expired invitations")
            return count

    except Exception as e:
        logger.error(f"Error during invitation cleanup: {str(e)}")
        return 0


# APScheduler Integration (optional)
# Uncomment if using APScheduler for background tasks
"""
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

scheduler = AsyncIOScheduler()


def start_scheduler():
    '''Start the background task scheduler'''
    # Run cleanup every hour
    scheduler.add_job(
        cleanup_expired_invitations_sync,
        CronTrigger(hour='*', minute=0),  # Every hour at :00
        id='cleanup_expired_invitations',
        name='Clean up expired user invitations',
        replace_existing=True
    )
    scheduler.start()
    logger.info("Background task scheduler started")


def stop_scheduler():
    '''Stop the background task scheduler'''
    scheduler.shutdown()
    logger.info("Background task scheduler stopped")
"""
