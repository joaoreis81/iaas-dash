"""
Authorization API Client
HTTP client to interact with the Authorization API at http://dev-server:8000/api/v1/authz
"""

import httpx
import sys
from typing import Dict, Any, Optional, List
from app.core.config import settings


class AuthzAPIClient:
    """Client for interacting with the Authorization API"""

    def __init__(self):
        self.base_url = f"{settings.AUTHZ_API_URL}/api/v1/authz"
        self.timeout = 10  # 10 seconds timeout for authz checks

    async def _make_request(
        self,
        method: str,
        endpoint: str,
        token: str,
        json_data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Make HTTP request to authorization API"""
        url = f"{self.base_url}/{endpoint}"
        headers = {"Authorization": f"Bearer {token[:20]}..."}  # Truncate token for logging

        print(f"[AUTHZ] Making {method} request to: {url}", file=sys.stderr)
        if params:
            print(f"[AUTHZ] Query params: {params}", file=sys.stderr)
        if json_data:
            # Don't log the full token in json_data
            safe_data = json_data.copy()
            print(f"[AUTHZ] Request body: {safe_data}", file=sys.stderr)

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                if method == "GET":
                    response = await client.get(url, headers={"Authorization": f"Bearer {token}"}, params=params)
                elif method == "POST":
                    response = await client.post(url, headers={"Authorization": f"Bearer {token}"}, json=json_data)
                else:
                    error_msg = f"Unsupported HTTP method: {method}"
                    print(f"[AUTHZ] ERROR: {error_msg}", file=sys.stderr)
                    raise ValueError(error_msg)

                print(f"[AUTHZ] Response status: {response.status_code}", file=sys.stderr)

                if response.status_code >= 400:
                    error_body = response.text[:500]  # Limit error body size
                    print(f"[AUTHZ] ERROR: HTTP {response.status_code} from {url}", file=sys.stderr)
                    print(f"[AUTHZ] ERROR: Response body: {error_body}", file=sys.stderr)

                response.raise_for_status()
                result = response.json()
                print(f"[AUTHZ] Success: Received response from {url}", file=sys.stderr)
                return result

        except httpx.ConnectError as e:
            print(f"[AUTHZ] CONNECTION ERROR: Cannot connect to Authorization API at {url}", file=sys.stderr)
            print(f"[AUTHZ] CONNECTION ERROR: {str(e)}", file=sys.stderr)
            print(f"[AUTHZ] CONNECTION ERROR: Please verify AUTHZ_API_URL={settings.AUTHZ_API_URL}", file=sys.stderr)
            raise

        except httpx.TimeoutException as e:
            print(f"[AUTHZ] TIMEOUT ERROR: Request to {url} timed out after {self.timeout}s", file=sys.stderr)
            print(f"[AUTHZ] TIMEOUT ERROR: {str(e)}", file=sys.stderr)
            raise

        except httpx.HTTPStatusError as e:
            print(f"[AUTHZ] HTTP ERROR: {e.response.status_code} from {url}", file=sys.stderr)
            print(f"[AUTHZ] HTTP ERROR: {str(e)}", file=sys.stderr)
            raise

        except httpx.RequestError as e:
            print(f"[AUTHZ] REQUEST ERROR: Failed to send request to {url}", file=sys.stderr)
            print(f"[AUTHZ] REQUEST ERROR: {str(e)}", file=sys.stderr)
            raise

        except Exception as e:
            print(f"[AUTHZ] UNEXPECTED ERROR: {type(e).__name__} when calling {url}", file=sys.stderr)
            print(f"[AUTHZ] UNEXPECTED ERROR: {str(e)}", file=sys.stderr)
            raise

    async def check_permission(
        self,
        token: str,
        module_key: str,
        permission_key: str,
        resource_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Check a single permission with optional resource scoping.
        Always includes extended user context in response.

        Args:
            token: JWT bearer token
            module_key: Module identifier (e.g., "email_log_tool")
            permission_key: Permission identifier (e.g., "view", "export")
            resource_context: Optional resource scoping (e.g., {"domain": "example.com"})

        Returns:
            {
                "allowed": bool,
                "reason": str,
                "resource_scope": dict | null,
                "user": {
                    "id": str,
                    "email": str,
                    "name": str,
                    "is_admin": bool,
                    "timezone": str,
                    "language": str,
                    "theme_preference": str,
                    "status": str,
                    "organization_id": str,
                    "organization_name": str
                }
            }
        """
        json_data = {
            "module_key": module_key,
            "permission_key": permission_key
        }

        if resource_context:
            json_data["resource_context"] = resource_context

        # Always include user context
        params = {"include_user_context": "true"}

        result = await self._make_request("POST", "check", token, json_data=json_data, params=params)

        # Log permission check result with user context if included
        if "user" in result:
            user = result["user"]
            print(f"\n[AUTHZ] ========== PERMISSION CHECK WITH USER CONTEXT ==========", file=sys.stderr)
            print(f"[AUTHZ] Permission: {module_key}:{permission_key}", file=sys.stderr)
            print(f"[AUTHZ] Allowed: {result.get('allowed')}", file=sys.stderr)
            print(f"[AUTHZ] Reason: {result.get('reason')}", file=sys.stderr)
            print(f"[AUTHZ] User Context Included:", file=sys.stderr)
            print(f"[AUTHZ]   - Email: {user.get('email')}", file=sys.stderr)
            print(f"[AUTHZ]   - Name: {user.get('name')}", file=sys.stderr)
            print(f"[AUTHZ]   - Organization: {user.get('organization_name')}", file=sys.stderr)
            print(f"[AUTHZ]   - Is Admin: {user.get('is_admin')}", file=sys.stderr)
            print(f"[AUTHZ] ===========================================================\n", file=sys.stderr)

        return result

    async def bulk_check_permissions(
        self,
        token: str,
        checks: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Check multiple permissions in a single request.
        Always includes extended user context in response.

        Args:
            token: JWT bearer token
            checks: List of permission checks, each containing:
                {
                    "module_key": str,
                    "permission_key": str,
                    "resource_context": dict (optional)
                }

        Returns:
            {
                "results": {
                    "module_key:permission_key": {
                        "allowed": bool,
                        "reason": str,
                        "resource_scope": dict | null
                    }
                },
                "user": {
                    "id": str,
                    "email": str,
                    "name": str,
                    ...
                }
            }
        """
        json_data = {"checks": checks}
        # Always include user context
        params = {"include_user_context": "true"}
        return await self._make_request("POST", "bulk-check", token, json_data=json_data, params=params)

    async def get_accessible_modules(self, token: str) -> Dict[str, Any]:
        """
        List all modules accessible by the current user.
        Always includes extended user context in response.

        Args:
            token: JWT bearer token

        Returns:
            {
                "modules": [{"key": str, "name": str, "description": str, ...}],
                "user": {
                    "id": str,
                    "email": str,
                    "name": str,
                    "is_admin": bool,
                    "timezone": str,
                    "language": str,
                    "theme_preference": str,
                    "status": str,
                    "organization_id": str,
                    "organization_name": str
                }
            }
        """
        # Always include user context
        params = {"include_user_context": "true"}
        return await self._make_request("GET", "modules", token, params=params)

    async def get_module_permissions(
        self,
        token: str,
        module_key: str
    ) -> Dict[str, Any]:
        """
        List all permissions the current user has for a specific module.
        Always includes extended user context in response.

        Args:
            token: JWT bearer token
            module_key: Module identifier (e.g., "email_log_tool")

        Returns:
            {
                "permissions": [
                    {
                        "permission_key": str,
                        "description": str,
                        "resource_scope": dict | null,
                        "status": str
                    }
                ],
                "user": {
                    "id": str,
                    "email": str,
                    "name": str,
                    ...
                }
            }
        """
        # Always include user context
        params = {"include_user_context": "true"}
        return await self._make_request("GET", f"permissions/{module_key}", token, params=params)

    async def get_user_context(self, token: str) -> Dict[str, Any]:
        """
        Get extended user information for the authenticated user.

        Args:
            token: JWT bearer token

        Returns:
            {
                "id": str,
                "email": str,
                "name": str,
                "is_admin": bool,
                "timezone": str,
                "language": str,
                "theme_preference": str,
                "status": str,
                "organization_id": str,
                "organization_name": str
            }
        """
        result = await self._make_request("GET", "user-context", token)

        # Log detailed user context information
        print(f"\n[AUTHZ] ========== USER CONTEXT FETCHED ==========", file=sys.stderr)
        print(f"[AUTHZ] User ID: {result.get('id')}", file=sys.stderr)
        print(f"[AUTHZ] Email: {result.get('email')}", file=sys.stderr)
        print(f"[AUTHZ] Name: {result.get('name')}", file=sys.stderr)
        print(f"[AUTHZ] Is Admin: {result.get('is_admin')}", file=sys.stderr)
        print(f"[AUTHZ] Timezone: {result.get('timezone')}", file=sys.stderr)
        print(f"[AUTHZ] Language: {result.get('language')}", file=sys.stderr)
        print(f"[AUTHZ] Theme Preference: {result.get('theme_preference')}", file=sys.stderr)
        print(f"[AUTHZ] Status: {result.get('status')}", file=sys.stderr)
        print(f"[AUTHZ] Organization ID: {result.get('organization_id')}", file=sys.stderr)
        print(f"[AUTHZ] Organization Name: {result.get('organization_name')}", file=sys.stderr)
        print(f"[AUTHZ] ==========================================\n", file=sys.stderr)

        return result


# Global client instance
authz_client = AuthzAPIClient()
