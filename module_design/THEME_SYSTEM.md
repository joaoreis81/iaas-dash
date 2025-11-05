# Theme System Implementation Guide

**Purpose**: Complete guide to implementing the light/dark/auto theme system in external modules

---

## Overview

The theme system provides three modes:
- **Light Mode** ☀️ - Bright interface with light backgrounds
- **Dark Mode** 🌙 - Dark interface optimized for low-light environments
- **Auto Mode** ◐ - Dynamically follows system/OS preference

---

## Architecture

### Storage: Cookie-Based

**For External Modules:**
```javascript
// Cookie details
Name: preferred_theme
Values: "light" | "dark" | "auto"
Max-Age: 31536000  // 1 year
Path: /
SameSite: Lax
```

**Why Cookie?**
- No database needed (external modules don't manage users)
- Persists across page reloads
- Automatically sent with requests
- Can be read by both backend and frontend

### CSS Strategy: Tailwind Dark Mode (Class-Based)

**tailwind.config.js:**
```javascript
module.exports = {
  darkMode: 'class',  // Use .dark class on html element
  // ...
}
```

**How it works:**
- When `<html class="dark">` → Dark mode styles apply
- When `<html>` (no dark class) → Light mode styles apply
- All dark mode styles use `dark:` prefix

**Example:**
```html
<!-- Light mode: white background -->
<!-- Dark mode: gray-900 background -->
<div class="bg-white dark:bg-gray-900">
  Content
</div>
```

---

## Implementation Steps

### Step 1: Theme Initialization (Critical)

**Problem**: Flash of Unstyled Content (FOUC)

Users see a flash of light theme before dark mode applies if theme is set after page renders.

**Solution**: Apply theme BEFORE body renders

**HTML Template:**

```html
<!DOCTYPE html>
<html lang="en" data-theme="{{ theme }}">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Your Module</title>

    <!-- Load CSS -->
    <link rel="stylesheet" href="/static/css/tailwind.css">
    <link rel="stylesheet" href="/static/css/dashboard.css">

    <!-- ⚠️ CRITICAL: Theme initialization BEFORE body -->
    <script>
        // Get theme from data-theme attribute (set by server)
        const theme = document.documentElement.getAttribute('data-theme') || 'auto';

        // Apply .dark class immediately
        if (theme === 'dark') {
            document.documentElement.classList.add('dark');
        } else if (theme === 'auto') {
            // Check system preference
            if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
                document.documentElement.classList.add('dark');
            }
        }
        // Light mode: do nothing (no .dark class needed)
    </script>
</head>
<body class="bg-gray-50 dark:bg-gray-900 text-gray-900 dark:text-gray-100">
    <!-- Page content renders with correct theme -->

    <!-- Load JavaScript at end of body -->
    <script src="/static/js/preferences.js"></script>
    <script src="/static/js/dashboard.js"></script>
</body>
</html>
```

**Backend (Python/FastAPI):**

```python
from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory="templates")

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    # Read theme from cookie
    theme = request.cookies.get("preferred_theme", "auto")

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "theme": theme  # Pass to template
    })
```

**Backend (Node.js/Express):**

```javascript
app.get('/dashboard', (req, res) => {
  const theme = req.cookies.preferred_theme || 'auto';

  res.render('dashboard', { theme });
});
```

### Step 2: Theme Toggle Button

**HTML:**

```html
<!-- Theme toggle button -->
<button
  onclick="cycleTheme()"
  class="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800"
  title="Toggle theme"
>
  <!-- Light mode icon -->
  <svg id="theme-icon-light" class="w-6 h-6 hidden" fill="currentColor" viewBox="0 0 20 20">
    <path d="M10 2a1 1 0 011 1v1a1 1 0 11-2 0V3a1 1 0 011-1zm4 8a4 4 0 11-8 0 4 4 0 018 0zm-.464 4.95l.707.707a1 1 0 001.414-1.414l-.707-.707a1 1 0 00-1.414 1.414zm2.12-10.607a1 1 0 010 1.414l-.706.707a1 1 0 11-1.414-1.414l.707-.707a1 1 0 011.414 0zM17 11a1 1 0 100-2h-1a1 1 0 100 2h1zm-7 4a1 1 0 011 1v1a1 1 0 11-2 0v-1a1 1 0 011-1zM5.05 6.464A1 1 0 106.465 5.05l-.708-.707a1 1 0 00-1.414 1.414l.707.707zm1.414 8.486l-.707.707a1 1 0 01-1.414-1.414l.707-.707a1 1 0 011.414 1.414zM4 11a1 1 0 100-2H3a1 1 0 000 2h1z"/>
  </svg>

  <!-- Dark mode icon -->
  <svg id="theme-icon-dark" class="w-6 h-6 hidden" fill="currentColor" viewBox="0 0 20 20">
    <path d="M17.293 13.293A8 8 0 016.707 2.707a8.001 8.001 0 1010.586 10.586z"/>
  </svg>

  <!-- Auto mode icon -->
  <svg id="theme-icon-auto" class="w-6 h-6 hidden" fill="currentColor" viewBox="0 0 20 20">
    <path d="M10 2a1 1 0 011 1v1a1 1 0 11-2 0V3a1 1 0 011-1zm4 8a4 4 0 11-8 0 4 4 0 018 0zm-.464 4.95l.707.707a1 1 0 001.414-1.414l-.707-.707a1 1 0 00-1.414 1.414zm2.12-10.607a1 1 0 010 1.414l-.706.707a1 1 0 11-1.414-1.414l.707-.707a1 1 0 011.414 0zM17 11a1 1 0 100-2h-1a1 1 0 100 2h1zm-7 4a1 1 0 011 1v1a1 1 0 11-2 0v-1a1 1 0 011-1zM5.05 6.464A1 1 0 106.465 5.05l-.708-.707a1 1 0 00-1.414 1.414l.707.707zm1.414 8.486l-.707.707a1 1 0 01-1.414-1.414l.707-.707a1 1 0 011.414 1.414zM4 11a1 1 0 100-2H3a1 1 0 000 2h1z"/>
    <path d="M17.293 13.293A8 8 0 016.707 2.707a8.001 8.001 0 1010.586 10.586z" opacity="0.5"/>
  </svg>
</button>

<script>
// Initialize theme icons on page load
document.addEventListener('DOMContentLoaded', () => {
  const theme = document.documentElement.getAttribute('data-theme') || 'auto';
  updateThemeIcon(theme);
});

function cycleTheme() {
  const themes = ['light', 'dark', 'auto'];
  const current = document.documentElement.getAttribute('data-theme') || 'auto';
  const nextIndex = (themes.indexOf(current) + 1) % themes.length;
  const newTheme = themes[nextIndex];

  // Update cookie
  document.cookie = `preferred_theme=${newTheme}; max-age=31536000; path=/; samesite=lax`;

  // Apply theme
  document.documentElement.setAttribute('data-theme', newTheme);
  applyTheme(newTheme);
  updateThemeIcon(newTheme);
}

function applyTheme(theme) {
  if (theme === 'dark') {
    document.documentElement.classList.add('dark');
  } else if (theme === 'light') {
    document.documentElement.classList.remove('dark');
  } else {
    // Auto mode
    if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  }
}

function updateThemeIcon(theme) {
  document.getElementById('theme-icon-light').classList.toggle('hidden', theme !== 'light');
  document.getElementById('theme-icon-dark').classList.toggle('hidden', theme !== 'dark');
  document.getElementById('theme-icon-auto').classList.toggle('hidden', theme !== 'auto');
}
</script>
```

**Using preferences.js (Recommended):**

```html
<button onclick="window.PreferencesAPI.cycleTheme()">
  <svg id="theme-icon-light" class="w-6 h-6 hidden"><!-- ... --></svg>
  <svg id="theme-icon-dark" class="w-6 h-6 hidden"><!-- ... --></svg>
  <svg id="theme-icon-auto" class="w-6 h-6 hidden"><!-- ... --></svg>
</button>

<script src="/static/js/preferences.js"></script>
<script>
  // Initialize on page load
  document.addEventListener('DOMContentLoaded', () => {
    window.PreferencesAPI.initAuthenticatedPreferences();
  });
</script>
```

### Step 3: Auto Mode System Preference Listener

**Listen for OS theme changes:**

```javascript
// Listen for system theme changes (for auto mode)
if (window.matchMedia) {
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {
    const theme = document.documentElement.getAttribute('data-theme');

    // Only apply if user is in auto mode
    if (theme === 'auto') {
      if (e.matches) {
        // System switched to dark mode
        document.documentElement.classList.add('dark');
      } else {
        // System switched to light mode
        document.documentElement.classList.remove('dark');
      }
    }
  });
}
```

**Why This Matters:**

Users in auto mode will see the theme automatically change when they switch their OS theme (e.g., macOS dark mode, Windows dark mode) without needing to refresh the page.

---

## CSS Implementation

### Tailwind Dark Mode Classes

**Basic Pattern:**

```html
<!-- Background -->
<div class="bg-white dark:bg-gray-900">

  <!-- Text -->
  <h1 class="text-gray-900 dark:text-gray-100">
    Heading
  </h1>

  <!-- Border -->
  <div class="border-gray-200 dark:border-gray-700">
    Content
  </div>
</div>
```

### Color Palette

**Light Mode:**
- Background: `white`, `gray-50`, `gray-100`
- Text: `gray-900`, `gray-700`, `gray-600`
- Border: `gray-200`, `gray-300`

**Dark Mode:**
- Background: `gray-900`, `gray-800`, `gray-700`
- Text: `gray-100`, `gray-200`, `gray-300`
- Border: `gray-700`, `gray-600`

### Common Components

**Card:**

```html
<div class="bg-white dark:bg-gray-800 rounded-lg shadow dark:shadow-gray-700/50 p-6">
  <h2 class="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
    Card Title
  </h2>
  <p class="text-gray-600 dark:text-gray-400">
    Card description text
  </p>
</div>
```

**Button (Primary):**

```html
<button class="bg-primary-600 hover:bg-primary-700 dark:bg-primary-500 dark:hover:bg-primary-600 text-white px-4 py-2 rounded-lg">
  Click Me
</button>
```

**Button (Secondary):**

```html
<button class="bg-gray-200 hover:bg-gray-300 dark:bg-gray-700 dark:hover:bg-gray-600 text-gray-900 dark:text-gray-100 px-4 py-2 rounded-lg">
  Secondary
</button>
```

**Input:**

```html
<input
  type="text"
  class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 focus:border-primary-500 focus:ring-2 focus:ring-primary-500/20"
  placeholder="Enter text"
/>
```

**Table:**

```html
<table class="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
  <thead class="bg-gray-50 dark:bg-gray-800">
    <tr>
      <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
        Name
      </th>
    </tr>
  </thead>
  <tbody class="bg-white dark:bg-gray-900 divide-y divide-gray-200 dark:divide-gray-800">
    <tr class="hover:bg-gray-50 dark:hover:bg-gray-800">
      <td class="px-6 py-4 text-sm text-gray-900 dark:text-gray-100">
        Data
      </td>
    </tr>
  </tbody>
</table>
```

**Badge:**

```html
<!-- Success badge -->
<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-400">
  Active
</span>

<!-- Warning badge -->
<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-yellow-100 dark:bg-yellow-900/30 text-yellow-800 dark:text-yellow-400">
  Pending
</span>

<!-- Danger badge -->
<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-red-100 dark:bg-red-900/30 text-red-800 dark:text-red-400">
  Error
</span>
```

### Custom CSS Variables

**dashboard.css includes custom variables:**

```css
/* Dark mode variables */
.dark {
  --bg-primary: #111827;    /* gray-900 */
  --bg-secondary: #1f2937;  /* gray-800 */
  --bg-tertiary: #374151;   /* gray-700 */
  --text-primary: #f9fafb;  /* gray-50 */
  --text-secondary: #d1d5db;/* gray-300 */
  --text-muted: #9ca3af;    /* gray-400 */
  --border-color: #374151;  /* gray-700 */
  --hover-bg: #374151;      /* gray-700 */
}

/* Light mode variables */
.light {
  --bg-primary: #ffffff;
  --bg-secondary: #f9fafb;  /* gray-50 */
  --bg-tertiary: #f3f4f6;   /* gray-100 */
  --text-primary: #111827;  /* gray-900 */
  --text-secondary: #374151;/* gray-700 */
  --text-muted: #6b7280;    /* gray-500 */
  --border-color: #e5e7eb;  /* gray-200 */
  --hover-bg: #f3f4f6;      /* gray-100 */
}

/* Usage */
.custom-element {
  background-color: var(--bg-primary);
  color: var(--text-primary);
  border-color: var(--border-color);
}
```

---

## Testing Theme System

### Test Checklist

- [ ] **Light Mode Works**
  - Set theme to light
  - Verify all text is readable
  - Verify all backgrounds are correct
  - Verify borders are visible

- [ ] **Dark Mode Works**
  - Set theme to dark
  - Verify all text is readable (good contrast)
  - Verify all backgrounds are dark
  - Verify borders are visible
  - Check badge colors (should have good contrast)

- [ ] **Auto Mode Works**
  - Set theme to auto
  - Change OS theme to dark → verify dashboard goes dark
  - Change OS theme to light → verify dashboard goes light
  - Verify listener works without page reload

- [ ] **Theme Toggle Works**
  - Click theme button
  - Verify it cycles: light → dark → auto → light
  - Verify icon updates correctly
  - Verify cookie is set
  - Verify no page reload needed

- [ ] **No Flash of Unstyled Content (FOUC)**
  - Set theme to dark
  - Hard refresh page (Ctrl+F5)
  - Verify page loads in dark mode immediately
  - Verify no flash of light theme

- [ ] **Theme Persists**
  - Set theme to dark
  - Close browser
  - Open browser and navigate to module
  - Verify theme is still dark

- [ ] **Cookie Works Across Pages**
  - Set theme on page A
  - Navigate to page B
  - Verify theme is consistent

### Manual Testing

**Test Dark Mode Contrast:**

```html
<!-- Add this to your page temporarily -->
<div class="p-4 space-y-4">
  <div class="bg-white dark:bg-gray-900 p-4 rounded">
    <p class="text-gray-900 dark:text-gray-100">Primary text</p>
    <p class="text-gray-600 dark:text-gray-400">Secondary text</p>
    <p class="text-gray-500 dark:text-gray-500">Muted text</p>
  </div>

  <button class="bg-primary-600 dark:bg-primary-500 text-white px-4 py-2 rounded">
    Button
  </button>

  <span class="bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-400 px-2 py-1 rounded">
    Badge
  </span>
</div>
```

**Check Each Component:**
1. Navigate to each page
2. Toggle theme to dark
3. Verify all text is readable
4. Verify all interactive elements are visible

---

## Common Issues and Solutions

### Issue 1: Flash of Light Theme on Load

**Problem**: Page loads in light mode, then switches to dark mode

**Solution**: Ensure theme init script runs BEFORE body

```html
<head>
  <link rel="stylesheet" href="/static/css/tailwind.css">

  <!-- THIS SCRIPT MUST BE IN HEAD, BEFORE BODY -->
  <script>
    const theme = document.documentElement.getAttribute('data-theme') || 'auto';
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
    } else if (theme === 'auto' && window.matchMedia('(prefers-color-scheme: dark)').matches) {
      document.documentElement.classList.add('dark');
    }
  </script>
</head>
```

### Issue 2: Theme Not Persisting

**Problem**: Theme resets to default on page reload

**Solution**: Verify cookie is set correctly

```javascript
// Check cookie in browser console
document.cookie.split(';').find(c => c.trim().startsWith('preferred_theme='))

// Should return: "preferred_theme=dark" (or light/auto)

// Set cookie correctly
document.cookie = `preferred_theme=dark; max-age=31536000; path=/; samesite=lax`;
```

### Issue 3: Auto Mode Not Working

**Problem**: Auto mode doesn't follow system preference

**Solution**: Check browser support and event listener

```javascript
// Test system preference detection
if (window.matchMedia) {
  const isDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  console.log('System prefers dark mode:', isDark);
} else {
  console.error('matchMedia not supported');
}

// Test event listener
window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {
  console.log('System theme changed to:', e.matches ? 'dark' : 'light');
});
```

### Issue 4: Some Elements Not Switching

**Problem**: Some components don't change color in dark mode

**Solution**: Add dark: variants to all elements

```html
<!-- ❌ Wrong: No dark mode variant -->
<div class="bg-white text-gray-900">
  Content
</div>

<!-- ✅ Correct: Has dark mode variant -->
<div class="bg-white dark:bg-gray-900 text-gray-900 dark:text-gray-100">
  Content
</div>
```

### Issue 5: Poor Contrast in Dark Mode

**Problem**: Text is hard to read in dark mode

**Solution**: Use proper dark mode color palette

```html
<!-- ❌ Wrong: Poor contrast -->
<div class="bg-gray-900 dark:bg-gray-900">
  <p class="text-gray-800 dark:text-gray-800">Hard to read</p>
</div>

<!-- ✅ Correct: Good contrast -->
<div class="bg-white dark:bg-gray-900">
  <p class="text-gray-900 dark:text-gray-100">Easy to read</p>
</div>
```

**Color Contrast Guidelines:**
- Background-to-text contrast ratio should be at least 4.5:1 (WCAG AA)
- Use lighter text on dark backgrounds (gray-100, gray-200)
- Use darker text on light backgrounds (gray-900, gray-800)

---

## Advanced: Custom Theme Colors

**Add a custom theme color:**

```javascript
// tailwind.config.js
module.exports = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#f0f9ff',
          100: '#e0f2fe',
          // ... more shades
          900: '#0c4a6e',
          // Dark mode variant
          950: '#082f49',
        }
      }
    }
  }
}
```

**Use in HTML:**

```html
<button class="bg-brand-600 dark:bg-brand-700 text-white">
  Custom Color
</button>
```

---

## Summary

**Theme System Checklist:**

- ✅ Cookie storage (`preferred_theme`)
- ✅ Three modes (light/dark/auto)
- ✅ Theme init script in `<head>` (prevent FOUC)
- ✅ Tailwind `darkMode: 'class'` strategy
- ✅ All components have `dark:` variants
- ✅ Auto mode listens to system preference changes
- ✅ Theme toggle button with icon updates
- ✅ Good color contrast in both modes
- ✅ Cookie persists for 1 year

**Implementation Time**: ~30 minutes

**Files Needed**:
- `preferences.js` (included in package)
- `tailwind.css` (with dark mode classes)
- `dashboard.css` (custom dark mode variables)

---

**Next Steps:**
- Read `I18N_SYSTEM.md` for language implementation
- Read `COMPONENT_LIBRARY.md` for UI component reference
- Test theme system with checklist above

**Last Updated**: 2025-10-30
