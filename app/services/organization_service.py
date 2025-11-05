"""
Organization Service
Business logic for managing organizations and their domains
"""

from typing import List
from uuid import UUID
from sqlmodel import Session, select
from app.models.organization import Organization, OrganizationDomain
from app.models.user import User


class OrganizationService:
    """Service for managing organizations"""

    @staticmethod
    def get_organization_domains(
        session: Session,
        organization_id: UUID
    ) -> List[OrganizationDomain]:
        """
        Get all domains configured for an organization

        Args:
            session: Database session
            organization_id: Organization UUID

        Returns:
            List of OrganizationDomain objects
        """
        statement = select(OrganizationDomain).where(
            OrganizationDomain.organization_id == organization_id
        )
        return list(session.exec(statement).all())

    @staticmethod
    def get_organization_users(
        session: Session,
        organization_id: UUID
    ) -> List[User]:
        """
        Get all users in an organization

        Args:
            session: Database session
            organization_id: Organization UUID

        Returns:
            List of User objects
        """
        statement = select(User).where(
            User.organization_id == organization_id
        )
        return list(session.exec(statement).all())

    @staticmethod
    def add_domain_to_organization(
        session: Session,
        organization_id: UUID,
        domain: str
    ) -> OrganizationDomain:
        """
        Add a new domain to organization

        Args:
            session: Database session
            organization_id: Organization UUID
            domain: Domain string

        Returns:
            OrganizationDomain object
        """
        # Check if domain already exists
        statement = select(OrganizationDomain).where(
            OrganizationDomain.organization_id == organization_id,
            OrganizationDomain.domain == domain
        )
        existing = session.exec(statement).first()

        if existing:
            return existing

        # Create new domain
        new_domain = OrganizationDomain(
            organization_id=organization_id,
            domain=domain
        )
        session.add(new_domain)
        session.commit()
        session.refresh(new_domain)
        return new_domain

    @staticmethod
    def remove_domain_from_organization(
        session: Session,
        organization_id: UUID,
        domain: str
    ):
        """
        Remove domain from organization (cascades to permissions)

        Args:
            session: Database session
            organization_id: Organization UUID
            domain: Domain string
        """
        statement = select(OrganizationDomain).where(
            OrganizationDomain.organization_id == organization_id,
            OrganizationDomain.domain == domain
        )
        domain_obj = session.exec(statement).first()

        if domain_obj:
            session.delete(domain_obj)
            session.commit()
