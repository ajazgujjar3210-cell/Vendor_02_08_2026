"""
Custom middleware for the Vendor Assessment Platform.
"""
from django.conf import settings
from django.utils.deprecation import MiddlewareMixin


class TenantContextMiddleware(MiddlewareMixin):
    """
    Middleware to set tenant context from user's organization.
    This enables multi-tenant data isolation.
    """
    
    def process_request(self, request):
        """Set organization context for the request."""
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, 'organization') and request.user.organization:
                request.organization = request.user.organization
            else:
                request.organization = None
        else:
            request.organization = None
        
        return None


class NoCacheMiddleware(MiddlewareMixin):
    """
    Middleware to manage browser caching.
    - In DEBUG mode: Disable caching for development
    - In production: Disable caching for API endpoints (real-time data), allow caching for HTML pages
    """
    
    def process_response(self, request, response):
        content_type = response.get('Content-Type', '')
        
        # Always disable caching for API endpoints to ensure fresh data on refresh
        if request.path.startswith('/api/'):
            response['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
            response['Pragma'] = 'no-cache'
            response['Expires'] = '0'
            return response
        
        if settings.DEBUG:
            # Development: No caching for HTML pages
            if 'text/html' in content_type:
                response['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
                response['Pragma'] = 'no-cache'
                response['Expires'] = '0'
        else:
            # Production: Allow caching for HTML pages only (not APIs)
            if 'text/html' in content_type:
                # Allow browser to cache HTML for 5 minutes, but validate with server
                response['Cache-Control'] = 'private, max-age=300, must-revalidate'
        
        return response

