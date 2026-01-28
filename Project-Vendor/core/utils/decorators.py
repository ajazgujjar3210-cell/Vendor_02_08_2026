"""
Shared decorators for the Vendor Assessment Platform.
"""
from functools import wraps
from django.http import JsonResponse
from rest_framework import status


def require_organization(view_func):
    """Decorator to ensure user has an organization."""
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not hasattr(request, 'organization') or not request.organization:
            return JsonResponse(
                {'error': 'Organization context required.'},
                status=status.HTTP_403_FORBIDDEN
            )
        return view_func(request, *args, **kwargs)
    return _wrapped_view

