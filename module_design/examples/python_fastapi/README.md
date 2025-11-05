# Python FastAPI Integration Example

**Purpose**: Complete working example of integrating the module_design system with Python FastAPI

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

- **Python**: 3.11 or higher
- **Node.js**: 20+ (for Tailwind CSS build)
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
cp module_design/config/package.json your-project/
```

### Step 2: Install Python Dependencies

```bash
cd your-project
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Step 3: Install Node.js Dependencies & Build CSS

```bash
npm install
npm run build:css  # Builds Tailwind CSS
```

### Step 4: Configure Your Module

Edit `main.py`:

```python
# Update these constants
MAIN_DASHBOARD_URL = "http://localhost:8000"  # Your dashboard URL
MODULE_KEY = "your_module_key"  # Your module identifier
SECRET_KEY = "your-secret-key-change-in-production"  # Change in production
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
    "not_found": "Page not found"
  }
}
```

Create `locales/pt-BR.json` with Portuguese translations.

### Step 6: Run the Application

```bash
# Development mode (auto-reload)
uvicorn main:app --reload --port 8001

# Or using the script
python main.py
```

Visit: `http://localhost:8001`

---

## Project Structure

```
your-project/
├── main.py                    # FastAPI application
├── requirements.txt           # Python dependencies
├── package.json               # Node.js build scripts
├── tailwind.config.js         # Tailwind configuration
├── static/
│   ├── css/
│   │   ├── input.css          # Tailwind source
│   │   ├── tailwind.css       # Built CSS (generated)
│   │   └── dashboard.css      # Custom components
│   └── js/
│       ├── preferences.js     # Theme & language management
│       └── dashboard.js       # Dashboard utilities
├── templates/
│   ├── base_layout.html       # Base template
│   ├── navigation.html        # Sidebar navigation
│   ├── dashboard_example.html # Example dashboard
│   └── error.html             # Error page (create this)
└── locales/
    ├── en-US.json             # English translations
    └── pt-BR.json             # Portuguese translations
```

---

## Authentication Flow

### 1. Session Validation

```python
async def validate_session(request: Request) -> Optional[dict]:
    """Validate session with Main Dashboard API"""
    session_id = request.cookies.get("session_id")

    if not session_id:
        return None

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{MAIN_DASHBOARD_URL}/api/v1/authz/user-context",
            cookies={"session_id": session_id}
        )

        if response.status_code == 200:
            return response.json()
        else:
            return None
```

### 2. Protected Routes

```python
@app.get("/")
async def dashboard(
    request: Request,
    user: dict = Depends(require_auth)
):
    # user dict contains: user_id, email, organization_id, is_admin
    return templates.TemplateResponse("dashboard_example.html", {
        "request": request,
        "user": user
    })
```

### 3. Permission Checking

```python
async def check_permission(request: Request, permission_key: str) -> bool:
    """Check if user has specific permission for this module"""
    session_id = request.cookies.get("session_id")

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{MAIN_DASHBOARD_URL}/api/v1/authz/check",
            cookies={"session_id": session_id},
            json={
                "module_key": MODULE_KEY,
                "permission_key": permission_key
            }
        )

        if response.status_code == 200:
            result = response.json()
            return result.get("has_permission", False)
        else:
            return False
```

**Usage in Routes**:

```python
@app.get("/admin")
async def admin_page(request: Request, user: dict = Depends(require_auth)):
    # Check admin permission
    has_admin = await check_permission(request, "admin")

    if not has_admin:
        return templates.TemplateResponse("error.html", {
            "error": "Access denied"
        })

    # Render admin page
    return templates.TemplateResponse("admin.html", {"user": user})
```

---

## Theme & Language Management

### Theme Preference (Cookie-Based)

```python
# Get theme preference
theme = request.cookies.get("preferred_theme", "auto")  # light/dark/auto

# Update theme preference (API endpoint)
@app.post("/api/preferences/theme")
async def update_theme(request: Request):
    data = await request.json()
    new_theme = data.get("theme", "auto")

    response = JSONResponse({"theme": new_theme})
    response.set_cookie(
        key="preferred_theme",
        value=new_theme,
        max_age=31536000  # 1 year
    )

    return response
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

```python
# Get language preference
def get_preferred_language(request: Request) -> str:
    preferred_language = request.cookies.get("preferred_language")

    if not preferred_language:
        accept_language = request.headers.get("Accept-Language", "en-US")
        preferred_language = accept_language.split(",")[0].strip()

    # Normalize
    if preferred_language.startswith("pt"):
        return "pt-BR"
    return "en-US"

# Update language preference (API endpoint)
@app.post("/api/preferences/language")
async def update_language(request: Request):
    data = await request.json()
    new_language = data.get("language", "en-US")

    response = JSONResponse({"language": new_language})
    response.set_cookie(
        key="preferred_language",
        value=new_language,
        max_age=31536000
    )

    return response
```

---

## Translation System

### Server-Side Translation

```python
def translate(key: str, language: str, **replacements) -> str:
    """Translate a key with placeholder replacement"""
    translations = load_translations(language)
    keys = key.split(".")
    value = translations

    for k in keys:
        value = value[k]

    # Replace {placeholders}
    for placeholder, replacement in replacements.items():
        value = value.replace(f"{{{placeholder}}}", str(replacement))

    return value
```

### Jinja2 Filter

```python
# Register filter
templates.env.filters['translate'] = translate_filter

# Usage in templates
{{ 'dashboard.welcome' | translate }}
{{ 'dashboard.greeting' | translate(name=user.name) }}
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
- `templates/**/*.html`
- `static/js/**/*.js`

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
FROM python:3.11-slim

# Install Node.js (for Tailwind CSS build)
RUN apt-get update && apt-get install -y nodejs npm

WORKDIR /app

# Copy dependencies
COPY requirements.txt package.json ./
RUN pip install -r requirements.txt && npm install

# Copy application
COPY . .

# Build Tailwind CSS
RUN npm run build:css

# Run application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
```

### Environment Variables

Create `.env`:

```bash
MAIN_DASHBOARD_URL=https://dashboard.example.com
MODULE_KEY=your_module_key
SECRET_KEY=your-production-secret-key
DEBUG=false
```

**Load in `main.py`**:

```python
from dotenv import load_dotenv
import os

load_dotenv()

MAIN_DASHBOARD_URL = os.getenv("MAIN_DASHBOARD_URL")
MODULE_KEY = os.getenv("MODULE_KEY")
SECRET_KEY = os.getenv("SECRET_KEY")
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
```

---

## Troubleshooting

### Issue 1: Session Validation Fails

**Problem**: `validate_session()` returns None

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
- Verify `base_layout.html` includes CSS files
- Check browser console for 404 errors

### Issue 3: Translations Not Working

**Problem**: Seeing translation keys instead of text

**Solution**:
- Check `locales/` directory exists
- Verify JSON files are valid (use JSONLint)
- Check translation keys match (case-sensitive)
- Verify filter is registered: `templates.env.filters['translate']`

### Issue 4: HTMX Not Working

**Problem**: Dynamic content not loading

**Solution**:
- Check HTMX is loaded: `<script src="https://unpkg.com/htmx.org@1.9.10"></script>`
- Verify API endpoints return HTML (not JSON)
- Check browser console for errors
- Test endpoints manually with curl

---

## Additional Resources

- **FastAPI Documentation**: https://fastapi.tiangolo.com
- **HTMX Documentation**: https://htmx.org/docs
- **Tailwind CSS**: https://tailwindcss.com/docs
- **Jinja2 Templates**: https://jinja.palletsprojects.com

---

**Last Updated**: 2025-10-30
