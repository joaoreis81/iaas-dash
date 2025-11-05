/**
 * Admin Dashboard JavaScript
 * Enhanced functionality and interactions
 */

// Global dashboard object
window.AdminDashboard = {
    // Configuration
    config: {
        refreshInterval: 30000, // 30 seconds
        animationDuration: 300,
        debounceDelay: 500
    },
    
    // State management
    state: {
        currentLanguage: 'en',
        currentOrganization: null,
        currentUser: null,
        sidebarCollapsed: false
    },
    
    // Initialize dashboard
    init() {
        this.setupEventListeners();
        this.setupHTMXConfig();
        this.setupNotifications();
        this.setupKeyboardShortcuts();
        this.loadUserPreferences();
        console.log('Admin Dashboard initialized');
    },
    
    // Setup event listeners
    setupEventListeners() {
        // Sidebar toggle
        document.addEventListener('click', (e) => {
            if (e.target.matches('[data-sidebar-toggle]')) {
                this.toggleSidebar();
            }
        });
        
        // Language switcher
        document.addEventListener('click', (e) => {
            if (e.target.matches('[data-lang]')) {
                e.preventDefault();
                this.switchLanguage(e.target.dataset.lang);
            }
        });
        
        // Theme switcher
        document.addEventListener('click', (e) => {
            if (e.target.matches('[data-theme]')) {
                e.preventDefault();
                this.switchTheme(e.target.dataset.theme);
            }
        });
        
        // Auto-save forms
        document.addEventListener('input', this.debounce((e) => {
            if (e.target.matches('[data-autosave]')) {
                this.autoSaveForm(e.target.form);
            }
        }, this.config.debounceDelay));
        
        // Confirm dangerous actions
        document.addEventListener('click', (e) => {
            if (e.target.matches('[data-confirm]')) {
                if (!confirm(e.target.dataset.confirm)) {
                    e.preventDefault();
                    e.stopPropagation();
                }
            }
        });
    },
    
    // Setup HTMX configuration
    setupHTMXConfig() {
        // Global HTMX configuration
        htmx.config.globalViewTransitions = true;
        htmx.config.defaultSwapStyle = 'outerHTML';
        htmx.config.scrollBehavior = 'smooth';
        
        
        // Loading indicators
        document.addEventListener('htmx:beforeRequest', (e) => {
            this.showLoadingIndicator(e.target);
        });
        
        document.addEventListener('htmx:afterRequest', (e) => {
            this.hideLoadingIndicator(e.target);
            
            // Handle errors
            if (e.detail.xhr.status >= 400) {
                this.handleHTMXError(e);
            }
        });
        
        // Success notifications
        document.addEventListener('htmx:afterSwap', (e) => {
            // Check for success messages in response
            const successMsg = e.detail.xhr.getResponseHeader('X-Success-Message');
            if (successMsg) {
                this.showNotification(successMsg, 'success');
            }
        });
    },
    
    // Setup notifications system
    setupNotifications() {
        // Create notification container if it doesn't exist
        if (!document.getElementById('notification-container')) {
            const container = document.createElement('div');
            container.id = 'notification-container';
            container.className = 'fixed top-4 right-4 z-50 space-y-2';
            document.body.appendChild(container);
        }
    },
    
    // Setup keyboard shortcuts
    setupKeyboardShortcuts() {
        document.addEventListener('keydown', (e) => {
            // Ctrl/Cmd + K for search
            if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
                e.preventDefault();
                this.focusSearch();
            }
            
            // Escape to close modals
            if (e.key === 'Escape') {
                this.closeModals();
            }
            
            // Ctrl/Cmd + S to save forms
            if ((e.ctrlKey || e.metaKey) && e.key === 's') {
                const activeForm = document.querySelector('form:focus-within');
                if (activeForm) {
                    e.preventDefault();
                    this.submitForm(activeForm);
                }
            }
        });
    },
    
    // Load user preferences
    loadUserPreferences() {
        const prefs = localStorage.getItem('dashboard-preferences');
        if (prefs) {
            try {
                const preferences = JSON.parse(prefs);
                this.state = { ...this.state, ...preferences };
                this.applyPreferences();
            } catch (e) {
                console.warn('Failed to load user preferences:', e);
            }
        }
    },
    
    // Save user preferences
    saveUserPreferences() {
        localStorage.setItem('dashboard-preferences', JSON.stringify(this.state));
    },
    
    // Apply user preferences
    applyPreferences() {
        if (this.state.sidebarCollapsed) {
            this.collapseSidebar();
        }
    },
    
    // Toggle sidebar
    toggleSidebar() {
        this.state.sidebarCollapsed = !this.state.sidebarCollapsed;
        this.saveUserPreferences();
        
        const sidebar = document.querySelector('[data-sidebar]');
        if (sidebar) {
            sidebar.classList.toggle('collapsed', this.state.sidebarCollapsed);
        }
    },
    
    // Collapse sidebar
    collapseSidebar() {
        this.state.sidebarCollapsed = true;
        const sidebar = document.querySelector('[data-sidebar]');
        if (sidebar) {
            sidebar.classList.add('collapsed');
        }
    },
    
    // Switch language
    switchLanguage(lang) {
        this.state.currentLanguage = lang;
        this.saveUserPreferences();
        
        // Reload page with new language
        const url = new URL(window.location);
        url.searchParams.set('lang', lang);
        window.location.href = url.toString();
    },
    
    // Switch theme
    switchTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        localStorage.setItem('dashboard-theme', theme);
    },
    
    // Show loading indicator
    showLoadingIndicator(element) {
        if (!element) return;
        
        element.classList.add('htmx-request');
        
        // Add spinner if element has data-spinner attribute
        if (element.hasAttribute('data-spinner')) {
            const spinner = document.createElement('div');
            spinner.className = 'spinner htmx-indicator';
            spinner.innerHTML = '<div class="animate-spin rounded-full h-4 w-4 border-b-2 border-primary-600"></div>';
            element.appendChild(spinner);
        }
    },
    
    // Hide loading indicator
    hideLoadingIndicator(element) {
        if (!element) return;
        
        element.classList.remove('htmx-request');
        
        // Remove spinner
        const spinner = element.querySelector('.htmx-indicator');
        if (spinner) {
            spinner.remove();
        }
    },
    
    // Handle HTMX errors
    handleHTMXError(event) {
        const xhr = event.detail.xhr;
        let message = 'An error occurred';
        
        try {
            const response = JSON.parse(xhr.responseText);
            message = response.detail || response.message || message;
        } catch (e) {
            // Use status text if JSON parsing fails
            message = xhr.statusText || message;
        }
        
        this.showNotification(message, 'error');
    },
    
    // Show notification
    showNotification(message, type = 'info', duration = 5000) {
        const container = document.getElementById('notification-container');
        if (!container) return;
        
        const notification = document.createElement('div');
        notification.className = `notification notification-${type} transform transition-all duration-300 translate-x-full`;
        
        const colors = {
            success: 'bg-green-500 text-white',
            error: 'bg-red-500 text-white',
            warning: 'bg-yellow-500 text-black',
            info: 'bg-blue-500 text-white'
        };
        
        notification.innerHTML = `
            <div class="flex items-center p-4 rounded-lg shadow-lg ${colors[type]}">
                <div class="flex-1">${message}</div>
                <button class="ml-4 text-current opacity-70 hover:opacity-100" onclick="this.parentElement.parentElement.remove()">
                    <svg class="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                        <path fill-rule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clip-rule="evenodd"></path>
                    </svg>
                </button>
            </div>
        `;
        
        container.appendChild(notification);
        
        // Animate in
        setTimeout(() => {
            notification.classList.remove('translate-x-full');
        }, 10);
        
        // Auto remove
        if (duration > 0) {
            setTimeout(() => {
                notification.classList.add('translate-x-full');
                setTimeout(() => notification.remove(), 300);
            }, duration);
        }
    },
    
    // Focus search
    focusSearch() {
        const searchInput = document.querySelector('input[type="search"], input[placeholder*="search" i], input[placeholder*="pesquisar" i]');
        if (searchInput) {
            searchInput.focus();
            searchInput.select();
        }
    },
    
    // Close modals
    closeModals() {
        const modals = document.querySelectorAll('[data-modal], .modal');
        modals.forEach(modal => {
            modal.style.display = 'none';
            modal.remove();
        });
        
        // Clear modal container
        const modalContainer = document.getElementById('modal-container');
        if (modalContainer) {
            modalContainer.innerHTML = '';
        }
    },
    
    // Submit form
    submitForm(form) {
        if (form && form.checkValidity()) {
            form.submit();
        }
    },
    
    // Auto-save form
    autoSaveForm(form) {
        if (!form) return;
        
        const formData = new FormData(form);
        const data = Object.fromEntries(formData.entries());
        
        // Save to localStorage with form ID
        const formId = form.id || form.action || 'default';
        localStorage.setItem(`autosave-${formId}`, JSON.stringify(data));
        
        // Show auto-save indicator
        this.showAutoSaveIndicator(form);
    },
    
    // Show auto-save indicator
    showAutoSaveIndicator(form) {
        let indicator = form.querySelector('.autosave-indicator');
        if (!indicator) {
            indicator = document.createElement('div');
            indicator.className = 'autosave-indicator text-xs text-gray-500 mt-1';
            form.appendChild(indicator);
        }
        
        indicator.textContent = 'Auto-saved';
        indicator.classList.add('opacity-100');
        
        setTimeout(() => {
            indicator.classList.remove('opacity-100');
            indicator.classList.add('opacity-0');
        }, 2000);
    },
    
    // Debounce utility
    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    },
    
    // Format numbers
    formatNumber(num) {
        if (num >= 1000000) {
            return (num / 1000000).toFixed(1) + 'M';
        } else if (num >= 1000) {
            return (num / 1000).toFixed(1) + 'K';
        }
        return num.toString();
    },
    
    // Format bytes
    formatBytes(bytes, decimals = 2) {
        if (bytes === 0) return '0 Bytes';
        
        const k = 1024;
        const dm = decimals < 0 ? 0 : decimals;
        const sizes = ['Bytes', 'KB', 'MB', 'GB', 'TB'];
        
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        
        return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + ' ' + sizes[i];
    },
    
    // Copy to clipboard
    async copyToClipboard(text) {
        try {
            await navigator.clipboard.writeText(text);
            this.showNotification('Copied to clipboard', 'success', 2000);
        } catch (err) {
            console.error('Failed to copy:', err);
            this.showNotification('Failed to copy', 'error', 2000);
        }
    }
};

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.AdminDashboard.init();
});

// Export for use in other scripts
if (typeof module !== 'undefined' && module.exports) {
    module.exports = window.AdminDashboard;
}

