/**
 * External Module - Node.js Express Integration Example
 * Purpose: Complete working example of integrating the module_design system
 *
 * Features:
 * - Session-based authentication via Main Dashboard API
 * - Theme preference management (cookies)
 * - Language preference management (cookies)
 * - Server-side i18n with JSON translation files
 * - Dark mode support (Tailwind CSS)
 * - HTMX integration
 * - Protected routes with session validation
 *
 * Requirements:
 * - Node.js 20+
 * - Express 4.x
 * - EJS template engine
 *
 * Setup:
 * 1. Copy all module_design files to your project
 * 2. Install dependencies: npm install
 * 3. Create locales/ directory with en-US.json and pt-BR.json
 * 4. Update MAIN_DASHBOARD_URL with your dashboard URL
 * 5. Run: npm start
 */

const express = require('express');
const cookieParser = require('cookie-parser');
const session = require('express-session');
const axios = require('axios');
const path = require('path');
const fs = require('fs');

// ============================================================================
// CONFIGURATION
// ============================================================================

const MAIN_DASHBOARD_URL = process.env.MAIN_DASHBOARD_URL || "http://localhost:8000";
const MODULE_KEY = process.env.MODULE_KEY || "your_module_key";
const SECRET_KEY = process.env.SECRET_KEY || "your-secret-key-change-in-production";
const PORT = process.env.PORT || 8001;
const DEBUG = process.env.DEBUG === "true";

// ============================================================================
// APP INITIALIZATION
// ============================================================================

const app = express();

// Middleware
app.use(express.json());
app.use(express.urlencoded({ extended: true }));
app.use(cookieParser());
app.use(session({
    secret: SECRET_KEY,
    resave: false,
    saveUninitialized: false,
    cookie: {
        maxAge: 24 * 60 * 60 * 1000, // 24 hours
        httpOnly: true,
        secure: !DEBUG // Set to true in production (HTTPS)
    }
}));

// Static files (CSS, JS, images)
app.use('/static', express.static(path.join(__dirname, 'static')));

// Template engine (EJS)
app.set('view engine', 'ejs');
app.set('views', path.join(__dirname, 'templates'));

// ============================================================================
// I18N SYSTEM (Translation)
// ============================================================================

const translations = {};

/**
 * Load translation file for specified language
 */
function loadTranslations(language) {
    if (translations[language]) {
        return translations[language];
    }

    const localePath = path.join(__dirname, 'locales', `${language}.json`);
    const fallbackPath = path.join(__dirname, 'locales', 'en-US.json');

    try {
        if (fs.existsSync(localePath)) {
            translations[language] = JSON.parse(fs.readFileSync(localePath, 'utf8'));
        } else {
            translations[language] = JSON.parse(fs.readFileSync(fallbackPath, 'utf8'));
        }
    } catch (error) {
        console.error(`Failed to load translations for ${language}:`, error);
        translations[language] = {};
    }

    return translations[language];
}

/**
 * Translate a key to the target language
 *
 * @param {string} key - Dot-notation key (e.g., "dashboard.welcome")
 * @param {string} language - Language code (e.g., "en-US", "pt-BR")
 * @param {object} replacements - Placeholder replacements (e.g., {name: "John"})
 * @returns {string} Translated string with placeholders replaced
 */
function translate(key, language, replacements = {}) {
    const trans = loadTranslations(language);
    const keys = key.split('.');
    let value = trans;

    try {
        for (const k of keys) {
            value = value[k];
        }

        // Replace placeholders {name} with values
        for (const [placeholder, replacement] of Object.entries(replacements)) {
            value = value.replace(`{${placeholder}}`, replacement);
        }

        return value;
    } catch (error) {
        return key; // Return key if translation not found
    }
}

// Make translate function available in templates
app.locals.translate = translate;

// ============================================================================
// PREFERENCE MANAGEMENT (Theme & Language)
// ============================================================================

/**
 * Get user's preferred language from cookie or Accept-Language header
 */
function getPreferredLanguage(req) {
    // Priority: cookie > Accept-Language header > default
    let preferredLanguage = req.cookies.preferred_language;

    if (!preferredLanguage) {
        const acceptLanguage = req.headers['accept-language'] || 'en-US';
        preferredLanguage = acceptLanguage.split(',')[0].trim();
    }

    // Normalize to supported languages
    if (preferredLanguage.startsWith('pt')) {
        return 'pt-BR';
    }
    return 'en-US';
}

/**
 * Get user's preferred theme from cookie
 */
function getPreferredTheme(req) {
    return req.cookies.preferred_theme || 'auto';
}

// ============================================================================
// AUTHENTICATION MIDDLEWARE
// ============================================================================

/**
 * Validate session with Main Dashboard API
 *
 * @param {object} req - Express request object
 * @returns {Promise<object|null>} User context if valid, null otherwise
 */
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

/**
 * Middleware: Require valid authentication
 * Redirects to Main Dashboard login if not authenticated
 */
async function requireAuth(req, res, next) {
    const userContext = await validateSession(req);

    if (!userContext) {
        // Redirect to Main Dashboard login
        const redirectUri = encodeURIComponent(`${req.protocol}://${req.get('host')}${req.originalUrl}`);
        return res.redirect(`${MAIN_DASHBOARD_URL}/auth/login?redirect_uri=${redirectUri}`);
    }

    // Attach user context to request
    req.user = userContext;
    next();
}

// ============================================================================
// PERMISSION CHECK (Optional)
// ============================================================================

/**
 * Check if user has specific permission for this module
 *
 * @param {object} req - Express request object
 * @param {string} permissionKey - Permission to check (e.g., "view", "create", "admin")
 * @returns {Promise<boolean>} True if user has permission, false otherwise
 */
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

// ============================================================================
// ROUTES
// ============================================================================

/**
 * Dashboard home page
 */
app.get('/', requireAuth, async (req, res) => {
    const language = getPreferredLanguage(req);
    const theme = getPreferredTheme(req);

    // Example data
    const stats = {
        total_services: 42,
        active_users: 128,
        revenue: "24,500",
        pending_tasks: 7
    };

    const recent_services = [
        { id: 1, name: "Service A", is_active: true, type: "API" },
        { id: 2, name: "Service B", is_active: false, type: "Web" }
    ];

    const recent_activity = [
        { description: "User John created Service C", timestamp: "2 hours ago" },
        { description: "Service B was deactivated", timestamp: "5 hours ago" }
    ];

    res.render('dashboard_example', {
        user: req.user,
        language,
        theme,
        stats,
        recent_services,
        recent_activity
    });
});

/**
 * Services listing page
 */
app.get('/services', requireAuth, async (req, res) => {
    const language = getPreferredLanguage(req);
    const theme = getPreferredTheme(req);

    // Check permission
    const hasViewPermission = await checkPermission(req, 'view');

    if (!hasViewPermission) {
        return res.render('error', {
            error: translate('errors.no_permission', language),
            language,
            theme
        });
    }

    // Fetch services (example)
    const services = [
        { id: 1, name: "Service A", is_active: true, type: "API" },
        { id: 2, name: "Service B", is_active: false, type: "Web" }
    ];

    res.render('services', {
        user: req.user,
        services,
        language,
        theme
    });
});

// ============================================================================
// PREFERENCE API ENDPOINTS
// ============================================================================

/**
 * Update theme preference (cookie-based)
 */
app.post('/api/preferences/theme', (req, res) => {
    const newTheme = req.body.theme || 'auto';

    // Validate theme
    if (!['light', 'dark', 'auto'].includes(newTheme)) {
        return res.status(400).json({ error: 'Invalid theme' });
    }

    res.cookie('preferred_theme', newTheme, {
        maxAge: 365 * 24 * 60 * 60 * 1000, // 1 year
        httpOnly: false, // Allow JS access
        sameSite: 'lax'
    });

    res.json({ theme: newTheme });
});

/**
 * Update language preference (cookie-based)
 */
app.post('/api/preferences/language', (req, res) => {
    const newLanguage = req.body.language || 'en-US';

    // Validate language
    if (!['en-US', 'pt-BR'].includes(newLanguage)) {
        return res.status(400).json({ error: 'Invalid language' });
    }

    res.cookie('preferred_language', newLanguage, {
        maxAge: 365 * 24 * 60 * 60 * 1000, // 1 year
        httpOnly: false, // Allow JS access
        sameSite: 'lax'
    });

    res.json({ language: newLanguage });
});

// ============================================================================
// HEALTH CHECK
// ============================================================================

/**
 * Health check endpoint
 */
app.get('/health', (req, res) => {
    res.json({
        status: 'ok',
        module: MODULE_KEY
    });
});

// ============================================================================
// ERROR HANDLERS
// ============================================================================

/**
 * 404 Handler
 */
app.use((req, res) => {
    const language = getPreferredLanguage(req);
    const theme = getPreferredTheme(req);

    res.status(404).render('error', {
        error: translate('errors.not_found', language),
        language,
        theme
    });
});

/**
 * Error Handler
 */
app.use((err, req, res, next) => {
    console.error('Error:', err);

    const language = getPreferredLanguage(req);
    const theme = getPreferredTheme(req);

    res.status(500).render('error', {
        error: DEBUG ? err.message : translate('errors.internal_error', language),
        language,
        theme
    });
});

// ============================================================================
// START SERVER
// ============================================================================

app.listen(PORT, () => {
    console.log(`External module running on http://localhost:${PORT}`);
    console.log(`Main Dashboard URL: ${MAIN_DASHBOARD_URL}`);
    console.log(`Module Key: ${MODULE_KEY}`);
    console.log(`Debug Mode: ${DEBUG}`);
});
