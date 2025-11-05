# Internationalization (i18n) System

**Purpose**: Complete guide to implementing multi-language support (English and Portuguese) in external modules

---

## Overview

The i18n system supports:
- **English (US)** - `en-US`
- **Português (BR)** - `pt-BR`

**Translation Format**: JSON files with dot notation keys

**Storage**: Cookie (`preferred_language`)

**Rendering**: Server-side translation (backend loads JSON and replaces keys)

---

## Architecture

### Cookie-Based Language Storage

**For External Modules:**
```javascript
// Cookie details
Name: preferred_language
Values: "en-US" | "pt-BR"
Max-Age: 31536000  // 1 year
Path: /
SameSite: Lax
```

**Why Cookie?**
- Persists across page reloads
- Automatically sent with requests
- Backend can read and load correct translation file
- No database needed for external modules

### Translation File Format

**JSON Structure (locales/en-US.json):**

```json
{
  "common": {
    "save": "Save",
    "cancel": "Cancel",
    "delete": "Delete",
    "edit": "Edit",
    "search": "Search",
    "loading": "Loading..."
  },
  "dashboard": {
    "title": "Dashboard",
    "welcome": "Welcome, {name}!",
    "overview": "Overview"
  },
  "your_module": {
    "title": "Your Module Title",
    "description": "Module description here",
    "action": "Do Something"
  }
}
```

**JSON Structure (locales/pt-BR.json):**

```json
{
  "common": {
    "save": "Salvar",
    "cancel": "Cancelar",
    "delete": "Excluir",
    "edit": "Editar",
    "search": "Pesquisar",
    "loading": "Carregando..."
  },
  "dashboard": {
    "title": "Painel",
    "welcome": "Bem-vindo(a), {name}!",
    "overview": "Visão Geral"
  },
  "your_module": {
    "title": "Título do Seu Módulo",
    "description": "Descrição do módulo aqui",
    "action": "Fazer Algo"
  }
}
```

### Key Format Rules

**1. Dot Notation:**
```json
{
  "section": {
    "subsection": {
      "key": "value"
    }
  }
}
```

**Access as:** `section.subsection.key` → `"value"`

**2. Placeholders:**
```json
{
  "greeting": "Hello, {name}!",
  "count": "You have {count} items"
}
```

**Replace at runtime:**
- `{name}` → User's name
- `{count}` → Actual count

**3. Organization:**
```json
{
  "common": {},      // Shared across all pages
  "dashboard": {},   // Dashboard-specific
  "users": {},       // User management
  "settings": {},    // Settings page
  "your_module": {}  // Your module-specific keys
}
```

---

## Implementation

### Step 1: Backend Translation Function

**Python/FastAPI:**

```python
import json
from pathlib import Path
from typing import Dict, Any

class I18nService:
    """Internationalization service"""

    def __init__(self, locales_dir: str = "locales"):
        self.locales_dir = Path(locales_dir)
        self._cache: Dict[str, Dict] = {}

    def load_translations(self, language: str) -> Dict[str, Any]:
        """Load translation file for given language"""
        if language in self._cache:
            return self._cache[language]

        file_path = self.locales_dir / f"{language}.json"

        if not file_path.exists():
            # Fallback to English
            file_path = self.locales_dir / "en-US.json"

        with open(file_path, "r", encoding="utf-8") as f:
            translations = json.load(f)

        self._cache[language] = translations
        return translations

    def translate(
        self,
        key: str,
        language: str,
        **replacements
    ) -> str:
        """
        Get translation by dot notation key
        Example: translate("dashboard.welcome", "en-US", name="John")
        """
        translations = self.load_translations(language)

        # Navigate through nested dict using dot notation
        keys = key.split(".")
        value = translations

        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                # Key not found, return key itself
                return key

        # Replace placeholders
        if isinstance(value, str):
            for placeholder, replacement in replacements.items():
                value = value.replace(f"{{{placeholder}}}", str(replacement))

        return value

# Create global instance
i18n = I18nService()

# Jinja2 filter
def translate_filter(key: str, **kwargs) -> str:
    """
    Jinja2 filter for translations
    Usage: {{ 'dashboard.title' | translate }}
    """
    from starlette.requests import Request
    from contextvars import ContextVar

    request_context: ContextVar[Request] = ContextVar('request')
    request = request_context.get()

    language = request.cookies.get("preferred_language", "en-US")
    return i18n.translate(key, language, **kwargs)

# Register filter in FastAPI app
from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory="templates")
templates.env.filters["translate"] = translate_filter

# Make request available in filter
from starlette.middleware.base import BaseHTTPMiddleware

class I18nMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        # Make request available to translate filter
        from contextvars import ContextVar
        request_context: ContextVar = ContextVar('request')
        request_context.set(request)

        response = await call_next(request)
        return response
```

**Node.js/Express:**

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
      // Fallback to English
      filePath = path.join(this.localesDir, 'en-US.json');
    }

    const content = fs.readFileSync(filePath, 'utf-8');
    const translations = JSON.parse(content);

    this.cache[language] = translations;
    return translations;
  }

  translate(key, language, replacements = {}) {
    const translations = this.loadTranslations(language);

    // Navigate through nested object using dot notation
    const keys = key.split('.');
    let value = translations;

    for (const k of keys) {
      if (value && typeof value === 'object' && k in value) {
        value = value[k];
      } else {
        // Key not found, return key itself
        return key;
      }
    }

    // Replace placeholders
    if (typeof value === 'string') {
      for (const [placeholder, replacement] of Object.entries(replacements)) {
        value = value.replace(`{${placeholder}}`, replacement);
      }
    }

    return value;
  }
}

// Create global instance
const i18n = new I18nService();

// Middleware to add translation function to templates
app.use((req, res, next) => {
  const language = req.cookies.preferred_language || 'en-US';

  // Add translation function to locals (available in all templates)
  res.locals.t = (key, replacements) => i18n.translate(key, language, replacements);
  res.locals.language = language;

  next();
});

module.exports = { i18n, I18nService };
```

### Step 2: Template Usage

**HTML Template (Jinja2 - Python/FastAPI):**

```html
<!DOCTYPE html>
<html lang="{{ request.cookies.get('preferred_language', 'en-US') }}">
<head>
    <meta charset="UTF-8">
    <title>{{ 'dashboard.title' | translate }}</title>
</head>
<body>
    <h1>{{ 'dashboard.welcome' | translate }}</h1>
    <p>{{ 'dashboard.overview' | translate }}</p>

    <!-- With placeholders -->
    <p>{{ 'dashboard.welcome' | translate(name=user.name) }}</p>

    <!-- Common keys -->
    <button>{{ 'common.save' | translate }}</button>
    <button>{{ 'common.cancel' | translate }}</button>

    <!-- Your module keys -->
    <h2>{{ 'your_module.title' | translate }}</h2>
    <p>{{ 'your_module.description' | translate }}</p>
</body>
</html>
```

**HTML Template (EJS - Node.js/Express):**

```html
<!DOCTYPE html>
<html lang="<%= language %>">
<head>
    <meta charset="UTF-8">
    <title><%= t('dashboard.title') %></title>
</head>
<body>
    <h1><%= t('dashboard.welcome') %></h1>
    <p><%= t('dashboard.overview') %></p>

    <!-- With placeholders -->
    <p><%= t('dashboard.welcome', { name: user.name }) %></p>

    <!-- Common keys -->
    <button><%= t('common.save') %></button>
    <button><%= t('common.cancel') %></button>

    <!-- Your module keys -->
    <h2><%= t('your_module.title') %></h2>
    <p><%= t('your_module.description') %></p>
</body>
</html>
```

### Step 3: Language Switcher UI

**HTML:**

```html
<!-- Language dropdown -->
<div class="relative" id="language-dropdown">
  <!-- Trigger button -->
  <button
    onclick="toggleLanguageDropdown()"
    class="flex items-center space-x-2 px-3 py-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800"
  >
    <!-- Globe icon -->
    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 5h12M9 3v2m1.048 9.5A18.022 18.022 0 016.412 9m6.088 9h7M11 21l5-10 5 10M12.751 5C11.783 10.77 8.07 15.61 3 18.129"/>
    </svg>

    <!-- Current language -->
    <span id="current-lang">English</span>

    <!-- Dropdown arrow -->
    <svg class="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
      <path fill-rule="evenodd" d="M5.293 7.293a1 1 0 011.414 0L10 10.586l3.293-3.293a1 1 0 111.414 1.414l-4 4a1 1 0 01-1.414 0l-4-4a1 1 0 010-1.414z" clip-rule="evenodd"/>
    </svg>
  </button>

  <!-- Dropdown menu -->
  <div
    id="language-menu"
    class="hidden absolute right-0 mt-2 w-48 rounded-lg shadow-lg bg-white dark:bg-gray-800 ring-1 ring-black ring-opacity-5 z-50"
  >
    <div class="py-1" role="menu">
      <!-- English option -->
      <button
        onclick="changeLanguage('en-US')"
        class="w-full text-left px-4 py-2 text-sm text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-700 flex items-center space-x-2"
      >
        <span>🇺🇸</span>
        <span>English (US)</span>
      </button>

      <!-- Portuguese option -->
      <button
        onclick="changeLanguage('pt-BR')"
        class="w-full text-left px-4 py-2 text-sm text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-700 flex items-center space-x-2"
      >
        <span>🇧🇷</span>
        <span>Português (BR)</span>
      </button>
    </div>
  </div>
</div>

<script>
function toggleLanguageDropdown() {
  const menu = document.getElementById('language-menu');
  menu.classList.toggle('hidden');
}

function changeLanguage(lang) {
  // Update cookie
  document.cookie = `preferred_language=${lang}; max-age=31536000; path=/; samesite=lax`;

  // Reload page to re-render with new language
  location.reload();
}

// Close dropdown when clicking outside
document.addEventListener('click', (event) => {
  const dropdown = document.getElementById('language-dropdown');
  const menu = document.getElementById('language-menu');

  if (dropdown && menu && !dropdown.contains(event.target)) {
    menu.classList.add('hidden');
  }
});

// Update current language display
document.addEventListener('DOMContentLoaded', () => {
  const languageNames = {
    'en-US': 'English',
    'pt-BR': 'Português'
  };

  const currentLang = getCookie('preferred_language') || 'en-US';
  document.getElementById('current-lang').textContent = languageNames[currentLang];
});

function getCookie(name) {
  const cookies = document.cookie.split(';');
  for (let cookie of cookies) {
    const [cookieName, cookieValue] = cookie.trim().split('=');
    if (cookieName === name) {
      return decodeURIComponent(cookieValue);
    }
  }
  return null;
}
</script>
```

**Using preferences.js (Recommended):**

```html
<div id="language-dropdown">
  <button onclick="window.PreferencesAPI.toggleLanguageDropdown()">
    <!-- ... button content ... -->
  </button>

  <div id="language-menu" class="hidden">
    <button onclick="window.PreferencesAPI.changeLanguageAuthenticated('en-US')">
      English (US)
    </button>
    <button onclick="window.PreferencesAPI.changeLanguageAuthenticated('pt-BR')">
      Português (BR)
    </button>
  </div>
</div>

<script src="/static/js/preferences.js"></script>
<script>
  document.addEventListener('DOMContentLoaded', () => {
    window.PreferencesAPI.initAuthenticatedPreferences();
  });
</script>
```

### Step 4: Add Your Module Translations

**Add to locales/en-US.json:**

```json
{
  "common": {
    // ... existing keys ...
  },
  "dashboard": {
    // ... existing keys ...
  },
  "your_module": {
    "title": "Your Module Title",
    "subtitle": "Manage your resources",
    "description": "This module helps you manage resources efficiently.",
    "actions": {
      "create": "Create New",
      "edit": "Edit",
      "delete": "Delete",
      "export": "Export Data"
    },
    "table": {
      "name": "Name",
      "status": "Status",
      "created": "Created",
      "actions": "Actions"
    },
    "messages": {
      "success_create": "Resource created successfully",
      "success_update": "Resource updated successfully",
      "success_delete": "Resource deleted successfully",
      "error_create": "Failed to create resource",
      "confirm_delete": "Are you sure you want to delete this resource?"
    }
  }
}
```

**Add to locales/pt-BR.json:**

```json
{
  "common": {
    // ... chaves existentes ...
  },
  "dashboard": {
    // ... chaves existentes ...
  },
  "your_module": {
    "title": "Título do Seu Módulo",
    "subtitle": "Gerencie seus recursos",
    "description": "Este módulo ajuda você a gerenciar recursos de forma eficiente.",
    "actions": {
      "create": "Criar Novo",
      "edit": "Editar",
      "delete": "Excluir",
      "export": "Exportar Dados"
    },
    "table": {
      "name": "Nome",
      "status": "Status",
      "created": "Criado",
      "actions": "Ações"
    },
    "messages": {
      "success_create": "Recurso criado com sucesso",
      "success_update": "Recurso atualizado com sucesso",
      "success_delete": "Recurso excluído com sucesso",
      "error_create": "Falha ao criar recurso",
      "confirm_delete": "Tem certeza de que deseja excluir este recurso?"
    }
  }
}
```

---

## Frontend JavaScript Translations

**For dynamic content (JavaScript-generated HTML):**

### Option 1: Load Translations into Global Object

**Backend passes translations to frontend:**

```html
<script>
  // Backend renders translations into JavaScript
  window.translations = {{ translations | tojson }};

  // Helper function
  function t(key, replacements = {}) {
    const keys = key.split('.');
    let value = window.translations;

    for (const k of keys) {
      if (value && typeof value === 'object') {
        value = value[k];
      } else {
        return key;
      }
    }

    // Replace placeholders
    if (typeof value === 'string') {
      for (const [placeholder, replacement] of Object.entries(replacements)) {
        value = value.replace(`{${placeholder}}`, replacement);
      }
    }

    return value;
  }

  // Usage
  document.getElementById('title').textContent = t('your_module.title');
  document.getElementById('description').textContent = t('your_module.description');
</script>
```

### Option 2: API Endpoint for Translations

**Create API endpoint:**

```python
@app.get("/api/v1/translations/{language}")
async def get_translations(language: str):
    """Get translations for a specific language"""
    return i18n.load_translations(language)
```

**Fetch in JavaScript:**

```javascript
let translations = {};

async function loadTranslations() {
  const language = getCookie('preferred_language') || 'en-US';
  const response = await fetch(`/api/v1/translations/${language}`);
  translations = await response.json();
}

function t(key, replacements = {}) {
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

// Load on page load
loadTranslations().then(() => {
  // Use translations
  document.getElementById('title').textContent = t('your_module.title');
});
```

---

## Testing i18n System

### Test Checklist

- [ ] **English Works**
  - Set language to en-US
  - Verify all text is in English
  - Verify placeholders are replaced correctly
  - Check all pages

- [ ] **Portuguese Works**
  - Set language to pt-BR
  - Verify all text is in Portuguese
  - Verify placeholders are replaced correctly
  - Check all pages

- [ ] **Language Switcher Works**
  - Click language dropdown
  - Select different language
  - Verify page reloads with new language
  - Verify cookie is set

- [ ] **Language Persists**
  - Set language to Portuguese
  - Close browser
  - Open browser and navigate to module
  - Verify language is still Portuguese

- [ ] **Missing Keys Handled**
  - Add a key that doesn't exist: `{{ 'nonexistent.key' | translate }}`
  - Verify it returns the key itself (not error)

- [ ] **Placeholders Work**
  - Use a key with placeholder: `{{ 'dashboard.welcome' | translate(name='John') }}`
  - Verify output: "Welcome, John!" or "Bem-vindo, John!"

- [ ] **All Components Translated**
  - Navigation
  - Page titles
  - Button labels
  - Table headers
  - Form labels
  - Error messages
  - Success messages

### Manual Testing

**Test script:**

```bash
# 1. Set language to English
curl -b "preferred_language=en-US" http://localhost:8000/dashboard

# 2. Set language to Portuguese
curl -b "preferred_language=pt-BR" http://localhost:8000/dashboard

# 3. Test missing language (should fallback to English)
curl -b "preferred_language=fr-FR" http://localhost:8000/dashboard
```

---

## Common Issues and Solutions

### Issue 1: Translations Not Loading

**Problem**: Page shows translation keys instead of values

**Solution**: Check translation file exists and is valid JSON

```bash
# Verify JSON is valid
cat locales/en-US.json | python -m json.tool

# Check file path
ls -la locales/
```

### Issue 2: Language Not Changing

**Problem**: Language switcher doesn't work

**Solution**: Verify cookie is set and page reloads

```javascript
// Add logging
function changeLanguage(lang) {
  console.log('Changing language to:', lang);
  document.cookie = `preferred_language=${lang}; max-age=31536000; path=/; samesite=lax`;
  console.log('Cookie set:', document.cookie);
  location.reload();
}
```

### Issue 3: Placeholders Not Replaced

**Problem**: Output shows `{name}` instead of actual name

**Solution**: Verify placeholder replacement code

```python
# Python
value = value.replace(f"{{{placeholder}}}", str(replacement))
#                     ^^^               ^^^
#                     Triple braces for literal {placeholder}

# JavaScript
value = value.replace(`{${placeholder}}`, replacement);
```

### Issue 4: Some Keys Work, Others Don't

**Problem**: Some translations work, others show keys

**Solution**: Check key structure matches in both language files

```bash
# Compare keys
python -c "
import json
en = json.load(open('locales/en-US.json'))
pt = json.load(open('locales/pt-BR.json'))

def get_keys(d, prefix=''):
    keys = []
    for k, v in d.items():
        if isinstance(v, dict):
            keys.extend(get_keys(v, prefix + k + '.'))
        else:
            keys.append(prefix + k)
    return keys

en_keys = set(get_keys(en))
pt_keys = set(get_keys(pt))

print('Keys in EN but not PT:', en_keys - pt_keys)
print('Keys in PT but not EN:', pt_keys - en_keys)
"
```

### Issue 5: Special Characters Broken

**Problem**: Accented characters (á, é, ã) display incorrectly

**Solution**: Ensure UTF-8 encoding everywhere

```python
# Python: Open files with UTF-8
with open(file_path, "r", encoding="utf-8") as f:
    translations = json.load(f)
```

```html
<!-- HTML: Set charset -->
<meta charset="UTF-8">
```

```python
# FastAPI: Set response charset
from fastapi.responses import HTMLResponse

@app.get("/", response_class=HTMLResponse)
async def home():
    # Charset UTF-8 is default in HTMLResponse
    return templates.TemplateResponse("home.html", {...})
```

---

## Best Practices

### 1. Key Naming Convention

**Use descriptive, hierarchical keys:**

```json
{
  "module_name": {
    "page_name": {
      "section_name": {
        "element_name": "Translation"
      }
    }
  }
}
```

**Example:**

```json
{
  "users": {
    "list": {
      "title": "User List",
      "table": {
        "name": "Name",
        "email": "Email"
      },
      "actions": {
        "create": "Create User",
        "edit": "Edit User"
      }
    }
  }
}
```

### 2. Reuse Common Keys

**Don't duplicate common translations:**

```json
// ❌ Wrong: Duplicate keys
{
  "users": {
    "save": "Save",
    "cancel": "Cancel"
  },
  "settings": {
    "save": "Save",
    "cancel": "Cancel"
  }
}

// ✅ Correct: Shared keys
{
  "common": {
    "save": "Save",
    "cancel": "Cancel"
  },
  "users": {},
  "settings": {}
}
```

### 3. Consistent Placeholder Names

**Use standard placeholder names:**

```json
{
  "greeting": "Hello, {name}!",
  "items_count": "You have {count} items",
  "date_format": "Created on {date}",
  "percentage": "{value}% complete"
}
```

**Common placeholders:**
- `{name}` - User names
- `{count}` - Counts/numbers
- `{date}` - Dates
- `{value}` - Generic values
- `{item}` - Item names

### 4. Context-Specific Translations

**Provide context for ambiguous words:**

```json
{
  "common": {
    "close_verb": "Close",      // Close (action)
    "close_adjective": "Close"  // Close (near)
  }
}
```

---

## Summary

**i18n System Checklist:**

- ✅ Cookie storage (`preferred_language`)
- ✅ Two languages (en-US, pt-BR)
- ✅ JSON translation files with dot notation
- ✅ Backend translation function
- ✅ Template integration (Jinja2/EJS)
- ✅ Language switcher UI
- ✅ Placeholder support
- ✅ UTF-8 encoding everywhere
- ✅ Fallback to English for missing keys
- ✅ Cookie persists for 1 year
- ✅ Page reload on language change

**Implementation Time**: ~45 minutes

**Files Needed**:
- `locales/en-US.json` (included in package)
- `locales/pt-BR.json` (included in package)
- `preferences.js` (included in package)
- Backend translation function (examples provided)

---

**Next Steps:**
- Read `TAILWIND_BUILD.md` for CSS build process
- Read `COMPONENT_LIBRARY.md` for UI components
- Add your module translations to JSON files
- Test with checklist above

**Last Updated**: 2025-10-30
