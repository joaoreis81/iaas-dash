/**
 * User Preferences Management
 *
 * Handles browser-based detection and cookie storage for theme, language, and timezone preferences.
 * Used by both authenticated and unauthenticated pages.
 */

// ===========================
// Browser Detection Functions
// ===========================

/**
 * Detect browser's preferred language
 * @returns {string} Language code ('en-US' or 'pt-BR')
 */
function detectBrowserLanguage() {
    const supportedLanguages = ['en-US', 'pt-BR'];

    // Try navigator.language first
    let browserLang = navigator.language || navigator.userLanguage;

    // Check for exact match
    if (supportedLanguages.includes(browserLang)) {
        return browserLang;
    }

    // Check for partial match (e.g., 'pt' matches 'pt-BR')
    const langPrefix = browserLang.split('-')[0];
    for (const lang of supportedLanguages) {
        if (lang.startsWith(langPrefix)) {
            return lang;
        }
    }

    // Default to English
    return 'en-US';
}

/**
 * Detect browser's timezone
 * @returns {string} IANA timezone identifier (e.g., 'America/Sao_Paulo', 'UTC')
 */
function detectBrowserTimezone() {
    try {
        return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
    } catch (error) {
        console.error('Error detecting timezone:', error);
        return 'UTC';
    }
}

/**
 * Detect browser's theme preference (light/dark)
 * @returns {string} 'light', 'dark', or 'auto'
 */
function detectBrowserTheme() {
    // Always default to 'auto' mode which dynamically follows system preference
    // This allows the theme to automatically change when the user changes their OS theme
    return 'auto';
}

// ===========================
// Cookie Management Functions
// ===========================

/**
 * Set a preference cookie
 * @param {string} name - Cookie name
 * @param {string} value - Cookie value
 * @param {number} maxAge - Max age in seconds (default: 1 year)
 */
function setPreferenceCookie(name, value, maxAge = 31536000) {
    const cookieString = `${name}=${encodeURIComponent(value)}; max-age=${maxAge}; path=/; samesite=lax`;
    document.cookie = cookieString;
}

/**
 * Get a preference cookie value
 * @param {string} name - Cookie name
 * @returns {string|null} Cookie value or null if not found
 */
function getPreferenceCookie(name) {
    const cookies = document.cookie.split(';');
    for (let cookie of cookies) {
        const [cookieName, cookieValue] = cookie.trim().split('=');
        if (cookieName === name) {
            return decodeURIComponent(cookieValue);
        }
    }
    return null;
}

/**
 * Delete a preference cookie
 * @param {string} name - Cookie name
 */
function deletePreferenceCookie(name) {
    document.cookie = `${name}=; max-age=0; path=/; samesite=lax`;
}

// ===========================
// Theme Application Functions
// ===========================

/**
 * Apply theme to the document
 * @param {string} theme - 'light', 'dark', or 'auto'
 */
function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);

    if (theme === 'dark') {
        document.documentElement.classList.add('dark');
    } else if (theme === 'light') {
        document.documentElement.classList.remove('dark');
    } else {
        // Auto mode - check system preference
        if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
            document.documentElement.classList.add('dark');
        } else {
            document.documentElement.classList.remove('dark');
        }
    }
}

/**
 * Update theme icon display
 * @param {string} theme - 'light', 'dark', or 'auto'
 */
function updateThemeIcon(theme) {
    const lightIcon = document.getElementById('theme-icon-light');
    const darkIcon = document.getElementById('theme-icon-dark');
    const autoIcon = document.getElementById('theme-icon-auto');

    if (lightIcon && darkIcon && autoIcon) {
        lightIcon.classList.toggle('hidden', theme !== 'light');
        darkIcon.classList.toggle('hidden', theme !== 'dark');
        autoIcon.classList.toggle('hidden', theme !== 'auto');
    }
}

/**
 * Cycle through theme modes (for unauthenticated pages)
 */
function cycleTheme() {
    const themes = ['light', 'dark', 'auto'];
    const current = getPreferenceCookie('preferred_theme') || 'auto';
    const nextIndex = (themes.indexOf(current) + 1) % themes.length;
    const newTheme = themes[nextIndex];

    setPreferenceCookie('preferred_theme', newTheme);
    applyTheme(newTheme);
    updateThemeIcon(newTheme);
}

/**
 * Cycle through theme modes for authenticated users (updates database)
 */
async function cycleAuthenticatedTheme() {
    const themes = ['light', 'dark', 'auto'];
    const currentThemeAttr = document.documentElement.getAttribute('data-theme');
    const currentIndex = themes.indexOf(currentThemeAttr);
    const newTheme = themes[(currentIndex + 1) % themes.length];

    try {
        // Update database via API
        const response = await fetch('/change-theme', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({theme: newTheme})
        });

        if (response.ok) {
            applyTheme(newTheme);
            updateThemeIcon(newTheme);
        } else {
            console.error('Failed to update theme preference');
        }
    } catch (error) {
        console.error('Error updating theme:', error);
    }
}

// ===========================
// Language Management Functions
// ===========================

/**
 * Change language (for unauthenticated pages)
 * @param {string} lang - Language code ('en-US' or 'pt-BR')
 */
function changeLanguageUnauthenticated(lang) {
    const supportedLanguages = ['en-US', 'pt-BR'];
    if (!supportedLanguages.includes(lang)) {
        console.error('Unsupported language:', lang);
        return;
    }

    setPreferenceCookie('preferred_language', lang);
    location.reload();
}

/**
 * Change language for authenticated users (updates database)
 * @param {string} lang - Language code ('en-US' or 'pt-BR')
 */
async function changeLanguageAuthenticated(lang) {
    try {
        const response = await fetch('/change-language', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({language: lang})
        });

        if (response.ok) {
            setPreferenceCookie('preferred_language', lang);
            location.reload();
        } else {
            console.error('Failed to update language preference');
        }
    } catch (error) {
        console.error('Error updating language:', error);
    }
}

/**
 * Update language dropdown display
 * @param {string} lang - Current language code
 */
function updateLanguageDisplay(lang) {
    const currentLangDisplay = document.getElementById('current-lang');
    if (currentLangDisplay) {
        const languageNames = {
            'en-US': 'English',
            'pt-BR': 'Português'
        };
        currentLangDisplay.textContent = languageNames[lang] || 'English';
    }
}

/**
 * Toggle language dropdown menu
 */
function toggleLanguageDropdown() {
    const menu = document.getElementById('language-menu');
    if (menu) {
        menu.classList.toggle('hidden');
    }
}

// Close language dropdown when clicking outside
document.addEventListener('click', function(event) {
    const dropdown = document.getElementById('language-dropdown');
    const menu = document.getElementById('language-menu');

    if (dropdown && menu && !dropdown.contains(event.target)) {
        menu.classList.add('hidden');
    }
});

// ===========================
// Auto-Detection Function
// ===========================

/**
 * Automatically detect and set preferences from browser (if not already set)
 * This runs on page load for unauthenticated users
 */
function autoDetectPreferences() {
    // Only auto-detect if cookies don't exist (respect user choices)
    if (!getPreferenceCookie('preferred_language')) {
        const detectedLang = detectBrowserLanguage();
        setPreferenceCookie('preferred_language', detectedLang);
        console.log('Auto-detected language:', detectedLang);
    }

    if (!getPreferenceCookie('preferred_timezone')) {
        const detectedTz = detectBrowserTimezone();
        setPreferenceCookie('preferred_timezone', detectedTz);
        console.log('Auto-detected timezone:', detectedTz);
    }

    if (!getPreferenceCookie('preferred_theme')) {
        const detectedTheme = detectBrowserTheme();
        setPreferenceCookie('preferred_theme', detectedTheme);
        console.log('Auto-detected theme:', detectedTheme);
    }

    // Apply theme immediately
    const currentTheme = getPreferenceCookie('preferred_theme') || 'auto';
    applyTheme(currentTheme);
    updateThemeIcon(currentTheme);

    // Update language display
    const currentLang = getPreferenceCookie('preferred_language') || 'en-US';
    updateLanguageDisplay(currentLang);
}

/**
 * Initialize preferences for unauthenticated pages
 * Call this on DOMContentLoaded
 */
function initUnauthenticatedPreferences() {
    autoDetectPreferences();

    // Apply theme from cookie
    const theme = getPreferenceCookie('preferred_theme') || 'auto';
    applyTheme(theme);
    updateThemeIcon(theme);

    // Update language display
    const lang = getPreferenceCookie('preferred_language') || 'en-US';
    updateLanguageDisplay(lang);
}

/**
 * Initialize preferences for authenticated pages
 * Theme and language are already set by server, just add event listeners
 */
function initAuthenticatedPreferences() {
    const currentTheme = document.documentElement.getAttribute('data-theme') || 'auto';
    updateThemeIcon(currentTheme);
}

// ===========================
// Profile Page Auto-Detect
// ===========================

/**
 * Auto-detect and apply preferences (for profile page)
 */
async function autoDetectAndApply() {
    const detected = {
        language: detectBrowserLanguage(),
        timezone: detectBrowserTimezone(),
        theme: detectBrowserTheme()
    };

    try {
        const response = await fetch('/api/v1/users/preferences/auto-detect', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(detected)
        });

        if (response.ok) {
            location.reload();
        } else {
            console.error('Failed to apply auto-detected preferences');
        }
    } catch (error) {
        console.error('Error applying preferences:', error);
    }
}

/**
 * Display detected preferences on profile page
 */
function displayDetectedPreferences() {
    const detectedLang = document.getElementById('detected-language');
    const detectedTz = document.getElementById('detected-timezone');
    const detectedTheme = document.getElementById('detected-theme');

    if (detectedLang) detectedLang.textContent = detectBrowserLanguage();
    if (detectedTz) detectedTz.textContent = detectBrowserTimezone();
    if (detectedTheme) detectedTheme.textContent = detectBrowserTheme();
}

// ===========================
// Export Functions (for testing)
// ===========================

// Make functions available globally
window.PreferencesAPI = {
    // Detection
    detectBrowserLanguage,
    detectBrowserTimezone,
    detectBrowserTheme,

    // Cookie management
    setPreferenceCookie,
    getPreferenceCookie,
    deletePreferenceCookie,

    // Theme
    applyTheme,
    updateThemeIcon,
    cycleTheme,
    cycleAuthenticatedTheme,

    // Language
    changeLanguageUnauthenticated,
    changeLanguageAuthenticated,
    updateLanguageDisplay,
    toggleLanguageDropdown,

    // Auto-detection
    autoDetectPreferences,
    initUnauthenticatedPreferences,
    initAuthenticatedPreferences,

    // Profile page
    autoDetectAndApply,
    displayDetectedPreferences
};
