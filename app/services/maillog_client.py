"""
Maillog API Client
HTTP client to interact with the maillog API at http://dev-server:8002
"""

import httpx
from typing import Dict, Any, Optional, List
from app.core.config import settings


class MaillogAPIClient:
    """Client for interacting with the Maillog API"""

    def __init__(self):
        self.base_url = settings.MAILLOG_API_URL
        self.timeout = settings.MAILLOG_API_TIMEOUT

    async def _make_request(
        self,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Make HTTP request to maillog API"""
        url = f"{self.base_url}/{endpoint}"

        # Clean up None values from params
        if params:
            params = {k: v for k, v in params.items() if v is not None}

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            return response.json()

    async def query_outgoing(
        self,
        email_from: Optional[str] = None,
        email_to: Optional[str] = None,
        mail_to: Optional[str] = None,
        domain_from: Optional[str] = None,
        domain_to: Optional[str] = None,
        postfix_qid: Optional[str] = None,
        message_id: Optional[str] = None,
        sasl_user: Optional[str] = None,
        sasl_domain: Optional[str] = None,
        client_ip: Optional[str] = None,
        subject: Optional[str] = None,
        initialdate: Optional[str] = None,
        finaldate: Optional[str] = None,
        timezone: str = "UTC",
        results: int = 100,
        no_cache: bool = False
    ) -> Dict[str, Any]:
        """
        Query outgoing email messages

        Args:
            email_from: Filter by sender email
            email_to: Filter by recipient email
            mail_to: Alias for email_to
            domain_from: Filter by sender domain
            domain_to: Filter by recipient domain
            postfix_qid: Filter by Postfix queue ID
            message_id: Filter by message ID
            sasl_user: Filter by SASL username
            sasl_domain: Filter by SASL domain
            client_ip: Filter by client IP
            subject: Filter by subject (comma-separated for AND logic)
            initialdate: Start date (YYYY-MM-DD or YYYY-MM-DD HH:MM:SS)
            finaldate: End date (YYYY-MM-DD or YYYY-MM-DD HH:MM:SS)
            timezone: Timezone for datetime (default: UTC)
            results: Number of results (max 2000, default 100)
            no_cache: Disable caching

        Returns:
            API response with messages and metadata
        """
        params = {
            "email_from": email_from,
            "email_to": email_to,
            "mail_to": mail_to,
            "domain_from": domain_from,
            "domain_to": domain_to,
            "postfix_qid": postfix_qid,
            "message_id": message_id,
            "sasl_user": sasl_user,
            "sasl_domain": sasl_domain,
            "client_ip": client_ip,
            "subject": subject,
            "initialdate": initialdate,
            "finaldate": finaldate,
            "timezone": timezone,
            "results": str(results),
            "no_cache": "true" if no_cache else "false"
        }

        return await self._make_request("outgoing", params)

    async def query_incoming(
        self,
        email_from: Optional[str] = None,
        email_to: Optional[str] = None,
        mail_to: Optional[str] = None,
        domain_from: Optional[str] = None,
        domain_to: Optional[str] = None,
        postfix_qid: Optional[str] = None,
        message_id: Optional[str] = None,
        client_ip: Optional[str] = None,
        subject: Optional[str] = None,
        initialdate: Optional[str] = None,
        finaldate: Optional[str] = None,
        timezone: str = "UTC",
        results: int = 100,
        no_cache: bool = False
    ) -> Dict[str, Any]:
        """
        Query incoming email messages

        Args: Same as query_outgoing except sasl_user and sasl_domain

        Returns:
            API response with messages and metadata
        """
        params = {
            "email_from": email_from,
            "email_to": email_to,
            "mail_to": mail_to,
            "domain_from": domain_from,
            "domain_to": domain_to,
            "postfix_qid": postfix_qid,
            "message_id": message_id,
            "client_ip": client_ip,
            "subject": subject,
            "initialdate": initialdate,
            "finaldate": finaldate,
            "timezone": timezone,
            "results": str(results),
            "no_cache": "true" if no_cache else "false"
        }

        return await self._make_request("incoming", params)

    async def query_stats(
        self,
        stats_type: str,
        value: str,
        subject: Optional[str] = None,
        initialdate: Optional[str] = None,
        finaldate: Optional[str] = None,
        timezone: str = "UTC",
        unlimited: bool = False,
        no_cache: bool = False
    ) -> Dict[str, Any]:
        """
        Query email statistics

        Args:
            stats_type: Type (email_from, domain_from, email_to, domain_to, subject)
            value: The email, domain, or subject to get stats for
            subject: Additional subject filter (comma-separated for AND)
            initialdate: Start date
            finaldate: End date
            timezone: Timezone for datetime
            unlimited: Query all historical data (default: 1-year limit)
            no_cache: Disable caching

        Returns:
            API response with statistics
        """
        params = {
            "type": stats_type,
            "value": value,
            "subject": subject,
            "initialdate": initialdate,
            "finaldate": finaldate,
            "timezone": timezone,
            "unlimited": "true" if unlimited else "false",
            "no_cache": "true" if no_cache else "false"
        }

        return await self._make_request("stats", params)

    async def health_check(self) -> Dict[str, Any]:
        """Check API health"""
        return await self._make_request("health")

    async def ready_check(self) -> Dict[str, Any]:
        """Check API readiness"""
        return await self._make_request("ready")


# Global instance
maillog_client = MaillogAPIClient()
