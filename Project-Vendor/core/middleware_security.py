"""
Security middleware for production.
"""
from django.utils.deprecation import MiddlewareMixin
from django.conf import settings


class SecurityHeadersMiddleware(MiddlewareMixin):
    """
    Add security headers to all responses.
    """
    
    def process_response(self, request, response):
        """Add security headers."""
        # Only add in production
        if not settings.DEBUG:
            # Prevent clickjacking
            response['X-Frame-Options'] = 'DENY'
            
            # Prevent MIME type sniffing
            response['X-Content-Type-Options'] = 'nosniff'
            
            # XSS Protection
            response['X-XSS-Protection'] = '1; mode=block'
            
            # Referrer Policy
            response['Referrer-Policy'] = 'strict-origin-when-cross-origin'
            
            # Content Security Policy (adjust as needed)
            # response['Content-Security-Policy'] = "default-src 'self'"
        
        return response

