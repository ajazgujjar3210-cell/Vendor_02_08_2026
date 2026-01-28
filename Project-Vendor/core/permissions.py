"""
Custom permission classes for the Vendor Assessment Platform.
"""
from rest_framework import permissions


class IsSuperAdmin(permissions.BasePermission):
    """Permission check for Super Admin role."""
    
    def has_permission(self, request, view):
        return (
            request.user and
            request.user.is_authenticated and
            request.user.role == 'super_admin'
        )


class IsOrganizationAdmin(permissions.BasePermission):
    """Permission check for Organization Admin role."""
    
    def has_permission(self, request, view):
        return (
            request.user and
            request.user.is_authenticated and
            request.user.role in ['super_admin', 'organization_admin']
        )


class IsOrganizationAdminOrReadOnly(permissions.BasePermission):
    """Permission check: Organization Admin can write, others read-only."""
    
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return request.user and request.user.is_authenticated
        
        return (
            request.user and
            request.user.is_authenticated and
            request.user.role in ['super_admin', 'organization_admin']
        )


class IsSimpleUserOrAbove(permissions.BasePermission):
    """Permission check for Simple User and above roles (excludes view-only for write operations)."""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # For write operations, exclude view-only users
        if request.method not in permissions.SAFE_METHODS:
            return request.user.role in ['super_admin', 'organization_admin', 'simple_user']
        
        # For read operations, all authenticated users are allowed
        return True


class IsViewOnlyOrAbove(permissions.BasePermission):
    """Permission check for View Only and above roles (read-only for view-only, full access for others)."""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # View-only users can only perform safe (read) operations
        if request.user.role == 'view_only':
            return request.method in permissions.SAFE_METHODS
        
        # All other authenticated users have full access
        return request.user.role in ['super_admin', 'organization_admin', 'simple_user']


class IsViewOnlyUser(permissions.BasePermission):
    """Permission check for View Only users - read-only access."""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # View-only users can only perform safe (read) operations
        if request.user.role == 'view_only':
            return request.method in permissions.SAFE_METHODS
        
        return True


class IsViewOnlyReadOnly(permissions.BasePermission):
    """Permission check: View-only users are read-only, others have full access."""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # View-only users can only perform safe (read) operations
        if request.user.role == 'view_only':
            return request.method in permissions.SAFE_METHODS
        
        # All other authenticated users have full access
        return True


class IsOwnerOrAdmin(permissions.BasePermission):
    """Permission check: User owns the resource or is admin."""
    
    def has_object_permission(self, request, view, obj):
        # Super admin has access to everything
        if request.user.role == 'super_admin':
            return True
        
        # Organization admin has access to their organization's resources
        if request.user.role == 'organization_admin':
            if hasattr(obj, 'organization'):
                return obj.organization == request.user.organization
            if hasattr(obj, 'created_by'):
                return obj.created_by.organization == request.user.organization
        
        # Check if user is the owner
        if hasattr(obj, 'created_by'):
            return obj.created_by == request.user
        
        return False

