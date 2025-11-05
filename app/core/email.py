"""
Email Service Module - Handles invitation and notification emails
"""

import httpx
import logging
from typing import Optional, Dict, Any
from app.core.config import settings
from app.core.i18n import get_translation

logger = logging.getLogger(__name__)


class EmailService:
    """Email service for sending invitations and notifications"""

    def __init__(self):
        self.api_url = settings.EMAIL_API_URL
        self.api_key = settings.EMAIL_API_KEY
        self.from_email = settings.EMAIL_FROM

    async def send_email(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        from_email: Optional[str] = None
    ) -> bool:
        """
        Send email via external email API

        Args:
            to_email: Recipient email address
            subject: Email subject
            html_body: HTML email body
            from_email: Sender email (defaults to EMAIL_FROM)

        Returns:
            bool: True if email sent successfully, False otherwise
        """
        try:
            async with httpx.AsyncClient() as client:
                # Format payload according to API requirements
                # API expects: to (array), from (string), subject (string), html_body (string)
                payload = {
                    "to": [to_email],  # API expects array of emails
                    "from": from_email or self.from_email,
                    "subject": subject,
                    "html_body": html_body  # API expects html_body, not html
                }

                # API expects X-Server-API-Key header, not Authorization Bearer
                headers = {
                    "X-Server-API-Key": self.api_key,
                    "Content-Type": "application/json"
                }

                print(f"DEBUG: Email API - URL: {self.api_url}")
                print(f"DEBUG: Email API - To: {to_email}")
                print(f"DEBUG: Email API - From: {from_email or self.from_email}")
                print(f"DEBUG: Email API - Subject: {subject}")
                print(f"DEBUG: Email API - Payload: {payload}")

                response = await client.post(
                    self.api_url,
                    json=payload,
                    headers=headers,
                    timeout=10.0
                )

                print(f"DEBUG: Email API - Response status: {response.status_code}")
                print(f"DEBUG: Email API - Response body: {response.text}")

                if response.status_code == 200:
                    logger.info(f"Email sent successfully to {to_email}")
                    print(f"SUCCESS: Email sent successfully to {to_email}")
                    return True
                else:
                    logger.error(f"Failed to send email to {to_email}: {response.status_code} - {response.text}")
                    print(f"ERROR: Failed to send email to {to_email}: {response.status_code} - {response.text}")
                    return False

        except Exception as e:
            logger.error(f"Error sending email to {to_email}: {str(e)}")
            print(f"ERROR: Exception sending email to {to_email}: {str(e)}")
            return False

    async def send_invitation_email(
        self,
        to_email: str,
        inviter_name: str,
        organization_name: str,
        invitation_token: str,
        language: str = "en"
    ) -> bool:
        """
        Send invitation email to a new user

        Args:
            to_email: Invitee email address
            inviter_name: Name of the person who sent the invitation
            organization_name: Name of the organization
            invitation_token: Unique invitation token
            language: Language code (en/pt)

        Returns:
            bool: True if email sent successfully
        """
        # Ensure translations are loaded
        from app.core.i18n import _translations, load_translations
        if not _translations:
            load_translations()

        # Build activation URL
        # TODO: Get base URL from settings
        base_url = settings.KEYCLOAK_REDIRECT_URI.rsplit('/', 1)[0]
        activation_url = f"{base_url}/auth/activate/{invitation_token}"

        # Get translations
        subject = get_translation("email.invitation.subject", language).format(
            organization_name=organization_name
        )

        # Build HTML email body
        html_body = self._build_invitation_email_html(
            inviter_name=inviter_name,
            organization_name=organization_name,
            activation_url=activation_url,
            language=language
        )

        return await self.send_email(
            to_email=to_email,
            subject=subject,
            html_body=html_body
        )

    async def send_activation_confirmation_email(
        self,
        to_email: str,
        user_name: str,
        organization_name: str,
        language: str = "en"
    ) -> bool:
        """
        Send confirmation email after user activates their account

        Args:
            to_email: User email address
            user_name: User's name
            organization_name: Name of the organization
            language: Language code (en/pt)

        Returns:
            bool: True if email sent successfully
        """
        # Get translations
        subject = get_translation("email.activation.subject", language).format(
            organization_name=organization_name
        )

        # Build HTML email body
        html_body = self._build_activation_confirmation_email_html(
            user_name=user_name,
            organization_name=organization_name,
            language=language
        )

        return await self.send_email(
            to_email=to_email,
            subject=subject,
            html_body=html_body
        )

    def _build_invitation_email_html(
        self,
        inviter_name: str,
        organization_name: str,
        activation_url: str,
        language: str = "en"
    ) -> str:
        """Build HTML for invitation email"""

        greeting = get_translation("email.invitation.greeting", language)
        body = get_translation("email.invitation.body", language).format(
            inviter_name=inviter_name,
            organization_name=organization_name
        )
        cta = get_translation("email.invitation.cta", language)
        expiration = get_translation("email.invitation.expiration", language).format(
            hours=settings.INVITATION_EXPIRATION_HOURS
        )
        footer = get_translation("email.invitation.footer", language)

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Invitation</title>
            <style>
                body {{
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                    line-height: 1.6;
                    color: #333;
                    max-width: 600px;
                    margin: 0 auto;
                    padding: 20px;
                }}
                .container {{
                    background: #ffffff;
                    border-radius: 8px;
                    padding: 32px;
                    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
                }}
                .header {{
                    text-align: center;
                    margin-bottom: 32px;
                }}
                .header h1 {{
                    color: #2563eb;
                    margin: 0;
                }}
                .content {{
                    margin-bottom: 24px;
                }}
                .cta-button {{
                    display: inline-block;
                    background-color: #2563eb;
                    color: #ffffff !important;
                    padding: 12px 24px;
                    text-decoration: none;
                    border-radius: 6px;
                    font-weight: 600;
                    margin: 16px 0;
                }}
                .cta-button:hover {{
                    background-color: #1d4ed8;
                }}
                .expiration {{
                    color: #dc2626;
                    font-size: 14px;
                    margin-top: 16px;
                }}
                .footer {{
                    text-align: center;
                    color: #6b7280;
                    font-size: 12px;
                    margin-top: 32px;
                    padding-top: 16px;
                    border-top: 1px solid #e5e7eb;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>{greeting}</h1>
                </div>
                <div class="content">
                    <p>{body}</p>
                    <p style="text-align: center;">
                        <a href="{activation_url}" class="cta-button">{cta}</a>
                    </p>
                    <p class="expiration">{expiration}</p>
                </div>
                <div class="footer">
                    <p>{footer}</p>
                </div>
            </div>
        </body>
        </html>
        """

        return html

    def _build_activation_confirmation_email_html(
        self,
        user_name: str,
        organization_name: str,
        language: str = "en"
    ) -> str:
        """Build HTML for activation confirmation email"""

        greeting = get_translation("email.activation.greeting", language).format(
            user_name=user_name
        )
        body = get_translation("email.activation.body", language).format(
            organization_name=organization_name
        )
        login_cta = get_translation("email.activation.login_cta", language)
        footer = get_translation("email.activation.footer", language)

        # Get login URL
        base_url = settings.KEYCLOAK_REDIRECT_URI.rsplit('/', 1)[0]
        login_url = f"{base_url}/auth/login"

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Welcome</title>
            <style>
                body {{
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                    line-height: 1.6;
                    color: #333;
                    max-width: 600px;
                    margin: 0 auto;
                    padding: 20px;
                }}
                .container {{
                    background: #ffffff;
                    border-radius: 8px;
                    padding: 32px;
                    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
                }}
                .header {{
                    text-align: center;
                    margin-bottom: 32px;
                }}
                .header h1 {{
                    color: #059669;
                    margin: 0;
                }}
                .content {{
                    margin-bottom: 24px;
                }}
                .cta-button {{
                    display: inline-block;
                    background-color: #059669;
                    color: #ffffff !important;
                    padding: 12px 24px;
                    text-decoration: none;
                    border-radius: 6px;
                    font-weight: 600;
                    margin: 16px 0;
                }}
                .cta-button:hover {{
                    background-color: #047857;
                }}
                .footer {{
                    text-align: center;
                    color: #6b7280;
                    font-size: 12px;
                    margin-top: 32px;
                    padding-top: 16px;
                    border-top: 1px solid #e5e7eb;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>{greeting}</h1>
                </div>
                <div class="content">
                    <p>{body}</p>
                    <p style="text-align: center;">
                        <a href="{login_url}" class="cta-button">{login_cta}</a>
                    </p>
                </div>
                <div class="footer">
                    <p>{footer}</p>
                </div>
            </div>
        </body>
        </html>
        """

        return html


# Global instance
email_service = EmailService()
