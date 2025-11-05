"""
Domain Permission Service
Business logic for managing and enforcing domain-level permissions
"""

from typing import List, Set, Dict, Any, Optional
from uuid import UUID
from sqlmodel import Session, select
from app.models.domain_permission import UserDomainPermission
from app.models.user import User


class DomainPermissionService:
    """Service for managing domain permissions"""

    @staticmethod
    def get_user_permissions(
        session: Session,
        user_id: UUID
    ) -> List[UserDomainPermission]:
        """
        Get all domain permissions for a user

        Args:
            session: Database session
            user_id: User UUID

        Returns:
            List of UserDomainPermission objects
        """
        statement = select(UserDomainPermission).where(
            UserDomainPermission.user_id == user_id
        )
        return list(session.exec(statement).all())

    @staticmethod
    def get_allowed_domains(
        session: Session,
        user_id: UUID,
        permission_type: str  # 'incoming' or 'outgoing'
    ) -> Set[str]:
        """
        Get set of domains user can access for given permission type

        Args:
            session: Database session
            user_id: User UUID
            permission_type: 'incoming' or 'outgoing'

        Returns:
            Set of domain strings
        """
        permissions = DomainPermissionService.get_user_permissions(session, user_id)

        allowed_domains = set()
        for perm in permissions:
            if permission_type == 'incoming' and perm.can_incoming:
                allowed_domains.add(perm.domain)
            elif permission_type == 'outgoing' and perm.can_outgoing:
                allowed_domains.add(perm.domain)

        return allowed_domains

    @staticmethod
    def has_permission(
        session: Session,
        user_id: UUID,
        domain: str,
        permission_type: str
    ) -> bool:
        """
        Check if user has permission for specific domain and type

        Args:
            session: Database session
            user_id: User UUID
            domain: Domain string
            permission_type: 'incoming' or 'outgoing'

        Returns:
            True if user has permission, False otherwise
        """
        statement = select(UserDomainPermission).where(
            UserDomainPermission.user_id == user_id,
            UserDomainPermission.domain == domain
        )
        perm = session.exec(statement).first()

        if not perm:
            return False

        if permission_type == 'incoming':
            return perm.can_incoming
        elif permission_type == 'outgoing':
            return perm.can_outgoing

        return False

    @staticmethod
    def get_organization_matrix(
        session: Session,
        organization_id: UUID
    ) -> Dict[str, Any]:
        """
        Get complete permission matrix for organization (admin use)

        Returns structure:
        {
            "domains": ["domain1.com", "domain2.com"],
            "users": [
                {
                    "id": "uuid",
                    "name": "User Name",
                    "email": "user@example.com",
                    "is_admin": false,
                    "permissions": {
                        "domain1.com": {"can_incoming": true, "can_outgoing": false},
                        "domain2.com": {"can_incoming": false, "can_outgoing": true}
                    }
                }
            ]
        }
        """
        from app.models.organization import OrganizationDomain

        # Get all domains for organization
        domain_statement = select(OrganizationDomain).where(
            OrganizationDomain.organization_id == organization_id
        )
        org_domains = session.exec(domain_statement).all()
        domains = [od.domain for od in org_domains]

        # Get all users in organization
        user_statement = select(User).where(
            User.organization_id == organization_id
        )
        users = session.exec(user_statement).all()

        # Build user permission data
        user_data = []
        for user in users:
            permissions = DomainPermissionService.get_user_permissions(session, user.id)

            # Build permissions dict keyed by domain
            perm_dict = {}
            for perm in permissions:
                perm_dict[perm.domain] = {
                    "can_incoming": perm.can_incoming,
                    "can_outgoing": perm.can_outgoing
                }

            user_data.append({
                "id": str(user.id),
                "name": user.name or user.email,
                "email": user.email,
                "is_admin": user.is_admin,
                "permissions": perm_dict
            })

        return {
            "domains": domains,
            "users": user_data
        }

    @staticmethod
    def set_user_domain_permission(
        session: Session,
        user_id: UUID,
        organization_id: UUID,
        domain: str,
        can_incoming: bool,
        can_outgoing: bool
    ) -> UserDomainPermission:
        """
        Create or update a user's permission for a domain

        Args:
            session: Database session
            user_id: User UUID
            organization_id: Organization UUID
            domain: Domain string
            can_incoming: Boolean permission
            can_outgoing: Boolean permission

        Returns:
            UserDomainPermission object
        """
        from datetime import datetime

        # Check if permission already exists
        statement = select(UserDomainPermission).where(
            UserDomainPermission.user_id == user_id,
            UserDomainPermission.domain == domain
        )
        existing = session.exec(statement).first()

        if existing:
            # Update existing permission
            existing.can_incoming = can_incoming
            existing.can_outgoing = can_outgoing
            existing.updated_at = datetime.utcnow()
            session.add(existing)
            session.commit()
            session.refresh(existing)
            return existing
        else:
            # Create new permission
            new_perm = UserDomainPermission(
                organization_id=organization_id,
                user_id=user_id,
                domain=domain,
                can_incoming=can_incoming,
                can_outgoing=can_outgoing
            )
            session.add(new_perm)
            session.commit()
            session.refresh(new_perm)
            return new_perm

    @staticmethod
    def filter_messages_by_permission(
        messages: List[Dict[str, Any]],
        allowed_domains: Set[str],
        endpoint: str
    ) -> List[Dict[str, Any]]:
        """
        Filter email messages based on allowed domains and endpoint type.

        For outgoing: Checks 'from_domain' field against allowed domains
        For incoming: Checks 'to_domain' in recipients array against allowed domains

        Args:
            messages: List of message dictionaries
            allowed_domains: Set of allowed domain strings
            endpoint: 'incoming' or 'outgoing'

        Returns:
            Filtered list of messages (empty if no permissions)
        """
        if not allowed_domains:
            return []

        filtered = []

        for msg in messages:
            if endpoint == 'outgoing':
                # For outgoing, check sender domain
                from_domain = msg.get('from_domain') or msg.get('domain_from')
                if from_domain and from_domain in allowed_domains:
                    filtered.append(msg)

            elif endpoint == 'incoming':
                # For incoming, check if ANY recipient is in allowed domains
                recipients = msg.get('recipients', [])
                for recipient in recipients:
                    to_domain = recipient.get('to_domain')
                    if to_domain and to_domain in allowed_domains:
                        filtered.append(msg)
                        break  # Found at least one allowed recipient, include message

        return filtered

    @staticmethod
    def validate_query_permissions(
        session: Session,
        user_id: UUID,
        endpoint: str,
        email_from: Optional[str] = None,
        domain_from: Optional[str] = None,
        email_to: Optional[str] = None,
        domain_to: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Validate if user has permission to execute a query with given filters.

        Args:
            session: Database session
            user_id: User UUID
            endpoint: 'incoming' or 'outgoing'
            email_from: Email address filter (checked for outgoing)
            domain_from: Domain filter (checked for outgoing)
            email_to: Email address filter (checked for incoming)
            domain_to: Domain filter (checked for incoming)

        Returns:
            Dict with 'allowed' (bool) and 'message' (str) explaining denial if applicable
        """
        permission_type = endpoint  # 'incoming' or 'outgoing'

        # Get user's allowed domains for this permission type
        allowed_domains = DomainPermissionService.get_allowed_domains(
            session,
            user_id,
            permission_type
        )

        # If user has no permissions at all, deny
        if not allowed_domains:
            return {
                "allowed": False,
                "message": f"You don't have any {permission_type} domain permissions. Please contact your administrator.",
                "missing_domains": []
            }

        # Extract domain from filters based on endpoint type
        query_domains = set()

        if endpoint == 'outgoing':
            # For outgoing, check FROM fields (sender)
            if domain_from:
                query_domains.add(domain_from.lower().strip())

            if email_from and '@' in email_from:
                domain = email_from.split('@')[1].lower().strip()
                query_domains.add(domain)

        elif endpoint == 'incoming':
            # For incoming, check TO fields (destination)
            if domain_to:
                query_domains.add(domain_to.lower().strip())

            if email_to and '@' in email_to:
                domain = email_to.split('@')[1].lower().strip()
                query_domains.add(domain)

        # If no specific domain is being queried, allow (will be filtered in results)
        if not query_domains:
            return {
                "allowed": True,
                "message": None,
                "missing_domains": []
            }

        # Check if all queried domains are in allowed domains
        missing_domains = query_domains - allowed_domains

        if missing_domains:
            domain_list = ", ".join(sorted(missing_domains))
            return {
                "allowed": False,
                "message": f"You don't have {permission_type} permission for: {domain_list}",
                "missing_domains": list(missing_domains)
            }

        return {
            "allowed": True,
            "message": None,
            "missing_domains": []
        }
