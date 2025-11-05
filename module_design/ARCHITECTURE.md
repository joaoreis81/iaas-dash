# Design System Architecture

**Purpose**: Understanding the theme system, internationalization, and authentication flow for external modules

---

## System Overview

The design system has three core subsystems:

1. **Theme System** - Light/dark/auto mode with cookie storage
2. **Internationalization** - Multi-language support with JSON translations
3. **Authentication** - Token validation via Main Dashboard API

All three work together to provide a consistent user experience across external modules.

---

## 1. Theme System Architecture

### Theme Storage Strategy

**For External Modules:**
- **Storage**: Browser cookie only (no database)
- **Cookie Name**: `preferred_theme`
- **Values**: `light`, `dark`, `auto`
- **Max-Age**: 1 year (31536000 seconds)

**Why Cookie-Based?**
External modules don't manage user accounts, so they can't store preferences in a database. Cookies provide persistent storage that survives page reloads.

### Theme Application Flow

```
┌──────────────────────────────────────────────────────────────────┐
│ 1. Page Load                                                     │
│    - Read cookie: preferred_theme                                │
│    - Default to 'auto' if not set                               │
└──────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────────────┐
│ 2. Apply Theme (Before Body Renders)                            │
│    - Set data-theme attribute on <html> element                 │
│    - Add/remove .dark class based on theme:                     │
│      • light → remove .dark                                     │
│      • dark  → add .dark                                        │
│      • auto  → check system preference, add/remove .dark       │
└──────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────────────┐
│ 3. CSS Applies Styles                                            │
│    - Tailwind's dark mode strategy: darkMode: 'class'          │
│    - When .dark class present → dark: variants active          │
│    - When .dark class absent → light variants active           │
└──────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────────────┐
│ 4. User Toggles Theme                                            │
│    - Click theme button → cycleTheme()                          │
│    - Cycle: light → dark → auto → light                        │
│    - Update cookie with new theme                               │
│    - Reapply theme (update .dark class)                         │
│    - Update theme icon display                                   │
└──────────────────────────────────────────────────────────────────┘
```

### Theme Initialization (Critical)

**HTML Template:**

```html
<!DOCTYPE html>
<html lang="en" data-theme="auto">
<head>
    <meta charset="UTF-8">
    <title>Your Module</title>
    <link rel="stylesheet" href="/static/css/tailwind.css">

    <!-- CRITICAL: Theme init BEFORE body to prevent flash -->
    <script>
        // Read theme from data-theme attribute (set by server)
        const theme = document.documentElement.getAttribute('data-theme') || 'auto';

        // Apply dark class immediately
        if (theme === 'dark') {
            document.documentElement.classList.add('dark');
        } else if (theme === 'auto') {
            // Check system preference
            if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
                document.documentElement.classList.add('dark');
            }
        }
        // light mode: do nothing (no .dark class)
    </script>
</head>
<body>
    <!-- Content renders with correct theme -->
</body>
</html>
```

**Why Before Body?**
If theme is applied after body loads, users see a flash of wrong theme (FOUC - Flash of Unstyled Content).

### Auto Mode Details

**Auto mode** dynamically follows the system preference:

```javascript
// Listen for system theme changes
window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {
    const theme = getPreferenceCookie('preferred_theme');
    if (theme === 'auto') {
        if (e.matches) {
            document.documentElement.classList.add('dark');
        } else {
            document.documentElement.classList.remove('dark');
        }
    }
});
```

Users who set "auto" mode will see the theme automatically change when they switch their OS theme (macOS dark mode, Windows dark mode, etc.).

---

## 2. Internationalization Architecture

### Language Storage Strategy

**For External Modules:**
- **Storage**: Browser cookie only (no database)
- **Cookie Name**: `preferred_language`
- **Values**: `en-US`, `pt-BR`
- **Max-Age**: 1 year (31536000 seconds)

### Translation File Format

**JSON Structure (Dot Notation):**

```json
{
  "common": {
    "save": "Save",
    "cancel": "Cancel",
    "delete": "Delete"
  },
  "dashboard": {
    "title": "Dashboard",
    "welcome": "Welcome, {name}!"
  },
  "your_module": {
    "title": "Your Module",
    "description": "Module description here"
  }
}
```

**Key Format Rules:**
- Use dot notation: `common.save`, `dashboard.title`
- Support placeholders: `{name}`, `{count}`, etc.
- Organize by feature/component

### Translation Flow

```
┌──────────────────────────────────────────────────────────────────┐
│ 1. Page Request                                                  │
│    - User navigates to module                                    │
│    - HTTP Request includes Cookie: preferred_language=en-US     │
└──────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────────────┐
│ 2. Backend Loads Translation File                                │
│    - Read cookie preferred_language                              │
│    - Load JSON file: locales/{language}.json                    │
│    - Parse into dictionary/object                                │
└──────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────────────┐
│ 3. Backend Renders Template                                      │
│    - Replace translation keys with values                        │
│    - Example (Jinja2):                                           │
│      {{ 'common.save' | translate }} → "Save"                   │
│    - Example (EJS):                                              │
│      <%= t('common.save') %> → "Save"                           │
└──────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────────────┐
│ 4. User Changes Language                                         │
│    - Click language dropdown → select new language               │
│    - JavaScript: changeLanguageAuthenticated(lang)              │
│    - Update cookie: preferred_language=pt-BR                    │
│    - Reload page (to re-render with new translations)           │
└──────────────────────────────────────────────────────────────────┘
```

### Backend Translation Implementation

**Python/FastAPI Example:**

```python
import json
from fastapi import Request

def load_translations(language: str) -> dict:
    """Load translation file for given language"""
    with open(f"locales/{language}.json", "r", encoding="utf-8") as f:
        return json.load(f)

def translate(key: str, translations: dict, **kwargs) -> str:
    """Get translation by dot notation key"""
    keys = key.split(".")
    value = translations

    for k in keys:
        value = value.get(k, key)
        if not isinstance(value, dict):
            break

    # Replace placeholders
    for placeholder, replacement in kwargs.items():
        value = value.replace(f"{{{placeholder}}}", str(replacement))

    return value

# Jinja2 filter
def translate_filter(key: str):
    language = request.cookies.get("preferred_language", "en-US")
    translations = load_translations(language)
    return translate(key, translations)

# Register filter
app.jinja_env.filters["translate"] = translate_filter
```

**Node.js/Express Example:**

```javascript
const fs = require('fs');

function loadTranslations(language) {
  const content = fs.readFileSync(`locales/${language}.json`, 'utf-8');
  return JSON.parse(content);
}

function translate(key, translations, replacements = {}) {
  const keys = key.split('.');
  let value = translations;

  for (const k of keys) {
    value = value[k];
    if (typeof value !== 'object') break;
  }

  // Replace placeholders
  for (const [placeholder, replacement] of Object.entries(replacements)) {
    value = value.replace(`{${placeholder}}`, replacement);
  }

  return value;
}

// Middleware to add translation function to templates
app.use((req, res, next) => {
  const language = req.cookies.preferred_language || 'en-US';
  const translations = loadTranslations(language);

  res.locals.t = (key, replacements) => translate(key, translations, replacements);
  next();
});
```

### Frontend Translation (JavaScript)

**For dynamic content:**

```javascript
// Load translations into global object
window.translations = {
  "common": {
    "save": "Save",
    "cancel": "Cancel"
  }
};

// Helper function
function t(key) {
  const keys = key.split('.');
  let value = window.translations;

  for (const k of keys) {
    value = value[k];
    if (typeof value !== 'object') break;
  }

  return value || key;
}

// Usage
document.querySelector('#save-btn').textContent = t('common.save');
```

---

## 3. Authentication Architecture

### Session Validation Flow

**External modules DO NOT handle authentication** - they validate tokens with the Main Dashboard.

```
┌──────────────────────────────────────────────────────────────────┐
│ User Request to External Module                                  │
│ GET https://module.intesys.io/dashboard                         │
│ Cookie: session_id=abc123xyz...                                 │
└──────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────────────┐
│ External Module: Read session_id Cookie                         │
│ - Check if cookie exists                                         │
│ - If missing → redirect to Main Dashboard login                 │
└──────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────────────┐
│ External Module: Validate with Main Dashboard                   │
│ GET https://dash.intesys.io/api/v1/authz/user-context          │
│ Cookie: session_id=abc123xyz...                                 │
└──────────────────────────────────────────────────────────────────┘
                            │
                ┌───────────┴───────────┐
                │                       │
                ▼                       ▼
    ┌───────────────────┐   ┌───────────────────┐
    │ Valid (200 OK)    │   │ Invalid (401)     │
    └───────────────────┘   └───────────────────┘
                │                       │
                ▼                       ▼
    ┌───────────────────┐   ┌───────────────────┐
    │ Response includes:│   │ Redirect to Login │
    │ - user_id        │   │ https://dash.     │
    │ - email          │   │ intesys.io/       │
    │ - name           │   │ auth/login        │
    │ - is_admin       │   └───────────────────┘
    │ - organization_id│
    └───────────────────┘
                │
                ▼
    ┌───────────────────────────────┐
    │ Render Dashboard              │
    │ - Store user context          │
    │ - Apply theme/language        │
    │ - Show dashboard content      │
    └───────────────────────────────┘
```

### API Response Format

**Success Response (200 OK):**

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "email": "user@example.com",
  "name": "John Doe",
  "is_admin": true,
  "organization_id": "660e8400-e29b-41d4-a716-446655440000",
  "organization_name": "Acme Corporation",
  "language": "en-US",
  "theme_preference": "dark",
  "timezone": "America/Sao_Paulo",
  "status": "active"
}
```

**Error Response (401 Unauthorized):**

```json
{
  "detail": "Not authenticated"
}
```

### Implementation Example (Python/FastAPI)

```python
import httpx
from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse

MAIN_DASHBOARD_URL = "https://dash.intesys.io"

async def validate_session(request: Request):
    """
    Validate session with Main Dashboard.
    Returns user context if valid, redirects to login if invalid.
    """
    session_id = request.cookies.get("session_id")

    if not session_id:
        # No session cookie - redirect to login
        return RedirectResponse(
            url=f"{MAIN_DASHBOARD_URL}/auth/login",
            status_code=302
        )

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{MAIN_DASHBOARD_URL}/api/v1/authz/user-context",
                cookies={"session_id": session_id},
                timeout=5.0  # 5 second timeout
            )

            if response.status_code == 200:
                return response.json()  # User context
            else:
                # Invalid session - redirect to login
                return RedirectResponse(
                    url=f"{MAIN_DASHBOARD_URL}/auth/login",
                    status_code=302
                )
    except httpx.RequestError:
        # Network error - Main Dashboard might be down
        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable"
        )

# Use in route
@app.get("/dashboard")
async def dashboard_page(request: Request):
    user_context = await validate_session(request)

    if isinstance(user_context, RedirectResponse):
        return user_context

    # User is authenticated - render dashboard
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "user": user_context
    })
```

### Session Cookie Details

**Cookie Set by Main Dashboard:**

```
session_id=<secure-token>
  HttpOnly  → JavaScript cannot access (security)
  Secure    → Only sent over HTTPS
  SameSite=Lax → Sent with top-level navigation
  Max-Age=1209600 → 14 days expiration
  Path=/    → Valid for all paths
```

**Why This Works for External Modules:**

If your external module is on the same domain or subdomain as the Main Dashboard:
- `dash.intesys.io` (Main Dashboard)
- `module.intesys.io` (External Module)

Then the `session_id` cookie will be automatically sent with requests, enabling single sign-on (SSO) across all modules.

---

## 4. Data Flow Diagram

### Complete User Journey

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         1. User Logs In                                 │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │ User → Main Dashboard → Keycloak → Success                       │  │
│  │ Cookies set:                                                      │  │
│  │   • session_id (14 days, httpOnly, secure)                      │  │
│  │   • preferred_theme (1 year)                                     │  │
│  │   • preferred_language (1 year)                                  │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    2. User Navigates to External Module                 │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │ Click link: https://module.intesys.io/dashboard                 │  │
│  │ Browser sends cookies automatically:                              │  │
│  │   • session_id                                                   │  │
│  │   • preferred_theme                                              │  │
│  │   • preferred_language                                           │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    3. External Module Validates Token                   │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │ Read session_id cookie                                            │  │
│  │ Call Main Dashboard API:                                          │  │
│  │   GET /api/v1/authz/user-context                                 │  │
│  │   Cookie: session_id=...                                          │  │
│  │                                                                   │  │
│  │ Response (200): User context with theme/language preferences     │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    4. External Module Renders Dashboard                 │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │ Read preferred_theme cookie → apply theme                        │  │
│  │ Read preferred_language cookie → load translations               │  │
│  │ Render HTML with:                                                 │  │
│  │   • <html data-theme="dark" class="dark">                       │  │
│  │   • Translated content                                            │  │
│  │   • User-specific data                                            │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    5. User Interacts with Dashboard                     │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │ Toggle Theme:                                                     │  │
│  │   • Click theme button                                            │  │
│  │   • JavaScript: cycleTheme()                                      │  │
│  │   • Update cookie + apply CSS                                     │  │
│  │   • No page reload needed                                         │  │
│  │                                                                   │  │
│  │ Change Language:                                                  │  │
│  │   • Click language dropdown                                       │  │
│  │   • JavaScript: changeLanguageAuthenticated(lang)                │  │
│  │   • Update cookie                                                 │  │
│  │   • Reload page (to re-render translations)                      │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 5. File Structure and Responsibilities

```
module_design/
├── css/
│   ├── tailwind.css           # ← Built CSS with dark mode classes
│   ├── dashboard.css          # ← Custom components (stats cards, badges, etc.)
│   └── input.css              # ← Tailwind source (@tailwind directives)
│
├── js/
│   ├── preferences.js         # ← Theme/language management
│   │   • detectBrowserTheme()
│   │   • applyTheme(theme)
│   │   • cycleTheme()
│   │   • changeLanguageAuthenticated(lang)
│   │
│   └── dashboard.js           # ← Dashboard utilities
│       • HTMX config
│       • Notification system
│       • Keyboard shortcuts
│       • Helper functions
│
├── locales/
│   ├── en-US.json            # ← English translations
│   └── pt-BR.json            # ← Portuguese translations
│
├── config/
│   ├── tailwind.config.js    # ← Tailwind configuration
│   │   • darkMode: 'class'
│   │   • Primary color palette
│   │   • Content paths
│   │
│   └── package.json          # ← Node.js build scripts
│       • npm run build:css (production build)
│       • npm run watch:css (development)
│
└── templates/
    ├── base_layout.html      # ← Base HTML structure
    │   • Theme initialization script
    │   • CSS/JS includes
    │   • Navigation
    │
    ├── navigation.html       # ← Sidebar/header with theme/language toggles
    │
    └── dashboard_example.html # ← Example dashboard page
```

---

## 6. Security Considerations

### Cookie Security

**session_id Cookie:**
- **HttpOnly**: JavaScript cannot access (prevents XSS attacks)
- **Secure**: Only sent over HTTPS (prevents man-in-the-middle attacks)
- **SameSite=Lax**: Protects against CSRF attacks

**Theme/Language Cookies:**
- **Not HttpOnly**: JavaScript needs access for theme switching
- **No Secure flag**: Can work over HTTP in development
- **Not security-sensitive**: Only contain UI preferences

### Token Validation

**Always validate on server-side:**

```python
# ❌ WRONG: Trust cookie without validation
session_id = request.cookies.get("session_id")
# Assume user is authenticated

# ✅ CORRECT: Validate with Main Dashboard API
session_id = request.cookies.get("session_id")
response = await validate_with_main_dashboard(session_id)
if response.status_code != 200:
    redirect_to_login()
```

### HTTPS Required in Production

**Development (HTTP):**
- Cookies work without Secure flag
- Fine for local testing

**Production (HTTPS):**
- MUST use HTTPS for all modules
- Cookies with Secure flag only sent over HTTPS
- SSL/TLS certificates required

---

## 7. Performance Considerations

### CSS Bundle Size

**Tailwind CSS (Production):**
- **Input**: 3-line source file
- **Output**: 36KB minified
- **Includes**: Only classes used in templates (via PurgeCSS)

**Custom CSS:**
- **dashboard.css**: 11.5KB (custom components)
- **Total CSS**: ~48KB minified

### JavaScript Bundle Size

**Included JavaScript:**
- **preferences.js**: 11.9KB (theme + language)
- **dashboard.js**: 13.2KB (utilities + HTMX config)
- **Total JS**: ~25KB

**External Dependencies:**
- **HTMX**: ~10KB (from CDN)
- **Alpine.js**: Optional (~15KB if needed)

### Optimization Tips

1. **CSS**: Use PurgeCSS to remove unused Tailwind classes
2. **JS**: Minify JavaScript files in production
3. **Caching**: Set long cache headers for static assets
4. **CDN**: Serve HTMX and Alpine.js from CDN

---

## Summary

This architecture provides:

- ✅ **Theme System** - Cookie-based, no database, works offline
- ✅ **Internationalization** - Server-rendered translations, fast
- ✅ **Authentication** - Secure token validation, centralized
- ✅ **Performance** - Small bundle sizes, optimized CSS
- ✅ **Security** - HttpOnly cookies, HTTPS required, server-side validation

External modules can focus on their domain logic while maintaining a consistent UI/UX with the main dashboard.

---

**Next Steps:**
- Read `THEME_SYSTEM.md` for detailed theme implementation
- Read `I18N_SYSTEM.md` for internationalization best practices
- Read `INTEGRATION_GUIDE.md` for step-by-step implementation

**Last Updated**: 2025-10-30
