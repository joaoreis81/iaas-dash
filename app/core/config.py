"""
Application Configuration
"""

import os
from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings"""
    
    # PostgreSQL Database (required)
    POSTGRESQL_HOST: str
    POSTGRESQL_USER: str  
    POSTGRESQL_PASS: str
    POSTGRESQL_DB: str
    POSTGRESQL_PORT: int = 5432
    
    @property
    def POSTGRESQL_URL(self) -> str:
        """Build PostgreSQL connection URL"""
        return f"postgresql://{self.POSTGRESQL_USER}:{self.POSTGRESQL_PASS}@{self.POSTGRESQL_HOST}:{self.POSTGRESQL_PORT}/{self.POSTGRESQL_DB}"
    
    # Security
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # Keycloak Authentication
    KEYCLOAK_CLIENT_ID: str = "site"
    KEYCLOAK_CLIENT_SECRET: str
    KEYCLOAK_SERVER: str = "https://sso.intesys.io"
    KEYCLOAK_REALM: str = "systems"
    KEYCLOAK_REDIRECT_URI: str = "http://localhost:8001/callback"
    CSRF_SECRET: str
    COOKIE_SECRET: str
    RECAPTCHA: str = ""

    # Main Dashboard Configuration
    DASHBOARD_URL: str = "https://dash.intesys.io"

    # Application
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8001
    ENVIRONMENT: str = "local"  # "local" or "production"
    
    # Internationalization
    DEFAULT_LANGUAGE: str = "en-US"
    SUPPORTED_LANGUAGES: list = ["en-US", "pt-BR"]
    
    # Test credentials
    LOGIN_USER: Optional[str] = None
    LOGIN_PWD: Optional[str] = None

    # Domain permissions test credentials
    LOGIN_ADMIN_USER: Optional[str] = None
    LOGIN_ADMIN_PWD: Optional[str] = None
    LOGIN_LIMITED_USER: Optional[str] = None
    LOGIN_LIMITED_PWD: Optional[str] = None

    # Email API Settings
    EMAIL_API_URL: str = "https://app1.frontengine.net/api/v1/send/message"
    EMAIL_API_KEY: str
    EMAIL_FROM: str = "support@intesys.io"
    EMAIL_TO_SUPPORT: str = "support@intesys.io"

    # Invitation Settings
    INVITATION_EXPIRATION_HOURS: int = 2

    # Maillog API Settings
    MAILLOG_API_URL: str = "http://dev-server:8002"
    MAILLOG_API_TIMEOUT: int = 30  # seconds
    RESULTS_LIMIT_MAX: int = 1000  # Maximum results per query

    # Authorization API Settings
    AUTHZ_API_URL: str = "http://dev-server:8000"
    MODULE_KEY: str = "email_log_tool"

    # Development Mode Authentication Bypass
    # ⚠️ WARNING: NEVER enable in production!
    # Used to bypass same-origin policy for local testing (different ports)
    DEVELOPMENT_MODE_AUTH: bool = False
    DEVELOPMENT_SESSION_ID: Optional[str] = None
    DEVELOPMENT_TEST_USER_EMAIL: Optional[str] = None

    @property
    def KEYCLOAK_BASE_URL(self) -> str:
        return f"{self.KEYCLOAK_SERVER}/realms/{self.KEYCLOAK_REALM}"
    
    @property
    def KEYCLOAK_JWKS_URL(self) -> str:
        return f"{self.KEYCLOAK_BASE_URL}/protocol/openid-connect/certs"
    
    @property
    def KEYCLOAK_ISSUER(self) -> str:
        return self.KEYCLOAK_BASE_URL
    
    @property
    def KEYCLOAK_INTROSPECT_URL(self) -> str:
        return f"{self.KEYCLOAK_BASE_URL}/protocol/openid-connect/token/introspect"
    
    @property
    def LOGOUT_REDIRECT(self) -> str:
        # Extract base URL from KEYCLOAK_REDIRECT_URI
        # e.g., http://dev-server:8001/callback -> http://dev-server:8001
        redirect_base = self.KEYCLOAK_REDIRECT_URI.rsplit('/', 1)[0]
        return redirect_base

    @property
    def MODULE_BASE_URL(self) -> str:
        """
        Returns the base URL path for the module based on environment.
        - Production: "/maillog-dash" (path prefix for routing)
        - Local: "" (no prefix, runs at root)
        """
        if self.ENVIRONMENT == "production":
            return "/maillog-dash"
        return ""

    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()
