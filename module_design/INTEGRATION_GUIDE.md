# Integration Guide

**Purpose**: Step-by-step checklist for implementing the design system in your external module

---

## Overview

This guide walks you through the complete integration process, from copying files to testing the final implementation.

**Estimated Time**: 2-3 hours

---

## Prerequisites

- [ ] Node.js (v16+) installed
- [ ] Python (3.11+) or Node.js (16+) for backend
- [ ] Main Dashboard running at https://dash.intesys.io
- [ ] Text editor or IDE

---

## Step 1: Copy Static Assets

**Copy CSS files:**

```bash
cp module_design/css/tailwind.css your-module/app/static/css/
cp module_design/css/dashboard.css your-module/app/static/css/
cp module_design/css/input.css your-module/app/static/css/
```

**Copy JavaScript files:**

```bash
cp module_design/js/preferences.js your-module/app/static/js/
cp module_design/js/dashboard.js your-module/app/static/js/
```

**Copy locale files:**

```bash
mkdir -p your-module/locales
cp module_design/locales/en-US.json your-module/locales/
cp module_design/locales/pt-BR.json your-module/locales/
```

**Copy config files:**

```bash
cp module_design/config/tailwind.config.js your-module/
cp module_design/config/package.json your-module/
```

**Verification:**

```bash
# Verify all files copied
ls -la your-module/app/static/css/
ls -la your-module/app/static/js/
ls -la your-module/locales/
ls -la your-module/tailwind.config.js
ls -la your-module/package.json
```

---

## Step 2: Install Dependencies

**Install Node.js dependencies (for Tailwind CSS build):**

```bash
cd your-module
npm install
```

**Expected output:**

```
added 116 packages in 5s
```

**Verify Tailwind CLI:**

```bash
npx tailwindcss --help
```

---

## Step 3: Configure Tailwind CSS

**Edit tailwind.config.js:**

Update `content` paths to match your project structure:

```javascript
module.exports = {
  content: [
    "./app/templates/**/*.html",   // ← Update if different
    "./app/static/js/**/*.js",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        primary: {
          50: '#f0f9ff',
          100: '#e0f2fe',
          200: '#bae6fd',
          300: '#7dd3fc',
          400: '#38bdf8',
          500: '#0ea5e9',
          600: '#0284c7',
          700: '#0369a1',
          800: '#075985',
          900: '#0c4a6e',
        },
      },
    },
  },
  plugins: [],
}
```

**Build CSS:**

```bash
npm run build:css
```

**Expected output:**

```
Done in 142ms
```

**Verify output file exists:**

```bash
ls -lh app/static/css/tailwind.css
# Should be ~36KB
```

---

## Step 4: Implement Authentication Validation

### Python/FastAPI Implementation

**Create app/core/auth.py:**

```python
import httpx
from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse

MAIN_DASHBOARD_URL = "https://dash.intesys.io"

async def validate_session(request: Request):
    """
    Validate session with Main Dashboard.
    Returns user context if valid, redirects if invalid.
    """
    session_id = request.cookies.get("session_id")

    if not session_id:
        return RedirectResponse(
            url=f"{MAIN_DASHBOARD_URL}/auth/login",
            status_code=302
        )

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{MAIN_DASHBOARD_URL}/api/v1/authz/user-context",
                cookies={"session_id": session_id},
                timeout=5.0
            )

            if response.status_code == 200:
                return response.json()
            else:
                return RedirectResponse(
                    url=f"{MAIN_DASHBOARD_URL}/auth/login",
                    status_code=302
                )
    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Authentication service unavailable"
        )
```

**Use in routes:**

```python
from app.core.auth import validate_session

@app.get("/dashboard")
async def dashboard_page(request: Request):
    user_context = await validate_session(request)

    if isinstance(user_context, RedirectResponse):
        return user_context

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "user": user_context
    })
```

### Node.js/Express Implementation

**Create app/middleware/auth.js:**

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
      {
        headers: { Cookie: `session_id=${sessionId}` },
        timeout: 5000
      }
    );

    req.userContext = response.data;
    next();
  } catch (error) {
    res.redirect(`${MAIN_DASHBOARD_URL}/auth/login`);
  }
}

module.exports = { validateSession };
```

**Use in routes:**

```javascript
const { validateSession } = require('./middleware/auth');

app.get('/dashboard', validateSession, (req, res) => {
  res.render('dashboard', {
    user: req.userContext
  });
});
```

---

## Step 5: Implement Translation System

### Python/FastAPI

**Create app/core/i18n.py:**

```python
import json
from pathlib import Path
from typing import Dict, Any

class I18nService:
    def __init__(self, locales_dir: str = "locales"):
        self.locales_dir = Path(locales_dir)
        self._cache: Dict[str, Dict] = {}

    def load_translations(self, language: str) -> Dict[str, Any]:
        if language in self._cache:
            return self._cache[language]

        file_path = self.locales_dir / f"{language}.json"

        if not file_path.exists():
            file_path = self.locales_dir / "en-US.json"

        with open(file_path, "r", encoding="utf-8") as f:
            translations = json.load(f)

        self._cache[language] = translations
        return translations

    def translate(self, key: str, language: str, **replacements) -> str:
        translations = self.load_translations(language)

        keys = key.split(".")
        value = translations

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return key

        if isinstance(value, str):
            for placeholder, replacement in replacements.items():
                value = value.replace(f"{{{placeholder}}}", str(replacement))

        return value

i18n = I18nService()
```

**Add Jinja2 filter:**

```python
def translate_filter(key: str, **kwargs) -> str:
    language = request.cookies.get("preferred_language", "en-US")
    return i18n.translate(key, language, **kwargs)

templates.env.filters["translate"] = translate_filter
```

### Node.js/Express

**Create app/services/i18n.js:**

```javascript
const fs = require('fs');
const path = require('path');

class I18nService {
  constructor(localesDir = 'locales') {
    this.localesDir = localesDir;
    this.cache = {};
  }

  loadTranslations(language) {
    if (this.cache[language]) {
      return this.cache[language];
    }

    let filePath = path.join(this.localesDir, `${language}.json`);

    if (!fs.existsSync(filePath)) {
      filePath = path.join(this.localesDir, 'en-US.json');
    }

    const content = fs.readFileSync(filePath, 'utf-8');
    const translations = JSON.parse(content);

    this.cache[language] = translations;
    return translations;
  }

  translate(key, language, replacements = {}) {
    const translations = this.loadTranslations(language);

    const keys = key.split('.');
    let value = translations;

    for (const k of keys) {
      if (value && typeof value === 'object' && k in value) {
        value = value[k];
      } else {
        return key;
      }
    }

    if (typeof value === 'string') {
      for (const [placeholder, replacement] of Object.entries(replacements)) {
        value = value.replace(`{${placeholder}}`, replacement);
      }
    }

    return value;
  }
}

const i18n = new I18nService();

module.exports = { i18n };
```

**Add middleware:**

```javascript
app.use((req, res, next) => {
  const language = req.cookies.preferred_language || 'en-US';
  res.locals.t = (key, replacements) => i18n.translate(key, language, replacements);
  res.locals.language = language;
  next();
});
```

---

## Step 6: Create Base Template

**Create app/templates/base.html:**

```html
<!DOCTYPE html>
<html lang="{{ language }}" data-theme="{{ theme }}">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}{{ 'dashboard.title' | translate }}{% endblock %}</title>

    <!-- CSS -->
    <link rel="stylesheet" href="/static/css/tailwind.css">
    <link rel="stylesheet" href="/static/css/dashboard.css">

    <!-- Theme initialization (CRITICAL - prevents flash) -->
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

    {% block head %}{% endblock %}
</head>
<body class="bg-gray-50 dark:bg-gray-900 text-gray-900 dark:text-gray-100">
    <!-- Navigation -->
    <nav class="bg-white dark:bg-gray-800 border-b border-gray-200 dark:border-gray-700">
        <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div class="flex justify-between h-16">
                <div class="flex items-center">
                    <h1 class="text-xl font-bold text-gray-900 dark:text-gray-100">
                        {{ 'your_module.title' | translate }}
                    </h1>
                </div>

                <div class="flex items-center space-x-4">
                    <!-- Theme toggle -->
                    <button onclick="window.PreferencesAPI.cycleTheme()" class="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700">
                        <svg id="theme-icon-light" class="w-6 h-6 hidden" fill="currentColor" viewBox="0 0 20 20">
                            <path d="M10 2a1 1 0 011 1v1a1 1 0 11-2 0V3a1 1 0 011-1zm4 8a4 4 0 11-8 0 4 4 0 018 0zm-.464 4.95l.707.707a1 1 0 001.414-1.414l-.707-.707a1 1 0 00-1.414 1.414zm2.12-10.607a1 1 0 010 1.414l-.706.707a1 1 0 11-1.414-1.414l.707-.707a1 1 0 011.414 0zM17 11a1 1 0 100-2h-1a1 1 0 100 2h1zm-7 4a1 1 0 011 1v1a1 1 0 11-2 0v-1a1 1 0 011-1zM5.05 6.464A1 1 0 106.465 5.05l-.708-.707a1 1 0 00-1.414 1.414l.707.707zm1.414 8.486l-.707.707a1 1 0 01-1.414-1.414l.707-.707a1 1 0 011.414 1.414zM4 11a1 1 0 100-2H3a1 1 0 000 2h1z"/>
                        </svg>
                        <svg id="theme-icon-dark" class="w-6 h-6 hidden" fill="currentColor" viewBox="0 0 20 20">
                            <path d="M17.293 13.293A8 8 0 016.707 2.707a8.001 8.001 0 1010.586 10.586z"/>
                        </svg>
                        <svg id="theme-icon-auto" class="w-6 h-6 hidden" fill="currentColor" viewBox="0 0 20 20">
                            <path d="M10 2a1 1 0 011 1v1a1 1 0 11-2 0V3a1 1 0 011-1zm4 8a4 4 0 11-8 0 4 4 0 018 0zm-.464 4.95l.707.707a1 1 0 001.414-1.414l-.707-.707a1 1 0 00-1.414 1.414zm2.12-10.607a1 1 0 010 1.414l-.706.707a1 1 0 11-1.414-1.414l.707-.707a1 1 0 011.414 0zM17 11a1 1 0 100-2h-1a1 1 0 100 2h1zm-7 4a1 1 0 011 1v1a1 1 0 11-2 0v-1a1 1 0 011-1zM5.05 6.464A1 1 0 106.465 5.05l-.708-.707a1 1 0 00-1.414 1.414l.707.707zm1.414 8.486l-.707.707a1 1 0 01-1.414-1.414l.707-.707a1 1 0 011.414 1.414zM4 11a1 1 0 100-2H3a1 1 0 000 2h1z" opacity="0.5"/>
                        </svg>
                    </button>

                    <!-- Language dropdown -->
                    <div class="relative" id="language-dropdown">
                        <button onclick="window.PreferencesAPI.toggleLanguageDropdown()" class="flex items-center space-x-2 px-3 py-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700">
                            <span id="current-lang">English</span>
                        </button>

                        <div id="language-menu" class="hidden absolute right-0 mt-2 w-48 rounded-lg shadow-lg bg-white dark:bg-gray-800 ring-1 ring-black ring-opacity-5 z-50">
                            <button onclick="window.PreferencesAPI.changeLanguageAuthenticated('en-US')" class="w-full text-left px-4 py-2 text-sm hover:bg-gray-100 dark:hover:bg-gray-700">
                                🇺🇸 English (US)
                            </button>
                            <button onclick="window.PreferencesAPI.changeLanguageAuthenticated('pt-BR')" class="w-full text-left px-4 py-2 text-sm hover:bg-gray-100 dark:hover:bg-gray-700">
                                🇧🇷 Português (BR)
                            </button>
                        </div>
                    </div>

                    <!-- User menu -->
                    <div class="flex items-center space-x-2">
                        <span class="text-sm text-gray-700 dark:text-gray-300">{{ user.name }}</span>
                    </div>
                </div>
            </div>
        </div>
    </nav>

    <!-- Main content -->
    <main class="max-w-7xl mx-auto py-6 px-4 sm:px-6 lg:px-8">
        {% block content %}{% endblock %}
    </main>

    <!-- JavaScript -->
    <script src="https://unpkg.com/htmx.org@1.9.10"></script>
    <script src="/static/js/preferences.js"></script>
    <script src="/static/js/dashboard.js"></script>
    <script>
        // Initialize preferences
        document.addEventListener('DOMContentLoaded', () => {
            window.PreferencesAPI.initAuthenticatedPreferences();
        });
    </script>

    {% block scripts %}{% endblock %}
</body>
</html>
```

---

## Step 7: Create Dashboard Page

**Create app/templates/dashboard.html:**

```html
{% extends "base.html" %}

{% block title %}{{ 'dashboard.title' | translate }}{% endblock %}

{% block content %}
<div class="space-y-6">
    <!-- Header -->
    <div>
        <h1 class="text-3xl font-bold text-gray-900 dark:text-gray-100">
            {{ 'dashboard.welcome' | translate(name=user.name) }}
        </h1>
        <p class="mt-2 text-gray-600 dark:text-gray-400">
            {{ 'your_module.description' | translate }}
        </p>
    </div>

    <!-- Stats cards -->
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        <div class="bg-white dark:bg-gray-800 rounded-lg shadow p-6">
            <h3 class="text-sm font-medium text-gray-600 dark:text-gray-400 mb-2">
                {{ 'your_module.stat1' | translate }}
            </h3>
            <p class="text-3xl font-bold text-gray-900 dark:text-gray-100">
                100
            </p>
        </div>
    </div>

    <!-- Content -->
    <div class="bg-white dark:bg-gray-800 rounded-lg shadow">
        <div class="px-6 py-4 border-b border-gray-200 dark:border-gray-700">
            <h2 class="text-lg font-semibold text-gray-900 dark:text-gray-100">
                {{ 'your_module.title' | translate }}
            </h2>
        </div>
        <div class="p-6">
            <p class="text-gray-600 dark:text-gray-400">
                Your module content goes here.
            </p>
        </div>
    </div>
</div>
{% endblock %}
```

---

## Step 8: Test Implementation

### Test Checklist

- [ ] **Authentication**
  - [ ] Navigate to your module without logging in → redirects to Main Dashboard login
  - [ ] Login to Main Dashboard → navigate to your module → shows dashboard
  - [ ] Session cookie is sent automatically

- [ ] **Theme System**
  - [ ] Click theme button → cycles through light/dark/auto
  - [ ] No flash of wrong theme on page load
  - [ ] Dark mode styles apply correctly
  - [ ] Theme persists after page reload

- [ ] **Language System**
  - [ ] Click language dropdown → see English and Portuguese options
  - [ ] Select Portuguese → page reloads in Portuguese
  - [ ] All text is translated
  - [ ] Language persists after page reload

- [ ] **UI Components**
  - [ ] All components render correctly
  - [ ] Hover states work
  - [ ] Focus states work (keyboard navigation)
  - [ ] Responsive design works (mobile/tablet/desktop)

- [ ] **Dark Mode**
  - [ ] All components have good contrast
  - [ ] No white backgrounds in dark mode
  - [ ] Text is readable
  - [ ] Images/icons are visible

---

## Step 9: Add Your Module Translations

**Add to locales/en-US.json:**

```json
{
  "your_module": {
    "title": "Your Module Title",
    "description": "Module description here",
    "stat1": "Total Items"
  }
}
```

**Add to locales/pt-BR.json:**

```json
{
  "your_module": {
    "title": "Título do Seu Módulo",
    "description": "Descrição do módulo aqui",
    "stat1": "Total de Itens"
  }
}
```

---

## Step 10: Production Deployment

- [ ] Build CSS for production: `npm run build:css`
- [ ] Verify tailwind.css is minified (~36KB)
- [ ] Set Main Dashboard URL to production: `https://dash.intesys.io`
- [ ] Ensure HTTPS is enabled
- [ ] Test authentication flow in production
- [ ] Test theme/language switching in production
- [ ] Verify cookies are set with Secure flag
- [ ] Check browser console for errors

---

## Troubleshooting

### Theme not working
- Check theme init script is in `<head>`
- Verify tailwind.config.js has `darkMode: 'class'`
- Rebuild CSS: `npm run build:css`

### Language not switching
- Verify locales/*.json files exist
- Check cookie `preferred_language` is set
- Verify translation function is working

### Authentication failing
- Check Main Dashboard is running
- Verify API endpoint: `/api/v1/authz/user-context`
- Check session_id cookie is being sent
- Test with curl: `curl -b "session_id=..." https://dash.intesys.io/api/v1/authz/user-context`

---

## Summary

**Completed Steps:**
- ✅ Copied static assets (CSS, JS, locales)
- ✅ Installed dependencies (npm)
- ✅ Configured Tailwind CSS
- ✅ Implemented authentication validation
- ✅ Implemented translation system
- ✅ Created base template
- ✅ Created dashboard page
- ✅ Tested all features
- ✅ Added module translations
- ✅ Deployed to production

**Total Time**: 2-3 hours

**Result**: Fully functional external module with consistent UI/UX matching the main dashboard.

---

**Need Help?**
- Review `ARCHITECTURE.md` for system overview
- Check `THEME_SYSTEM.md` for theme details
- Read `I18N_SYSTEM.md` for language details
- See `COMPONENT_LIBRARY.md` for UI components

**Last Updated**: 2025-10-30
