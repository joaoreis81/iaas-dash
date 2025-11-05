# Module Design System Package

**Version**: 1.0.0 (based on intesys-dash v0.2.2)

Complete design system package for external modules to replicate the intesys-dash look and feel without authentication functionality.

---

## Overview

This package contains everything needed to create dashboard modules that match the intesys-dash UI/UX:

- ✅ **Theme System** - Light/dark/auto modes with cookie-based persistence
- ✅ **Internationalization** - English (en-US) and Portuguese (pt-BR) support
- ✅ **Tailwind CSS** - Production-ready build system with dark mode
- ✅ **UI Components** - Complete component library (buttons, forms, cards, tables, modals)
- ✅ **JavaScript Utilities** - Theme switching, language management, dashboard helpers
- ✅ **Integration Examples** - Python/FastAPI and Node.js/Express implementations

---

## Important Constraint

**External modules have NO authentication or registration pages.**

- User logs into Main Dashboard (https://dash.intesys.io)
- Main Dashboard sets secure cookies (session_id, theme, language)
- User navigates to External Module
- External Module validates token with Main Dashboard API
- If valid: Render dashboard
- If invalid: Redirect to Main Dashboard login

---

## Package Structure

```
module_design/
├── README.md                          # This file (quick start guide)
├── ARCHITECTURE.md                    # System architecture overview
├── THEME_SYSTEM.md                   # Theme implementation guide
├── I18N_SYSTEM.md                    # Internationalization guide
├── TAILWIND_BUILD.md                 # Tailwind CSS build process
├── COMPONENT_LIBRARY.md              # UI components reference
├── INTEGRATION_GUIDE.md              # Step-by-step implementation
├── css/
│   ├── tailwind.css                  # Built Tailwind (36KB minified)
│   ├── dashboard.css                 # Custom components (605 lines)
│   └── input.css                     # Tailwind source
├── js/
│   ├── preferences.js                # Theme + language switching (406 lines)
│   └── dashboard.js                  # Utilities & helpers (414 lines)
├── locales/
│   ├── en-US.json                    # English translations (754 lines)
│   └── pt-BR.json                    # Portuguese translations (754 lines)
├── config/
│   ├── tailwind.config.js            # Tailwind configuration
│   └── package.json                  # Node.js build scripts
├── templates/
│   ├── base_layout.html              # Dashboard base layout
│   ├── navigation.html               # Navigation component
│   └── dashboard_example.html        # Example dashboard page
└── examples/
    ├── python_fastapi/
    │   ├── main.py                   # FastAPI integration example
    │   ├── requirements.txt          # Python dependencies
    │   └── README.md                 # Python setup guide
    └── nodejs_express/
        ├── app.js                    # Express integration example
        ├── package.json              # Node.js dependencies
        └── README.md                 # Node.js setup guide
```

---

## Quick Start

### For AI Assistants

This package is designed for AI assistants to quickly implement a dashboard module that matches the main dashboard's UI/UX.

**Read these files in order:**

1. **README.md** (this file) - Overview and quick start
2. **ARCHITECTURE.md** - Understand the theme/i18n/auth flow
3. **INTEGRATION_GUIDE.md** - Step-by-step implementation checklist
4. **THEME_SYSTEM.md** - Theme switching implementation
5. **I18N_SYSTEM.md** - Language management implementation
6. **TAILWIND_BUILD.md** - CSS build setup
7. **COMPONENT_LIBRARY.md** - UI component reference

**Then choose an integration example:**

- Python/FastAPI: `examples/python_fastapi/`
- Node.js/Express: `examples/nodejs_express/`

### For Developers

**Step 1: Copy Static Assets**

```bash
# Copy CSS files to your project
cp module_design/css/* your-module/static/css/

# Copy JavaScript files
cp module_design/js/* your-module/static/js/

# Copy locale files
cp module_design/locales/* your-module/locales/

# Copy Tailwind config
cp module_design/config/tailwind.config.js your-module/
cp module_design/config/package.json your-module/
```

**Step 2: Install Node.js Dependencies (for Tailwind build)**

```bash
cd your-module
npm install
```

**Step 3: Build Tailwind CSS (if customizing)**

```bash
# One-time build
npm run build:css

# Watch mode (development)
npm run watch:css
```

**Step 4: Implement Authentication Validation**

**Python/FastAPI Example:**

```python
import httpx
from fastapi import HTTPException, Request

MAIN_DASHBOARD_URL = "https://dash.intesys.io"

async def validate_session(request: Request):
    session_id = request.cookies.get("session_id")

    if not session_id:
        return RedirectResponse(f"{MAIN_DASHBOARD_URL}/auth/login")

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{MAIN_DASHBOARD_URL}/api/v1/authz/user-context",
            cookies={"session_id": session_id}
        )

        if response.status_code == 200:
            return response.json()  # User context
        else:
            return RedirectResponse(f"{MAIN_DASHBOARD_URL}/auth/login")
```

**Node.js/Express Example:**

```javascript
const axios = require('axios');

const MAIN_DASHBOARD_URL = 'https://dash.intesys.io';

async function validateSession(req, res, next) {
  const sessionId = req.cookies.session_id;

  if (!sessionId) {
    return res.redirect(`${MAIN_DASHBOARD_URL}/auth/login`);
  }

  try {
    const response = await axios.get(
      `${MAIN_DASHBOARD_URL}/api/v1/authz/user-context`,
      { headers: { Cookie: `session_id=${sessionId}` } }
    );

    req.userContext = response.data;
    next();
  } catch (error) {
    res.redirect(`${MAIN_DASHBOARD_URL}/auth/login`);
  }
}
```

**Step 5: Integrate Theme and Language**

**HTML Template:**

```html
<!DOCTYPE html>
<html lang="{{ language }}" data-theme="{{ theme }}">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Your Module</title>

    <!-- Tailwind CSS -->
    <link rel="stylesheet" href="/static/css/tailwind.css">
    <link rel="stylesheet" href="/static/css/dashboard.css">

    <!-- Theme initialization (prevent flash) -->
    <script>
        const theme = document.documentElement.getAttribute('data-theme') || 'auto';
        if (theme === 'dark') {
            document.documentElement.classList.add('dark');
        } else if (theme === 'auto') {
            if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
                document.documentElement.classList.add('dark');
            }
        }
    </script>
</head>
<body class="bg-gray-50 dark:bg-gray-900">
    <!-- Your dashboard content -->

    <!-- JavaScript -->
    <script src="/static/js/preferences.js"></script>
    <script src="/static/js/dashboard.js"></script>
    <script>
        // Initialize preferences (read cookies, apply theme)
        window.PreferencesAPI.initAuthenticatedPreferences();
    </script>
</body>
</html>
```

**Step 6: Test**

1. Start your module server
2. Ensure Main Dashboard is running
3. Login to Main Dashboard
4. Navigate to your module
5. Verify theme/language work correctly

---

## Authentication Flow (External Modules)

```
┌─────────────────────────────────────────────────────────────────────┐
│ 1. User logs into Main Dashboard (https://dash.intesys.io)         │
│    - Keycloak OAuth2 authentication                                 │
│    - Main Dashboard validates credentials                           │
│    - Sets secure cookies:                                           │
│      • session_id (httpOnly, secure, sameSite=lax)                 │
│      • preferred_theme (light/dark/auto)                           │
│      • preferred_language (en-US/pt-BR)                            │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 2. User clicks link to External Module (https://module.intesys.io) │
│    - Browser automatically sends cookies (same domain/subdomain)    │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 3. External Module Validates Session                                │
│    - Reads session_id cookie                                        │
│    - Calls Main Dashboard API:                                      │
│      GET /api/v1/authz/user-context                                 │
│      Cookie: session_id=...                                         │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    │                               │
                    ▼                               ▼
        ┌──────────────────────┐      ┌──────────────────────┐
        │ Valid Session         │      │ Invalid Session       │
        │ (200 OK)             │      │ (401/403)            │
        └──────────────────────┘      └──────────────────────┘
                    │                               │
                    ▼                               ▼
    ┌──────────────────────────┐    ┌──────────────────────────┐
    │ Response includes:       │    │ Redirect to Main         │
    │ - user_id               │    │ Dashboard login:         │
    │ - email                 │    │ https://dash.intesys.io/ │
    │ - name                  │    │ auth/login              │
    │ - is_admin              │    └──────────────────────────┘
    │ - organization_id       │
    │ - language              │
    │ - theme_preference      │
    └──────────────────────────┘
                    │
                    ▼
    ┌──────────────────────────────────┐
    │ 4. External Module Renders UI    │
    │    - Read theme cookie → apply   │
    │    - Read language cookie → i18n │
    │    - Render dashboard content    │
    └──────────────────────────────────┘
```

---

## Key Features

### 1. Theme System

**Three Theme Options:**

- **Light** ☀️ - Bright interface
- **Dark** 🌙 - Dark mode optimized for low-light
- **Auto** ◐ - Follows system preference (dynamic)

**Storage:**

- **For auth pages** (external modules don't have these): Cookie only
- **For dashboard pages**: Cookie for unauthenticated, database for authenticated
- **External modules**: Always use cookie (no database needed)

**Implementation:**

- CSS: `dark:` Tailwind classes
- JavaScript: `preferences.js` handles theme switching
- Cookie: `preferred_theme=light|dark|auto`

### 2. Internationalization

**Supported Languages:**

- **en-US** - English (United States)
- **pt-BR** - Português (Brasil)

**Translation Format:**

```json
{
  "common": {
    "save": "Save",
    "cancel": "Cancel"
  },
  "dashboard": {
    "title": "Dashboard"
  }
}
```

**Usage:**

- Backend: Load JSON file, replace keys with values
- Frontend: JavaScript can access translations via global object
- Cookie: `preferred_language=en-US|pt-BR`

### 3. Tailwind CSS

**Build Process:**

```bash
# Input file (input.css)
@tailwind base;
@tailwind components;
@tailwind utilities;

# Build command
npx tailwindcss -i input.css -o tailwind.css --minify

# Output: 36KB minified CSS
```

**Dark Mode:**

```javascript
// tailwind.config.js
module.exports = {
  darkMode: 'class',  // Use .dark class for dark mode
  theme: {
    extend: {
      colors: {
        primary: { /* ... */ }
      }
    }
  }
}
```

### 4. UI Components

**Included Components:**

- Navigation (sidebar, header)
- Buttons (primary, secondary, danger, success)
- Forms (inputs, selects, textareas with validation)
- Cards (stats, content, hover effects)
- Tables (responsive with hover states)
- Modals (animated with backdrop)
- Badges (status indicators)
- Loading indicators (spinners, progress bars)
- Activity timeline
- Notifications/toasts

**See**: `COMPONENT_LIBRARY.md` for complete reference with HTML examples

---

## Integration Checklist

- [ ] Copy static files (CSS, JS, locales)
- [ ] Install Node.js dependencies (`npm install`)
- [ ] Set up Tailwind build (if customizing)
- [ ] Implement session validation (Main Dashboard API call)
- [ ] Create base HTML layout with theme/language support
- [ ] Add theme toggle button (calls `cycleAuthenticatedTheme()`)
- [ ] Add language switcher (calls `changeLanguageAuthenticated()`)
- [ ] Test theme switching (light/dark/auto)
- [ ] Test language switching (en/pt with page reload)
- [ ] Test authentication flow (login redirect)
- [ ] Verify dark mode styles
- [ ] Verify responsive design

---

## Main Dashboard Integration Points

### Required API Endpoints

**1. User Context (Token Validation)**

```
GET https://dash.intesys.io/api/v1/authz/user-context
Cookie: session_id=...

Response (200 OK):
{
  "id": "uuid",
  "email": "user@example.com",
  "name": "User Name",
  "is_admin": true,
  "organization_id": "uuid",
  "organization_name": "Organization Name",
  "language": "en-US",
  "theme_preference": "dark",
  "timezone": "America/Sao_Paulo",
  "status": "active"
}

Response (401 Unauthorized):
{
  "detail": "Not authenticated"
}
```

**2. Check Permission (Optional - if module requires granular permissions)**

```
POST https://dash.intesys.io/api/v1/authz/check
Cookie: session_id=...
Content-Type: application/json

{
  "module_key": "email_log_tool",
  "permission_key": "view"
}

Response (200 OK):
{
  "has_permission": true,
  "module_key": "email_log_tool",
  "permission_key": "view"
}
```

### Cookies Set by Main Dashboard

```
session_id=<secure-token>; HttpOnly; Secure; SameSite=Lax; Max-Age=1209600
preferred_theme=auto; Max-Age=31536000; Path=/; SameSite=Lax
preferred_language=en-US; Max-Age=31536000; Path=/; SameSite=Lax
```

---

## Development Workflow

### Local Development

```bash
# Terminal 1: Start Main Dashboard
cd intesys-dash
source venv/bin/activate
python app/main.py

# Terminal 2: Start External Module
cd your-module
npm install
npm run watch:css  # Auto-rebuild Tailwind on changes
python app/main.py  # or node app.js
```

### Customization

**To add a new color:**

```javascript
// tailwind.config.js
module.exports = {
  theme: {
    extend: {
      colors: {
        brand: {
          500: '#your-color',
          // Add dark mode variant
        }
      }
    }
  }
}
```

**To add a new translation key:**

```json
// locales/en-US.json
{
  "your_module": {
    "title": "Your Module Title",
    "subtitle": "Your Module Subtitle"
  }
}

// locales/pt-BR.json
{
  "your_module": {
    "title": "Título do Seu Módulo",
    "subtitle": "Subtítulo do Seu Módulo"
  }
}
```

---

## Troubleshooting

### Theme not applying

- **Check**: Cookie `preferred_theme` exists
- **Check**: JavaScript file `preferences.js` loaded
- **Check**: Theme initialization script runs before body renders
- **Check**: CSS file `tailwind.css` includes dark mode classes

### Language not switching

- **Check**: Cookie `preferred_language` exists
- **Check**: Backend reads cookie and loads correct JSON file
- **Check**: All translation keys exist in both `en-US.json` and `pt-BR.json`

### Authentication redirect loop

- **Check**: Main Dashboard is running and accessible
- **Check**: API endpoint `/api/v1/authz/user-context` returns 200
- **Check**: Cookie `session_id` is being sent with request
- **Check**: Cookie domain matches or is subdomain of main dashboard

### Dark mode styles not working

- **Check**: `darkMode: 'class'` in `tailwind.config.js`
- **Check**: `.dark` class added to `<html>` element
- **Check**: All components use `dark:` Tailwind classes
- **Check**: Rebuild Tailwind CSS after changes

---

## Further Reading

- **ARCHITECTURE.md** - System architecture and data flow
- **THEME_SYSTEM.md** - Detailed theme implementation guide
- **I18N_SYSTEM.md** - Internationalization best practices
- **TAILWIND_BUILD.md** - Tailwind CSS build and customization
- **COMPONENT_LIBRARY.md** - Complete UI component reference
- **INTEGRATION_GUIDE.md** - Step-by-step implementation guide

---

## Support

For questions about this design system package:

1. Read the documentation files in this directory
2. Check the integration examples (`examples/`)
3. Review the Main Dashboard code (`intesys-dash/`)
4. Contact the intesys-dash development team

---

## Version History

**v1.0.0** (2025-10-30)
- Initial release
- Based on intesys-dash v0.2.2
- Theme system with light/dark/auto modes
- Internationalization (en-US, pt-BR)
- Tailwind CSS v3 with dark mode support
- Complete UI component library
- Python/FastAPI and Node.js/Express examples

---

**Last Updated**: 2025-10-30
**Intesys Dashboard Version**: v0.2.2
