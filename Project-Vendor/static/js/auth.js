/**
 * Authentication utility functions
 */

/**
 * Check if user is authenticated
 */
function isAuthenticated() {
    return !!localStorage.getItem('access_token');
}

/**
 * Get current user info
 */
async function getCurrentUser() {
    // This would typically fetch from an endpoint like /api/auth/me/
    // For now, return null
    return null;
}

/**
 * Require authentication - redirect to login if not authenticated
 */
function requireAuth() {
    if (!isAuthenticated()) {
        window.location.href = '/login/';
        return false;
    }
    return true;
}

