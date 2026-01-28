/**
 * Session Timeout Manager
 * Handles session timeout, activity tracking, and token refresh
 */

class SessionManager {
    constructor() {
        this.warningTime = 2 * 60 * 1000; // 2 minutes before timeout
        this.checkInterval = 30 * 1000; // Check every 30 seconds
        this.activityTimeout = 5 * 60 * 1000; // 5 minutes of inactivity
        this.lastActivity = Date.now();
        this.warningShown = false;
        this.timeoutShown = false;
        this.checkTimer = null;
        this.warningTimer = null;
        this.timeoutTimer = null;
        this.activityTimer = null;
        
        this.init();
    }
    
    init() {
        // Track user activity
        this.trackActivity();
        
        // Start checking token expiration
        this.startTokenCheck();
        
        // Listen for storage events (token updates from other tabs)
        window.addEventListener('storage', (e) => {
            if (e.key === 'access_token') {
                this.lastActivity = Date.now();
                this.warningShown = false;
                this.timeoutShown = false;
                this.resetTimers();
            }
        });
    }
    
    trackActivity() {
        // Track mouse movement, clicks, keyboard, scroll
        const events = ['mousedown', 'mousemove', 'keypress', 'scroll', 'touchstart', 'click'];
        
        events.forEach(event => {
            document.addEventListener(event, () => {
                this.lastActivity = Date.now();
                if (this.warningShown) {
                    // User is active, hide warning and extend session
                    this.hideWarning();
                    this.extendSession();
                }
            }, { passive: true });
        });
    }
    
    startTokenCheck() {
        this.checkTimer = setInterval(() => {
            this.checkTokenExpiration();
        }, this.checkInterval);
        
        // Initial check
        this.checkTokenExpiration();
    }
    
    async checkTokenExpiration() {
        const token = localStorage.getItem('access_token');
        if (!token) {
            return;
        }
        
        try {
            // Decode JWT token to get expiration
            const payload = JSON.parse(atob(token.split('.')[1]));
            const expirationTime = payload.exp * 1000; // Convert to milliseconds
            const now = Date.now();
            const timeUntilExpiry = expirationTime - now;
            
            // Check if token is expired
            if (timeUntilExpiry <= 0) {
                this.handleTokenExpired();
                return;
            }
            
            // Check if we should show warning
            if (timeUntilExpiry <= this.warningTime && !this.warningShown) {
                this.showWarning(timeUntilExpiry);
            }
            
            // Auto-refresh token if less than 3 minutes remaining and user is active
            if (timeUntilExpiry < 3 * 60 * 1000 && (Date.now() - this.lastActivity) < this.activityTimeout) {
                await this.refreshTokenSilently();
            }
        } catch (error) {
            console.error('Error checking token expiration:', error);
        }
    }
    
    async refreshTokenSilently() {
        try {
            const refreshToken = localStorage.getItem('refresh_token');
            if (!refreshToken) {
                return false;
            }
            
            const response = await fetch('/api/auth/login/refresh/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ refresh: refreshToken })
            });
            
            if (response.ok) {
                const data = await response.json();
                localStorage.setItem('access_token', data.access);
                this.lastActivity = Date.now();
                this.warningShown = false;
                this.resetTimers();
                
                // Trigger custom event for other components
                window.dispatchEvent(new CustomEvent('tokenRefreshed'));
                return true;
            }
        } catch (error) {
            console.error('Silent token refresh failed:', error);
        }
        return false;
    }
    
    async extendSession() {
        // Try to refresh token when user is active
        const refreshed = await this.refreshTokenSilently();
        if (refreshed) {
            // Show brief notification
            if (window.showToast) {
                window.showToast('success', 'Session Extended', 'Your session has been extended');
            }
        }
    }
    
    showWarning(timeUntilExpiry) {
        this.warningShown = true;
        
        // Show warning modal
        if (window.showSessionWarning) {
            window.showSessionWarning(timeUntilExpiry);
        }
        
        // Set timeout to show expired modal
        this.timeoutTimer = setTimeout(() => {
            if (!this.timeoutShown) {
                this.handleTokenExpired();
            }
        }, timeUntilExpiry);
    }
    
    hideWarning() {
        this.warningShown = false;
        if (this.timeoutTimer) {
            clearTimeout(this.timeoutTimer);
            this.timeoutTimer = null;
        }
    }
    
    handleTokenExpired() {
        if (this.timeoutShown) {
            return; // Already shown
        }
        
        this.timeoutShown = true;
        this.stop();
        
        // Show timeout modal
        if (window.showSessionTimeout) {
            window.showSessionTimeout();
        } else {
            // Fallback: redirect to login
            alert('Your session has expired. Please log in again.');
            window.location.href = '/login/';
        }
    }
    
    resetTimers() {
        if (this.timeoutTimer) {
            clearTimeout(this.timeoutTimer);
            this.timeoutTimer = null;
        }
    }
    
    stop() {
        if (this.checkTimer) {
            clearInterval(this.checkTimer);
            this.checkTimer = null;
        }
        this.resetTimers();
    }
}

// Initialize session manager when DOM is ready
let sessionManager = null;

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        if (localStorage.getItem('access_token')) {
            sessionManager = new SessionManager();
        }
    });
} else {
    if (localStorage.getItem('access_token')) {
        sessionManager = new SessionManager();
    }
}

// Reinitialize when user logs in (token is set)
const originalSetItem = Storage.prototype.setItem;
Storage.prototype.setItem = function(key, value) {
    originalSetItem.apply(this, arguments);
    if (key === 'access_token' && value && !sessionManager) {
        sessionManager = new SessionManager();
    } else if (key === 'access_token' && !value && sessionManager) {
        sessionManager.stop();
        sessionManager = null;
    }
};

