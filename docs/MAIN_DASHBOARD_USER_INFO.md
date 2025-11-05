# Main Dashboard Authorization API - User Information

## Overview

The Maillog Dashboard integrates with the **Main Dashboard Authorization API** to retrieve user information, permissions, and organizational details. This document describes all the user information that can be retrieved from the API.

**API Base URL (Production):**
```
https://dash.intesys.io/api/v1/authz
```

**API Base URL (Development):**
```
http://dev-server:8000/api/v1/authz
```

---

## Available Endpoints

### 1. Get User Context
**Endpoint:** `GET /api/v1/authz/user-context`

**Purpose:** Get complete user profile information

**Request:**
```bash
curl -H "Authorization: Bearer <JWT_TOKEN>" \
  https://dash.intesys.io/api/v1/authz/user-context
```

**Response:**
```json
{
  "id": "ee79a577-a8b9-42e8-a136-cd12a0e04162",
  "email": "joao@7lan.net",
  "name": "João Silva",
  "is_admin": false,
  "timezone": "America/Sao_Paulo",
  "language": "pt-BR",
  "theme_preference": "dark",
  "status": "active",
  "organization_id": "429a96d5-6928-4f1d-b4db-db96cdb7c335",
  "organization_name": "Intesys Technology"
}
```

**User Fields Available:**

| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `id` | UUID | User's unique identifier | `"ee79a577-a8b9-42e8-a136-cd12a0e04162"` |
| `email` | String | User's email address | `"joao@7lan.net"` |
| `name` | String | User's full name | `"João Silva"` |
| `is_admin` | Boolean | Admin privilege flag | `true` / `false` |
| `timezone` | String | User's timezone (IANA format) | `"America/Sao_Paulo"` |
| `language` | String | Preferred language (ISO 639-1) | `"pt-BR"`, `"en-US"` |
| `theme_preference` | String | UI theme preference | `"light"`, `"dark"`, `"auto"` |
| `status` | String | Account status | `"active"`, `"inactive"`, `"pending"` |
| `organization_id` | UUID | Organization identifier | `"429a96d5-6928-4f1d-b4db-db96cdb7c335"` |
| `organization_name` | String | Organization display name | `"Intesys Technology"` |

---

### 2. Check Permission (with User Context)
**Endpoint:** `POST /api/v1/authz/check?include_user_context=true`

**Purpose:** Check if user has a specific permission AND get user info

**Request:**
```bash
curl -X POST \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "module_key": "email_log_tool",
    "permission_key": "view",
    "resource_context": {"domain": "example.com"}
  }' \
  "https://dash.intesys.io/api/v1/authz/check?include_user_context=true"
```

**Response:**
```json
{
  "allowed": true,
  "reason": "User has 'view' permission for 'email_log_tool'",
  "resource_scope": {
    "domains": ["example.com", "test.com", "intesys.io"]
  },
  "user": {
    "id": "ee79a577-a8b9-42e8-a136-cd12a0e04162",
    "email": "joao@7lan.net",
    "name": "João Silva",
    "is_admin": false,
    "timezone": "America/Sao_Paulo",
    "language": "pt-BR",
    "theme_preference": "dark",
    "status": "active",
    "organization_id": "429a96d5-6928-4f1d-b4db-db96cdb7c335",
    "organization_name": "Intesys Technology"
  }
}
```

**Use Case:** Get user info while checking permissions (single API call)

---

### 3. Get Accessible Modules (with User Context)
**Endpoint:** `GET /api/v1/authz/modules?include_user_context=true`

**Purpose:** List all modules user can access AND get user info

**Request:**
```bash
curl -H "Authorization: Bearer <JWT_TOKEN>" \
  "https://dash.intesys.io/api/v1/authz/modules?include_user_context=true"
```

**Response:**
```json
{
  "modules": [
    {
      "key": "email_log_tool",
      "name": "Email Log Tool",
      "description": "View and export email delivery logs",
      "url": "https://dash.intesys.io/maillog-dash"
    },
    {
      "key": "vm_manager",
      "name": "VM Manager",
      "description": "Manage virtual machines",
      "url": "https://vms.intesys.io"
    }
  ],
  "user": {
    "id": "ee79a577-a8b9-42e8-a136-cd12a0e04162",
    "email": "joao@7lan.net",
    "name": "João Silva",
    "is_admin": false,
    "timezone": "America/Sao_Paulo",
    "language": "pt-BR",
    "theme_preference": "dark",
    "status": "active",
    "organization_id": "429a96d5-6928-4f1d-b4db-db96cdb7c335",
    "organization_name": "Intesys Technology"
  }
}
```

**Use Case:** Show user profile + available modules in navigation

---

### 4. Get Module Permissions (with User Context)
**Endpoint:** `GET /api/v1/authz/permissions/{module_key}?include_user_context=true`

**Purpose:** List user's permissions for a specific module AND get user info

**Request:**
```bash
curl -H "Authorization: Bearer <JWT_TOKEN>" \
  "https://dash.intesys.io/api/v1/authz/permissions/email_log_tool?include_user_context=true"
```

**Response:**
```json
{
  "permissions": [
    {
      "permission_key": "view",
      "description": "View email logs",
      "resource_scope": {
        "domains": ["example.com", "test.com", "intesys.io"]
      },
      "status": "active"
    },
    {
      "permission_key": "export_logs",
      "description": "Export logs to CSV/JSON",
      "resource_scope": null,
      "status": "active"
    }
  ],
  "user": {
    "id": "ee79a577-a8b9-42e8-a136-cd12a0e04162",
    "email": "joao@7lan.net",
    "name": "João Silva",
    "is_admin": false,
    "timezone": "America/Sao_Paulo",
    "language": "pt-BR",
    "theme_preference": "dark",
    "status": "active",
    "organization_id": "429a96d5-6928-4f1d-b4db-db96cdb7c335",
    "organization_name": "Intesys Technology"
  }
}
```

**Use Case:** Show user profile + what they can do in the module

---

### 5. Bulk Check Permissions (with User Context)
**Endpoint:** `POST /api/v1/authz/bulk-check?include_user_context=true`

**Purpose:** Check multiple permissions at once AND get user info

**Request:**
```bash
curl -X POST \
  -H "Authorization: Bearer <JWT_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "checks": [
      {
        "module_key": "email_log_tool",
        "permission_key": "view"
      },
      {
        "module_key": "email_log_tool",
        "permission_key": "export_logs"
      },
      {
        "module_key": "email_log_tool",
        "permission_key": "manage_users"
      }
    ]
  }' \
  "https://dash.intesys.io/api/v1/authz/bulk-check?include_user_context=true"
```

**Response:**
```json
{
  "results": {
    "email_log_tool:view": {
      "allowed": true,
      "reason": "User has 'view' permission",
      "resource_scope": {
        "domains": ["example.com", "test.com"]
      }
    },
    "email_log_tool:export_logs": {
      "allowed": true,
      "reason": "User has 'export_logs' permission",
      "resource_scope": null
    },
    "email_log_tool:manage_users": {
      "allowed": false,
      "reason": "Permission not granted",
      "resource_scope": null
    }
  },
  "user": {
    "id": "ee79a577-a8b9-42e8-a136-cd12a0e04162",
    "email": "joao@7lan.net",
    "name": "João Silva",
    "is_admin": false,
    "timezone": "America/Sao_Paulo",
    "language": "pt-BR",
    "theme_preference": "dark",
    "status": "active",
    "organization_id": "429a96d5-6928-4f1d-b4db-db96cdb7c335",
    "organization_name": "Intesys Technology"
  }
}
```

**Use Case:** Check multiple permissions on page load + get user profile

---

## Current Implementation in Maillog-Dash

### AuthZ Client

Location: `app/services/authz_client.py`

**Available Methods:**

```python
from app.services.authz_client import authz_client

# 1. Get user context only
user_info = await authz_client.get_user_context(access_token)

# 2. Check permission + get user context
result = await authz_client.check_permission(
    token=access_token,
    module_key="email_log_tool",
    permission_key="view",
    resource_context={"domain": "example.com"}
)
# Returns: {"allowed": bool, "reason": str, "user": {...}}

# 3. Get accessible modules + user context
modules = await authz_client.get_accessible_modules(access_token)
# Returns: {"modules": [...], "user": {...}}

# 4. Get module permissions + user context
permissions = await authz_client.get_module_permissions(
    token=access_token,
    module_key="email_log_tool"
)
# Returns: {"permissions": [...], "user": {...}}

# 5. Bulk check permissions + user context
results = await authz_client.bulk_check_permissions(
    token=access_token,
    checks=[
        {"module_key": "email_log_tool", "permission_key": "view"},
        {"module_key": "email_log_tool", "permission_key": "export_logs"}
    ]
)
# Returns: {"results": {...}, "user": {...}}
```

### Where User Info Is Currently Used

1. **Session Creation** (`app/api/v1/endpoints/auth.py`):
   - User info from Keycloak is synced with Main Dashboard
   - Creates local user record with organization details

2. **User Preferences** (`app/core/user_preferences.py`):
   - Fetches timezone, language, theme from Main Dashboard
   - Stores in cookies for UI customization

3. **Permission Checks** (`app/core/access_control.py`):
   - Uses `check_permission()` to validate access
   - Can include user context in response

---

## Use Cases for User Info

### 1. Display User Profile
```python
# Get current user info from Main Dashboard
user_context = await authz_client.get_user_context(access_token)

# Display in UI
print(f"Welcome, {user_context['name']}!")
print(f"Organization: {user_context['organization_name']}")
print(f"Timezone: {user_context['timezone']}")
```

### 2. Internationalization
```python
# Get user's language preference
user_context = await authz_client.get_user_context(access_token)
language = user_context['language']  # "pt-BR" or "en-US"

# Set UI language
request.session['language'] = language
```

### 3. Timezone-Aware Display
```python
# Get user's timezone
user_context = await authz_client.get_user_context(access_token)
timezone = user_context['timezone']  # "America/Sao_Paulo"

# Format timestamps in user's timezone
from datetime import datetime
import pytz

utc_time = datetime.utcnow()
user_tz = pytz.timezone(timezone)
local_time = utc_time.astimezone(user_tz)
```

### 4. Theme Preference
```python
# Get user's theme preference
user_context = await authz_client.get_user_context(access_token)
theme = user_context['theme_preference']  # "light", "dark", or "auto"

# Apply theme to UI
if theme == "dark":
    apply_dark_theme()
elif theme == "light":
    apply_light_theme()
```

### 5. Organization-Scoped Queries
```python
# Get user's organization
user_context = await authz_client.get_user_context(access_token)
org_id = user_context['organization_id']

# Query only data for user's organization
logs = query_logs_by_organization(org_id)
```

### 6. Admin Features
```python
# Check if user is admin
user_context = await authz_client.get_user_context(access_token)

if user_context['is_admin']:
    # Show admin panel
    show_admin_menu()
else:
    # Hide admin features
    hide_admin_menu()
```

---

## Testing User Context Integration

Run the test script to verify user context retrieval:

```bash
# Set your JWT token
export TEST_JWT_TOKEN="your-jwt-token-here"

# Run the test script
python helper-scripts/test_user_context_integration.py
```

**Expected Output:**
```
================================================================================
USER CONTEXT INTEGRATION TEST SUITE
================================================================================

Authorization API URL: http://dev-server:8000

================================================================================
TEST 1: GET /user-context
================================================================================
✅ Success!

User Context:
  - ID: ee79a577-a8b9-42e8-a136-cd12a0e04162
  - Email: joao@7lan.net
  - Name: João Silva
  - Is Admin: False
  - Timezone: America/Sao_Paulo
  - Language: pt-BR
  - Theme Preference: dark
  - Status: active
  - Organization ID: 429a96d5-6928-4f1d-b4db-db96cdb7c335
  - Organization Name: Intesys Technology

[... more tests ...]

Passed: 4/4
✅ All tests passed! User context integration is working correctly.
```

---

## Summary

### User Information Available from Main Dashboard

| Field | Source | Use Case |
|-------|--------|----------|
| **User ID** | Main Dashboard | Unique identifier for user |
| **Email** | Main Dashboard | Display user email, contact info |
| **Name** | Main Dashboard | Display friendly name in UI |
| **Is Admin** | Main Dashboard | Show/hide admin features |
| **Timezone** | Main Dashboard | Format timestamps correctly |
| **Language** | Main Dashboard | i18n (internationalization) |
| **Theme** | Main Dashboard | Apply light/dark theme |
| **Status** | Main Dashboard | Check if user is active |
| **Organization ID** | Main Dashboard | Organization-scoped queries |
| **Organization Name** | Main Dashboard | Display company name |

### Key Benefits

1. **Single Source of Truth**: All user profile data comes from Main Dashboard
2. **Consistent UI**: User preferences (language, theme, timezone) apply across all modules
3. **Simplified Auth**: Don't need to maintain separate user profile in maillog-dash
4. **Multi-tenant Support**: Organization ID enables proper data isolation
5. **Real-time Updates**: Changes in Main Dashboard reflect immediately

### API Client

All functionality is already implemented in:
- **Client:** `app/services/authz_client.py`
- **Tests:** `helper-scripts/test_user_context_integration.py`
- **Config:** `app/core/config.py` (AUTHZ_API_URL)

Just call the appropriate method with the user's JWT token to retrieve any user information needed!
