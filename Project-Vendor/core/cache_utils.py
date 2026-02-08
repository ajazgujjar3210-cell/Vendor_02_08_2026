"""
Cache utilities for performance optimization.
"""
from django.core.cache import cache
from functools import wraps
import hashlib
import json


def cache_view(timeout=300, key_prefix='view'):
    """
    Decorator to cache view responses.
    
    Usage:
        @cache_view(timeout=600, key_prefix='dashboard_stats')
        def my_view(request):
            ...
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            # Generate cache key from request
            cache_key_parts = [
                key_prefix,
                request.path,
                request.GET.urlencode(),
                str(request.user.id) if request.user.is_authenticated else 'anonymous',
            ]
            cache_key = hashlib.md5('|'.join(cache_key_parts).encode()).hexdigest()
            cache_key = f"view_cache:{cache_key}"
            
            # Try to get from cache
            response = cache.get(cache_key)
            if response is not None:
                return response
            
            # Call view and cache response
            response = view_func(request, *args, **kwargs)
            cache.set(cache_key, response, timeout)
            return response
        return wrapper
    return decorator


def cache_query_result(key_prefix, timeout=300):
    """
    Decorator to cache function results (e.g., database queries).
    
    Usage:
        @cache_query_result(key_prefix='vendor_stats', timeout=600)
        def get_vendor_stats(org_id):
            ...
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key from function name and arguments
            cache_key_parts = [key_prefix, func.__name__]
            cache_key_parts.extend([str(arg) for arg in args])
            cache_key_parts.extend([f"{k}:{v}" for k, v in sorted(kwargs.items())])
            cache_key = hashlib.md5('|'.join(cache_key_parts).encode()).hexdigest()
            cache_key = f"query_cache:{cache_key}"
            
            # Try to get from cache
            result = cache.get(cache_key)
            if result is not None:
                return result
            
            # Call function and cache result
            result = func(*args, **kwargs)
            cache.set(cache_key, result, timeout)
            return result
        return wrapper
    return decorator


def invalidate_cache_pattern(pattern):
    """
    Invalidate all cache keys matching a pattern.
    
    Usage:
        invalidate_cache_pattern('view_cache:dashboard_*')
    """
    # Note: This is a simplified version. For production, consider using
    # django-redis with SCAN command for pattern matching
    pass  # Implementation depends on cache backend


def get_or_set_cache(key, callable_func, timeout=300):
    """
    Get value from cache or set it if not exists.
    
    Usage:
        stats = get_or_set_cache(
            'dashboard_stats',
            lambda: calculate_stats(),
            timeout=600
        )
    """
    value = cache.get(key)
    if value is None:
        value = callable_func()
        cache.set(key, value, timeout)
    return value


def invalidate_dashboard_cache(user_id=None, organization_id=None):
    """
    Invalidate dashboard cache for specific user and/or organization.
    
    Args:
        user_id: User ID to invalidate cache for (if None, invalidates for all users in org)
        organization_id: Organization ID to invalidate cache for
    
    Usage:
        invalidate_dashboard_cache(user_id=request.user.id, organization_id=request.user.organization_id)
        invalidate_dashboard_cache(organization_id=org.id)  # Invalidates for all users in org
    """
    from users.models import User
    
    if organization_id:
        # Invalidate for all users in the organization
        users = User.objects.filter(organization_id=organization_id)
        for user in users:
            cache_key_stats = f"dashboard_stats:{user.id}:{organization_id}"
            cache_key_charts = f"dashboard_charts:{user.id}:{organization_id}"
            cache.delete(cache_key_stats)
            cache.delete(cache_key_charts)
    elif user_id:
        # Invalidate for specific user
        try:
            user = User.objects.get(id=user_id)
            org_id = user.organization_id if user.organization else 'none'
            cache_key_stats = f"dashboard_stats:{user_id}:{org_id}"
            cache_key_charts = f"dashboard_charts:{user_id}:{org_id}"
            cache.delete(cache_key_stats)
            cache.delete(cache_key_charts)
        except User.DoesNotExist:
            pass

