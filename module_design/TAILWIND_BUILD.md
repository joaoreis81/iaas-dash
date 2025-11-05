# Tailwind CSS Build Process

**Purpose**: Guide for building and customizing Tailwind CSS for your external module

---

## Overview

This package uses **Tailwind CSS v3** with:
- **Dark mode** support (class-based strategy)
- **Production build** (PurgeCSS removes unused classes)
- **Custom primary color** palette
- **Minified output** (~36KB)

---

## Build System

### Files Involved

```
your-module/
├── app/static/css/
│   ├── input.css          # ← Source file (3 lines)
│   ├── tailwind.css       # ← Built output (36KB minified)
│   └── dashboard.css      # ← Custom components
├── tailwind.config.js     # ← Tailwind configuration
├── package.json           # ← Build scripts
└── node_modules/          # ← Dependencies (after npm install)
```

### Source File (input.css)

**app/static/css/input.css:**

```css
@tailwind base;
@tailwind components;
@tailwind utilities;
```

These three directives tell Tailwind to generate:
- **base**: Reset/normalize styles
- **components**: Reusable component classes
- **utilities**: Utility classes (bg-*, text-*, etc.)

### Configuration (tailwind.config.js)

**tailwind.config.js:**

```javascript
/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./app/templates/**/*.html",  // Scan templates for classes
    "./app/static/js/**/*.js",    // Scan JavaScript for classes
  ],
  darkMode: 'class',  // ← Use .dark class for dark mode
  theme: {
    extend: {
      colors: {
        primary: {
          50: '#f0f9ff',
          100: '#e0f2fe',
          200: '#bae6fd',
          300: '#7dd3fc',
          400: '#38bdf8',
          500: '#0ea5e9',  // ← Main primary color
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

**Key Configuration Options:**

- **content**: Paths to scan for class names (PurgeCSS)
- **darkMode**: `'class'` enables dark mode via `.dark` class on `<html>`
- **theme.extend.colors**: Custom color palette (primary)

### Build Scripts (package.json)

**package.json:**

```json
{
  "name": "your-module",
  "version": "1.0.0",
  "scripts": {
    "build:css": "tailwindcss -i ./app/static/css/input.css -o ./app/static/css/tailwind.css --minify",
    "watch:css": "tailwindcss -i ./app/static/css/input.css -o ./app/static/css/tailwind.css --watch"
  },
  "devDependencies": {
    "tailwindcss": "^3.4.18"
  }
}
```

---

## Installation

### Step 1: Copy Config Files

```bash
# Copy from module_design package
cp module_design/config/tailwind.config.js your-module/
cp module_design/config/package.json your-module/
```

### Step 2: Install Dependencies

```bash
cd your-module
npm install
```

**This installs:**
- `tailwindcss` CLI
- Dependencies (~15 MB)

---

## Building CSS

### Production Build

**Build once (for production):**

```bash
npm run build:css
```

**Output:**
- **app/static/css/tailwind.css** (~36KB minified)
- Only includes classes used in your templates
- Optimized for production

**When to rebuild:**
- After adding new HTML templates
- After changing Tailwind classes in templates
- Before deploying to production

### Development Mode (Watch)

**Auto-rebuild on file changes:**

```bash
npm run watch:css
```

**This watches:**
- `app/templates/**/*.html`
- `app/static/js/**/*.js`
- `app/static/css/input.css`

**When files change:**
- Tailwind automatically rebuilds CSS
- Refresh browser to see changes

**Tip**: Run in separate terminal window while developing

---

## Customization

### Adding a New Color

**tailwind.config.js:**

```javascript
module.exports = {
  theme: {
    extend: {
      colors: {
        primary: { /* existing */ },
        brand: {  // ← New color
          500: '#your-color',
          600: '#darker-shade',
        },
      },
    },
  },
}
```

**Usage:**

```html
<button class="bg-brand-500 hover:bg-brand-600 text-white">
  Custom Color
</button>
```

**Rebuild:**

```bash
npm run build:css
```

### Adding Custom Font

**tailwind.config.js:**

```javascript
module.exports = {
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['Fira Code', 'monospace'],
      },
    },
  },
}
```

**HTML:**

```html
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
```

### Adding Custom Spacing

**tailwind.config.js:**

```javascript
module.exports = {
  theme: {
    extend: {
      spacing: {
        '128': '32rem',
        '144': '36rem',
      },
    },
  },
}
```

**Usage:**

```html
<div class="w-128 h-144">
  Large element
</div>
```

---

## Dark Mode Implementation

### CSS Strategy

**Tailwind uses class-based dark mode:**

```javascript
// tailwind.config.js
module.exports = {
  darkMode: 'class',  // ← Class-based (not 'media')
}
```

**When `<html class="dark">`:**
- All `dark:` variants become active

**Example:**

```html
<!-- Light mode: white background -->
<!-- Dark mode: gray-900 background -->
<div class="bg-white dark:bg-gray-900">
  Content
</div>
```

### All Dark Mode Classes

**Background:**
```html
bg-white dark:bg-gray-900
bg-gray-50 dark:bg-gray-800
bg-gray-100 dark:bg-gray-700
```

**Text:**
```html
text-gray-900 dark:text-gray-100
text-gray-700 dark:text-gray-200
text-gray-600 dark:text-gray-400
```

**Border:**
```html
border-gray-200 dark:border-gray-700
border-gray-300 dark:border-gray-600
```

**Hover:**
```html
hover:bg-gray-100 dark:hover:bg-gray-800
```

---

## PurgeCSS (Automatic)

**What is PurgeCSS?**
- Scans your templates for class names
- Removes unused CSS from final build
- Reduces file size (from ~3MB to ~36KB)

**Content Paths (tailwind.config.js):**

```javascript
content: [
  "./app/templates/**/*.html",
  "./app/static/js/**/*.js",
]
```

**Important:**
- Always use full class names in templates
- Don't construct class names dynamically

**❌ Wrong (PurgeCSS can't detect):**

```html
<div class="text-{{ color }}-500">
```

**✅ Correct:**

```html
{% if color == 'red' %}
  <div class="text-red-500">
{% elif color == 'blue' %}
  <div class="text-blue-500">
{% endif %}
```

---

## Troubleshooting

### Issue 1: npm command not found

**Problem**: `npm: command not found`

**Solution**: Install Node.js

```bash
# Ubuntu/Debian
sudo apt install nodejs npm

# macOS
brew install node

# Windows
# Download from https://nodejs.org
```

### Issue 2: Styles not updating

**Problem**: Changed classes but styles don't update

**Solution**: Rebuild CSS

```bash
npm run build:css
```

**Or use watch mode:**

```bash
npm run watch:css
```

### Issue 3: Dark mode classes not working

**Problem**: `dark:bg-gray-900` doesn't work

**Solution**: Verify darkMode config

```javascript
// tailwind.config.js
module.exports = {
  darkMode: 'class',  // ← Must be 'class'
}
```

**Then rebuild:**

```bash
npm run build:css
```

### Issue 4: File size too large

**Problem**: tailwind.css is 3MB

**Solution**: Run production build with minify

```bash
npm run build:css  # Already includes --minify
```

**Verify content paths:**

```javascript
content: [
  "./app/templates/**/*.html",  // ← Correct paths
  "./app/static/js/**/*.js",
]
```

### Issue 5: Custom color not working

**Problem**: Added custom color but classes don't work

**Solution**: Rebuild after config change

```bash
# 1. Edit tailwind.config.js
# 2. Rebuild
npm run build:css
# 3. Refresh browser
```

---

## Production Deployment

### Dockerfile Example

```dockerfile
# Stage 1: Build CSS
FROM node:20-alpine AS css-builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm install
COPY tailwind.config.js ./
COPY app/static/css/input.css ./app/static/css/
COPY app/templates ./app/templates/
COPY app/static/js ./app/static/js/
RUN npm run build:css

# Stage 2: Python app
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY app ./app/
# Copy built CSS from Stage 1
COPY --from=css-builder /app/app/static/css/tailwind.css ./app/static/css/
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Build in CI/CD

**GitLab CI example:**

```yaml
stages:
  - build

build:
  stage: build
  image: node:20
  script:
    - npm install
    - npm run build:css
  artifacts:
    paths:
      - app/static/css/tailwind.css
```

---

## Advanced Configuration

### Adding Plugins

**Install plugin:**

```bash
npm install @tailwindcss/forms
```

**tailwind.config.js:**

```javascript
module.exports = {
  plugins: [
    require('@tailwindcss/forms'),
  ],
}
```

### Custom Components

**Add to input.css:**

```css
@tailwind base;
@tailwind components;

/* Custom component classes */
@layer components {
  .btn-primary {
    @apply bg-primary-600 hover:bg-primary-700 text-white px-4 py-2 rounded-lg;
  }

  .card {
    @apply bg-white dark:bg-gray-800 rounded-lg shadow p-6;
  }
}

@tailwind utilities;
```

**Usage:**

```html
<button class="btn-primary">Click Me</button>
<div class="card">Card content</div>
```

---

## Summary

**Tailwind Build Checklist:**

- ✅ Copy tailwind.config.js and package.json
- ✅ Install Node.js and npm
- ✅ Run `npm install`
- ✅ Build CSS: `npm run build:css`
- ✅ Use watch mode during development: `npm run watch:css`
- ✅ Configure darkMode: 'class'
- ✅ Set content paths for PurgeCSS
- ✅ Rebuild after config changes
- ✅ Include built CSS in deployment

**Build Time**: ~10 seconds
**Output Size**: ~36KB (minified)
**Rebuild Frequency**: After template/config changes

---

**Next Steps:**
- Read `COMPONENT_LIBRARY.md` for UI components
- Read `INTEGRATION_GUIDE.md` for implementation
- Customize colors/fonts in tailwind.config.js

**Last Updated**: 2025-10-30
