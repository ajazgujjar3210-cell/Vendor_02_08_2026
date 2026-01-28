/**
 * API utility functions for Vendor Assessment Platform
 */

const API_BASE_URL = '/api';

/**
 * Get authentication token from localStorage
 */
function getAuthToken() {
    return localStorage.getItem('access_token');
}

/**
 * Make authenticated API request
 */
async function apiRequest(endpoint, options = {}) {
    const token = getAuthToken();
    
    const defaultOptions = {
        headers: {
            'Content-Type': 'application/json',
            ...(token && { 'Authorization': `Bearer ${token}` })
        }
    };
    
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
        ...defaultOptions,
        ...options,
        headers: {
            ...defaultOptions.headers,
            ...(options.headers || {})
        }
    });
    
    if (response.status === 401) {
        // Token expired, try to refresh
        const refreshed = await refreshToken();
        if (refreshed) {
            // Retry request with new token
            return apiRequest(endpoint, options);
        } else {
            // Show session timeout modal instead of immediate redirect
            if (window.showSessionTimeout) {
                window.showSessionTimeout();
            } else {
                // Fallback: redirect to login
                window.location.href = '/login/';
            }
            return;
        }
    }
    
    return response;
}

/**
 * Refresh authentication token
 */
async function refreshToken() {
    const refreshToken = localStorage.getItem('refresh_token');
    if (!refreshToken) {
        return false;
    }
    
    try {
        const response = await fetch(`${API_BASE_URL}/auth/login/refresh/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ refresh: refreshToken })
        });
        
        if (response.ok) {
            const data = await response.json();
            localStorage.setItem('access_token', data.access);
            return true;
        }
    } catch (error) {
        console.error('Token refresh failed:', error);
    }
    
    return false;
}

/**
 * GET request
 */
async function get(endpoint) {
    const response = await apiRequest(endpoint, { method: 'GET' });
    return response.json();
}

/**
 * POST request
 */
async function post(endpoint, data) {
    const response = await apiRequest(endpoint, {
        method: 'POST',
        body: JSON.stringify(data)
    });
    return response.json();
}

/**
 * PUT request
 */
async function put(endpoint, data) {
    const response = await apiRequest(endpoint, {
        method: 'PUT',
        body: JSON.stringify(data)
    });
    return response.json();
}

/**
 * DELETE request
 */
async function del(endpoint) {
    const response = await apiRequest(endpoint, { method: 'DELETE' });
    return response.ok ? {} : response.json();
}

