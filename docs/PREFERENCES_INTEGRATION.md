# User Preferences Integration - Authorization API as Source of Truth

## Overview

The maillog-dash module now uses the **Authorization API as the single source of truth** for user preferences (timezone, language, theme). Preferences are cached in session and cookies for performance, with automatic refresh on login and page loads.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        AUTHORIZATION API                            │
│                     (Source of Truth)                               │
│                                                                      │
│  GET /api/v1/authz/user-context                                    │
│  Returns: {                                                         │
│    timezone: "America/Sao_Paulo",                                  │
│    language: "pt-BR",                                              │
│    theme_preference: "dark"                                         │
│  }                                                                  │
└──────────────────────┬──────────────────────────────────────────────┘
                       │
                       │ Fetch on login & refresh every 1 hour
                       ▼
┌─────────────────────────────────────────────────────────────────────┐
│                  USER PREFERENCES SERVICE                           │
│                  (app/core/user_preferences.py)                     │
│                                                                      │
│  • Fetches from Authorization API                                  │
│  • Stores in session (server-side)                                 │
│  • Sets cookies (client-side)                                      │
│  • Provides 1-hour cache                                           │
│  • Auto-refresh on expiry                                          │
└──────────────────────┬──────────────────────────────────────────────┘
                       │
                       ▼
┌────────────────────────────────────────────────────────────────────┐
│                   APPLICATION INTEGRATION                          │
├────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  📄 Dashboard (/)                                                  │
│    ✅ Refreshes preferences on load                               │
│    ✅ Applies theme (dark/light/auto)                             │
│    ✅ Applies language (EN/PT)                                     │
│                                                                     │
│  📧 Maillog (/maillog)                                            │
│    ✅ Pre-selects user timezone in query form                     │
│    ✅ Applies language                                             │
│    ✅ Applies theme                                                │
│                                                                     │
│  🔒 Permissions (/permissions)                                     │
│    ✅ Refreshes preferences on load                               │
│    ✅ Applies language                                             │
│    ✅ Applies theme                                                │
│                                                                     │
│  👤 Profile (/profile)                                             │
│    ✅ Displays preferences from Authorization API                 │
│    ✅ Refreshes preferences on load                               │
│    ✅ Applies language and theme                                   │
│                                                                     │
│  🔑 Login Callback (/callback)                                     │
│    ✅ Fetches preferences immediately after login                 │
│    ✅ Sets cookies for client-side use                             │
│                                                                     │
└────────────────────────────────────────────────────────────────────┘
```

---

## Implementation Details

### 1. UserPreferencesService (`app/core/user_preferences.py`)

**Purpose**: Centralized service to fetch, cache, and provide user preferences.

**Key Methods**:

```python
# Fetch from Authorization API and store
await UserPreferencesService.fetch_and_store(request, response, access_token)

# Refresh if expired (1-hour cache)
await UserPreferencesService.refresh_if_needed(request, response, access_token, force=False)

# Get individual preferences
timezone = UserPreferencesService.get_timezone(request)
language = UserPreferencesService.get_language(request)
theme = UserPreferencesService.get_theme(request)

# Get all preferences
prefs = UserPreferencesService.get_all(request)  # Returns dict
```

**Storage**:
- **Session (server-side)**: `user_timezone`, `user_language`, `user_theme`, `preferences_updated_at`
- **Cookies (client-side)**: `theme`, `language` (30-day expiry, httpOnly=False)

**Cache Duration**: 1 hour (configurable via `CACHE_MAX_AGE_HOURS`)

---

### 2. Integration Points

#### A. Login Callback (`app/api/v1/endpoints/auth.py`)

**When**: After successful OAuth authentication

```python
# Fetch and store user preferences immediately
await UserPreferencesService.fetch_and_store(request, temp_response, access_token)

# Cookies are set for client-side use (theme, language)
# Session is populated for server-side access (timezone, language, theme)
```

#### B. Dashboard (`app/main.py` - `/`)

**When**: Every visit to the dashboard

```python
# Refresh if cache expired (older than 1 hour)
await UserPreferencesService.refresh_if_needed(request, temp_response, access_token, force=False)

# Apply language to template rendering
lang = get_language_from_request_main(request)  # Checks session first

# Theme is applied client-side via cookie (see base.html)
```

#### C. Maillog Query (`app/main.py` - `/maillog`)

**When**: Every visit to the maillog page

```python
# Get timezone from session cache
user_timezone = UserPreferencesService.get_timezone(request)
user_language = UserPreferencesService.get_language(request)

# Pre-select timezone in form
<select id="timezone" name="timezone">
    <option value="UTC" {% if user_timezone == 'UTC' %}selected{% endif %}>UTC</option>
    <option value="America/Sao_Paulo" {% if user_timezone == 'America/Sao_Paulo' %}selected{% endif %}>America/São Paulo</option>
</select>
```

#### D. Permissions Page (`app/main.py` - `/permissions`)

**When**: Every visit to the permissions page

```python
# Refresh if cache expired
await UserPreferencesService.refresh_if_needed(request, temp_response, access_token, force=False)

# Apply language and theme
lang = get_language_from_request_main(request)
user_theme = UserPreferencesService.get_theme(request)
```

#### E. Profile Page (`app/services/routes.py` - `/profile`)

**When**: Every visit to the profile page

```python
# Refresh if cache expired
await UserPreferencesService.refresh_if_needed(request, temp_response, access_token, force=False)

# Display preferences from Authorization API
user_prefs = UserPreferencesService.get_all(request)
```

---

### 3. Theme Application (`app/templates/base.html`)

**How it works**:

1. **Immediate application** (before page render):
```javascript
// Runs BEFORE page renders to prevent flash
(function() {
    const theme = getCookie('theme') || 'auto';

    if (theme === 'dark') {
        document.documentElement.classList.add('dark');
    } else if (theme === 'light') {
        document.documentElement.classList.remove('dark');
    } else if (theme === 'auto') {
        // Auto mode - detect system preference
        if (window.matchMedia('(prefers-color-scheme: dark)').matches) {
            document.documentElement.classList.add('dark');
        }
    }
})();
```

2. **Tailwind dark mode configuration**:
```javascript
tailwind.config = {
    darkMode: 'class',  // Enable dark mode with class strategy
    // ...
}
```

3. **Cookie is set by UserPreferencesService**:
   - On login: `fetch_and_store()`
   - On refresh: `refresh_if_needed()`
   - 30-day expiry

---

### 4. Language Application

**Priority Order**:

1. Query parameter: `?lang=pt` (for manual switching)
2. **Session** (from Authorization API user preferences) ✅ **NEW**
3. Cookie: `preferred_language`
4. Accept-Language header
5. Default: `en`

**Implementation** (`app/main.py`):

```python
def get_language_from_request_main(request: Request) -> str:
    # 1. Check query parameter
    lang = request.query_params.get('lang')
    if lang in ['en', 'pt']:
        return lang

    # 2. Check session for user language preference (from Authorization API)
    try:
        from app.core.user_preferences import UserPreferencesService
        session_lang = UserPreferencesService.get_language(request)
        if session_lang:
            lang_code = session_lang.split('-')[0].lower()  # pt-BR -> pt
            if lang_code in ['en', 'pt']:
                return lang_code
    except Exception:
        pass

    # 3. Check cookie, then header, then default
    # ...
```

---

### 5. Timezone Application

**Maillog Form** (`app/templates/maillog.html`):

```html
<div>
    <label for="timezone">
        Timezone
        <span class="text-xs text-gray-500">(Default: {{ user_timezone }})</span>
    </label>
    <select id="timezone" name="timezone">
        <option value="UTC" {% if user_timezone == 'UTC' %}selected{% endif %}>UTC</option>
        <option value="America/Sao_Paulo" {% if user_timezone == 'America/Sao_Paulo' %}selected{% endif %}>América/São Paulo</option>
        <!-- More timezones -->

        <!-- Custom timezone (if not in list) -->
        {% if user_timezone not in ['UTC', 'America/Sao_Paulo', ...] %}
        <option value="{{ user_timezone }}" selected>{{ user_timezone }}</option>
        {% endif %}
    </select>
</div>
```

---

## API Endpoints

### Preferences Verification

**GET** `/api/v1/permissions/preferences/verify`

**Purpose**: Debug and verify that preferences are in sync between Authorization API, session, and cookies.

**Response**:
```json
{
  "status": "success",
  "source_of_truth": {
    "source": "Authorization API",
    "timezone": "America/Sao_Paulo",
    "language": "pt-BR",
    "theme": "dark"
  },
  "session_cache": {
    "source": "Session (server-side)",
    "timezone": "America/Sao_Paulo",
    "language": "pt-BR",
    "theme": "dark",
    "updated_at": "2025-10-21T16:30:00",
    "exists": true,
    "expired": false
  },
  "cookies": {
    "source": "Cookies (client-side)",
    "theme": "dark",
    "language": "pt"
  },
  "in_sync": {
    "timezone": true,
    "language": true,
    "theme": true
  },
  "recommendation": "✅ All preferences are in sync"
}
```

### User Context

**GET** `/api/v1/permissions/user-context`

**Purpose**: Fetch fresh user context from Authorization API.

**Response**:
```json
{
  "status": "success",
  "user": {
    "id": "uuid",
    "email": "user@example.com",
    "name": "User Name",
    "is_admin": false,
    "timezone": "America/Sao_Paulo",
    "language": "pt-BR",
    "theme_preference": "dark",
    "status": "active",
    "organization_id": "uuid",
    "organization_name": "Example Org"
  }
}
```

---

## Testing

### 1. Comprehensive Integration Test

**Script**: `helper-scripts/test_preferences_integration.py`

**Usage**:
```bash
# Auto-detect session from database
python helper-scripts/test_preferences_integration.py http://dev-server:8001

# Or provide session cookie manually
python helper-scripts/test_preferences_integration.py http://dev-server:8001 <SESSION_COOKIE>
```

**Tests**:
1. ✅ Preferences verification endpoint
2. ✅ Dashboard page preferences
3. ✅ Maillog page timezone preference
4. ✅ Permissions page preferences
5. ✅ User context from Authorization API

**Output**:
```
================================================================================
User Preferences Integration Test
================================================================================
Application URL: http://dev-server:8001
Authorization API: http://dev-server:8000
Timestamp: 2025-10-21T16:45:00

================================================================================

Test 1: Preferences Verification Endpoint
--------------------------------------------------------------------------------
✅ Status: 200

📊 Source of Truth (Authorization API):
  - Timezone: America/Sao_Paulo
  - Language: pt-BR
  - Theme: dark

💾 Session Cache (Server-side):
  - Timezone: America/Sao_Paulo
  - Language: pt-BR
  - Theme: dark
  - Updated: 2025-10-21T16:30:00
  - Expired: False

🍪 Cookies (Client-side):
  - Theme: dark
  - Language: pt

🔄 Synchronization:
  - Timezone in sync: ✅
  - Language in sync: ✅
  - Theme in sync: ✅

✅ All preferences are in sync

✅ TEST PASSED: All preferences are synchronized

...

================================================================================
Test Summary
================================================================================
✅ Tests Passed: 5
❌ Tests Failed: 0
📊 Total Tests: 5
================================================================================

🎉 All tests passed! Preferences integration is working correctly.
```

### 2. Manual Testing

**Step 1: Change preferences in Authorization API**

Update user preferences in the main dashboard (authorization API):
- Change timezone to: `America/Sao_Paulo`
- Change language to: `pt-BR`
- Change theme to: `dark`

**Step 2: Login to maillog-dash**

1. Logout from maillog-dash (if logged in)
2. Login again
3. Verify cookies are set:
   - `theme=dark`
   - `language=pt`

**Step 3: Verify dashboard**

1. Visit `/` (dashboard)
2. Check that theme is applied (dark mode)
3. Check that language is Portuguese

**Step 4: Verify maillog form**

1. Visit `/maillog`
2. Check that timezone dropdown defaults to `America/Sao_Paulo`

**Step 5: Verify preferences endpoint**

```bash
curl -X GET http://dev-server:8001/api/v1/permissions/preferences/verify \
  -H "Cookie: session_id=<YOUR_SESSION_ID>" | jq
```

Check that all preferences are in sync.

---

## Configuration

### Environment Variables

```bash
# Authorization API URL (required)
AUTHZ_API_URL=http://dev-server:8000

# Default preferences (used as fallback)
DEFAULT_LANGUAGE=en
DEFAULT_TIMEZONE=UTC
DEFAULT_THEME=auto

# Cache duration (optional)
PREFERENCES_CACHE_MAX_AGE_HOURS=1
```

### Preference Values

**Timezone**:
- Format: IANA timezone string (e.g., `America/Sao_Paulo`, `Europe/Lisbon`, `UTC`)
- Supported: All timezones in `zoneinfo.available_timezones()`

**Language**:
- Format: ISO language code (e.g., `en`, `pt`, `pt-BR`)
- Supported: `en`, `pt` (normalized from `pt-BR`, `pt-PT`)

**Theme**:
- Values: `light`, `dark`, `auto`
- `auto`: Uses system preference (`prefers-color-scheme`)

---

## Refresh Strategy

### When Preferences Are Refreshed

1. **On Login** (`/callback`):
   - ✅ Always fetches fresh preferences from Authorization API
   - Sets cookies and session

2. **On Dashboard** (`/`):
   - ✅ Refreshes if cache expired (older than 1 hour)
   - ✅ Refreshes if preferences missing from session

3. **On Maillog** (`/maillog`):
   - Uses cached preferences from session
   - No automatic refresh (relies on dashboard refresh)

4. **On Permissions** (`/permissions`):
   - ✅ Refreshes if cache expired (older than 1 hour)
   - ✅ Refreshes if preferences missing from session

5. **On Profile** (`/profile`):
   - ✅ Refreshes if cache expired (older than 1 hour)
   - ✅ Refreshes if preferences missing from session

### Cache Expiry

- **Duration**: 1 hour (configurable)
- **Storage**: Session timestamp `preferences_updated_at`
- **Behavior**: Auto-refresh on next page load after expiry

---

## Troubleshooting

### Preferences Not Applying

**Symptom**: Theme/language/timezone not updating

**Solution**:
1. Check Authorization API is accessible:
   ```bash
   curl http://dev-server:8000/health
   ```

2. Verify preferences endpoint:
   ```bash
   curl http://dev-server:8001/api/v1/permissions/preferences/verify -H "Cookie: session_id=<YOUR_SESSION>"
   ```

3. Check if preferences are out of sync:
   - If `in_sync` is false, logout and login again

4. Check session expiry:
   - Sessions expire after 14 days
   - Preferences cache expires after 1 hour

### Theme Not Applied Immediately

**Symptom**: Flash of wrong theme before correct theme loads

**Solution**:
- Check that `theme` cookie is set
- Verify base.html has theme script BEFORE Tailwind CSS
- Clear browser cache

### Language Not Changing

**Symptom**: UI still in English despite Portuguese preference

**Solution**:
1. Check session has language:
   ```python
   request.session.get('user_language')
   ```

2. Check language normalization:
   - `pt-BR` should normalize to `pt`

3. Check translation files exist:
   ```bash
   ls locales/pt.json
   ```

---

## Files Modified/Created

### Created
- `app/core/user_preferences.py` - UserPreferencesService (280 lines)
- `helper-scripts/test_preferences_integration.py` - Integration test script
- `PREFERENCES_INTEGRATION.md` - This document

### Modified
- `app/api/v1/endpoints/auth.py` - Added preference fetching on login callback
- `app/api/v1/endpoints/permissions.py` - Added `/preferences/verify` endpoint
- `app/main.py`:
  - Updated dashboard endpoint to refresh preferences
  - Updated maillog endpoint to pass timezone
  - Updated permissions endpoint to refresh preferences
  - Updated language detection to prioritize session preferences
- `app/services/routes.py` - Updated profile endpoint to use UserPreferencesService
- `app/templates/base.html` - Theme application script and Tailwind dark mode
- `app/templates/maillog.html` - Pre-select user timezone

---

## Conclusion

✅ **Authorization API is now the single source of truth for user preferences**

✅ **All pages apply timezone, language, and theme from Authorization API**

✅ **Preferences are cached for performance with 1-hour automatic refresh**

✅ **Comprehensive testing available via helper script**

✅ **Compatible with uvicorn --reload for development**

---

**Last Updated**: 2025-10-21
**Version**: 0.1.0
**Author**: Maillog-Dash Team
