# Node.js Express Integration Example

**Purpose**: Complete working example of integrating the module_design system with Node.js Express

---

## Features

- ✅ Session-based authentication via Main Dashboard API
- ✅ Theme preference management (light/dark/auto)
- ✅ Language preference management (en-US/pt-BR)
- ✅ Server-side i18n with JSON translation files
- ✅ Dark mode support (Tailwind CSS)
- ✅ HTMX integration
- ✅ Protected routes with session validation
- ✅ Permission checking per module

---

## Prerequisites

- **Node.js**: 20 or higher
- **npm**: 10+
- **Main Dashboard**: Running and accessible

---

## Quick Start

### Step 1: Copy Module Design Files

```bash
# From the module_design directory, copy all files to your project
cp -r module_design/static your-project/
cp -r module_design/templates your-project/
cp -r module_design/locales your-project/
cp module_design/config/tailwind.config.js your-project/
cp module_design/config/package.json your-project/  # Merge with yours
```

### Step 2: Install Dependencies

```bash
cd your-project
npm install
```

### Step 3: Build Tailwind CSS

```bash
npm run build:css  # Builds production CSS
```

### Step 4: Configure Your Module

Edit `app.js`:

```javascript
// Update these constants
const MAIN_DASHBOARD_URL = "http://localhost:8000";  // Your dashboard URL
const MODULE_KEY = "your_module_key";  // Your module identifier
const SECRET_KEY = "your-secret-key-change-in-production";  // Change in production
```

**Or use environment variables** (`.env` file):

```bash
MAIN_DASHBOARD_URL=http://localhost:8000
MODULE_KEY=your_module_key
SECRET_KEY=your-secret-key-change-in-production
PORT=8001
DEBUG=true
```

Install `dotenv`:

```bash
npm install dotenv
```

Add to top of `app.js`:

```javascript
require('dotenv').config();
```

### Step 5: Create Translation Files

Create `locales/en-US.json`:

```json
{
  "dashboard": {
    "welcome": "Welcome to Your Dashboard",
    "title": "Dashboard"
  },
  "nav": {
    "dashboard": "Dashboard",
    "services": "Services",
    "settings": "Settings"
  },
  "errors": {
    "not_found": "Page not found",
    "no_permission": "You don't have permission to access this resource",
    "internal_error": "Internal server error"
  }
}
```

Create `locales/pt-BR.json` with Portuguese translations.

### Step 6: Run the Application

```bash
# Production mode
npm start

# Development mode (auto-reload)
npm run dev
```

Visit: `http://localhost:8001`

---

## Project Structure

```
your-project/
├── app.js                     # Express application
├── package.json               # Node.js dependencies & scripts
├── tailwind.config.js         # Tailwind configuration
├── .env                       # Environment variables (optional)
├── static/
│   ├── css/
│   │   ├── input.css          # Tailwind source
│   │   ├── tailwind.css       # Built CSS (generated)
│   │   └── dashboard.css      # Custom components
│   └── js/
│       ├── preferences.js     # Theme & language management
│       └── dashboard.js       # Dashboard utilities
├── templates/
│   ├── base_layout.ejs        # Base template (convert from .html)
│   ├── navigation.ejs         # Sidebar navigation
│   ├── dashboard_example.ejs  # Example dashboard
│   └── error.ejs              # Error page
└── locales/
    ├── en-US.json             # English translations
    └── pt-BR.json             # Portuguese translations
```

**Note**: EJS templates use `.ejs` extension. Convert HTML templates:
- Rename `.html` → `.ejs`
- Replace `{{ }}` with `<%= %>` (output)
- Replace `{% %}` with `<% %>` (logic)

---

## Template Conversion (Jinja2 → EJS)

### Jinja2 (Python):

```html
{% extends "base_layout.html" %}
{% block content %}
  <h1>{{ 'dashboard.title' | translate }}</h1>
  {% for service in services %}
    <div>{{ service.name }}</div>
  {% endfor %}
{% endblock %}
```

### EJS (Node.js):

```html
<%- include('base_layout') %>

<h1><%= translate('dashboard.title', language) %></h1>
<% for (const service of services) { %>
  <div><%= service.name %></div>
<% } %>
```

**Key Differences**:
- `{{ }}` → `<%= %>` (escaped output)
- `{{{ }}}` → `<%- %>` (unescaped output)
- `{% %}` → `<% %>` (logic)
- `{% include %}` → `<%- include() %>`
- Filters removed: `| translate` → function call `translate()`

---

## Authentication Flow

### 1. Session Validation

```javascript
async function validateSession(req) {
    const sessionId = req.cookies.session_id;

    if (!sessionId) {
        return null;
    }

    try {
        const response = await axios.get(
            `${MAIN_DASHBOARD_URL}/api/v1/authz/user-context`,
            {
                headers: {
                    Cookie: `session_id=${sessionId}`
                },
                timeout: 5000
            }
        );

        if (response.status === 200) {
            return response.data;
        } else {
            return null;
        }
    } catch (error) {
        console.error('Session validation error:', error.message);
        return null;
    }
}
```

### 2. Protected Routes

```javascript
app.get('/', requireAuth, async (req, res) => {
    // req.user contains: user_id, email, organization_id, is_admin
    res.render('dashboard_example', {
        user: req.user
    });
});
```

### 3. Permission Checking

```javascript
async function checkPermission(req, permissionKey) {
    const sessionId = req.cookies.session_id;

    if (!sessionId) {
        return false;
    }

    try {
        const response = await axios.post(
            `${MAIN_DASHBOARD_URL}/api/v1/authz/check`,
            {
                module_key: MODULE_KEY,
                permission_key: permissionKey
            },
            {
                headers: {
                    Cookie: `session_id=${sessionId}`
                },
                timeout: 5000
            }
        );

        if (response.status === 200) {
            return response.data.has_permission || false;
        } else {
            return false;
        }
    } catch (error) {
        console.error('Permission check error:', error.message);
        return false;
    }
}
```

**Usage in Routes**:

```javascript
app.get('/admin', requireAuth, async (req, res) => {
    // Check admin permission
    const hasAdmin = await checkPermission(req, 'admin');

    if (!hasAdmin) {
        return res.render('error', {
            error: 'Access denied'
        });
    }

    // Render admin page
    res.render('admin', { user: req.user });
});
```

---

## Theme & Language Management

### Theme Preference (Cookie-Based)

```javascript
// Get theme preference
const theme = req.cookies.preferred_theme || 'auto';  // light/dark/auto

// Update theme preference (API endpoint)
app.post('/api/preferences/theme', (req, res) => {
    const newTheme = req.body.theme || 'auto';

    res.cookie('preferred_theme', newTheme, {
        maxAge: 365 * 24 * 60 * 60 * 1000  // 1 year
    });

    res.json({ theme: newTheme });
});
```

**Frontend (JavaScript)**:

```javascript
// Cycle through themes
async function cycleTheme() {
    const themes = ['light', 'dark', 'auto'];
    const currentTheme = getCookie('preferred_theme') || 'auto';
    const nextTheme = themes[(themes.indexOf(currentTheme) + 1) % 3];

    // Update backend
    await fetch('/api/preferences/theme', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({theme: nextTheme})
    });

    // Apply theme
    applyTheme(nextTheme);
}
```

### Language Preference (Cookie-Based)

```javascript
// Get language preference
function getPreferredLanguage(req) {
    let preferredLanguage = req.cookies.preferred_language;

    if (!preferredLanguage) {
        const acceptLanguage = req.headers['accept-language'] || 'en-US';
        preferredLanguage = acceptLanguage.split(',')[0].trim();
    }

    // Normalize
    if (preferredLanguage.startsWith('pt')) {
        return 'pt-BR';
    }
    return 'en-US';
}

// Update language preference (API endpoint)
app.post('/api/preferences/language', (req, res) => {
    const newLanguage = req.body.language || 'en-US';

    res.cookie('preferred_language', newLanguage, {
        maxAge: 365 * 24 * 60 * 60 * 1000
    });

    res.json({ language: newLanguage });
});
```

---

## Translation System

### Server-Side Translation

```javascript
function translate(key, language, replacements = {}) {
    const translations = loadTranslations(language);
    const keys = key.split('.');
    let value = translations;

    try {
        for (const k of keys) {
            value = value[k];
        }

        // Replace {placeholders}
        for (const [placeholder, replacement] of Object.entries(replacements)) {
            value = value.replace(`{${placeholder}}`, replacement);
        }

        return value;
    } catch (error) {
        return key; // Return key if translation not found
    }
}
```

### Usage in Templates

```ejs
<!-- Simple translation -->
<h1><%= translate('dashboard.welcome', language) %></h1>

<!-- With placeholder -->
<p><%= translate('dashboard.greeting', language, {name: user.name}) %></p>
```

### Translation File Format

```json
{
  "dashboard": {
    "welcome": "Welcome to Your Dashboard",
    "greeting": "Hello, {name}!"
  }
}
```

---

## Tailwind CSS Build

### Development Mode (Auto-Rebuild)

```bash
npm run watch:css
```

**This watches for changes in**:
- `templates/**/*.ejs`
- `static/js/**/*.js`

**Note**: Update `tailwind.config.js` content paths:

```javascript
module.exports = {
  content: [
    "./templates/**/*.ejs",  // EJS templates
    "./static/js/**/*.js",
  ],
  // ...
}
```

### Production Build

```bash
npm run build:css
```

**Output**: `static/css/tailwind.css` (~36KB minified)

### Custom Colors

Edit `tailwind.config.js`:

```javascript
module.exports = {
  theme: {
    extend: {
      colors: {
        primary: {
          500: '#0ea5e9',  // Your brand color
          600: '#0284c7',
        },
      },
    },
  },
}
```

**Rebuild after changes**:

```bash
npm run build:css
```

---

## HTMX Integration

### Example: Dynamic Content Loading

```html
<!-- Template -->
<div
    hx-get="/api/services"
    hx-trigger="load"
    hx-swap="innerHTML"
    hx-indicator="#loading"
>
    <div id="loading" class="spinner"></div>
</div>
```

### Example: Form Submission

```html
<form
    hx-post="/api/services"
    hx-target="#result"
    hx-swap="innerHTML"
>
    <input type="text" name="name" required>
    <button type="submit" class="btn btn-primary">Create</button>
</form>
<div id="result"></div>
```

---

## Testing

### Health Check

```bash
curl http://localhost:8001/health
```

### Test Authentication

```bash
# 1. Get session_id from Main Dashboard (login first)
# 2. Test protected endpoint
curl -b "session_id=your-session-id" http://localhost:8001/
```

### Test Theme Preference

```bash
curl -X POST http://localhost:8001/api/preferences/theme \
  -H "Content-Type: application/json" \
  -d '{"theme": "dark"}'
```

---

## Deployment

### Docker Example

```dockerfile
FROM node:20-alpine

WORKDIR /app

# Copy dependencies
COPY package*.json ./
RUN npm install

# Copy application
COPY . .

# Build Tailwind CSS
RUN npm run build:css

# Expose port
EXPOSE 8001

# Run application
CMD ["npm", "start"]
```

### Environment Variables

Create `.env`:

```bash
MAIN_DASHBOARD_URL=https://dashboard.example.com
MODULE_KEY=your_module_key
SECRET_KEY=your-production-secret-key
PORT=8001
DEBUG=false
```

Install `dotenv`:

```bash
npm install dotenv
```

**Load in `app.js`**:

```javascript
require('dotenv').config();

const MAIN_DASHBOARD_URL = process.env.MAIN_DASHBOARD_URL;
const MODULE_KEY = process.env.MODULE_KEY;
const SECRET_KEY = process.env.SECRET_KEY;
const PORT = process.env.PORT || 8001;
const DEBUG = process.env.DEBUG === 'true';
```

---

## Troubleshooting

### Issue 1: Session Validation Fails

**Problem**: `validateSession()` returns null

**Solution**:
- Check `MAIN_DASHBOARD_URL` is correct
- Verify Main Dashboard is running
- Check `session_id` cookie is being passed
- Test dashboard endpoint: `curl http://localhost:8000/api/v1/authz/user-context`

### Issue 2: Styles Not Loading

**Problem**: Dark mode not working

**Solution**:
- Rebuild Tailwind CSS: `npm run build:css`
- Check `static/css/tailwind.css` exists
- Verify templates include CSS files
- Check browser console for 404 errors

### Issue 3: Translations Not Working

**Problem**: Seeing translation keys instead of text

**Solution**:
- Check `locales/` directory exists
- Verify JSON files are valid (use JSONLint)
- Check translation keys match (case-sensitive)
- Verify `translate()` function is working: `console.log(translate('dashboard.title', 'en-US'))`

### Issue 4: HTMX Not Working

**Problem**: Dynamic content not loading

**Solution**:
- Check HTMX is loaded: `<script src="https://unpkg.com/htmx.org@1.9.10"></script>`
- Verify API endpoints return HTML (not JSON)
- Check browser console for errors
- Test endpoints manually with curl

### Issue 5: Templates Not Rendering

**Problem**: EJS templates not found

**Solution**:
- Check `app.set('views', path.join(__dirname, 'templates'))`
- Verify template files have `.ejs` extension
- Check file names match (case-sensitive)
- Verify `express` and `ejs` are installed

---

## Additional Resources

- **Express Documentation**: https://expressjs.com
- **EJS Templates**: https://ejs.co
- **HTMX Documentation**: https://htmx.org/docs
- **Tailwind CSS**: https://tailwindcss.com/docs
- **Axios (HTTP Client)**: https://axios-http.com/docs/intro

---

**Last Updated**: 2025-10-30
