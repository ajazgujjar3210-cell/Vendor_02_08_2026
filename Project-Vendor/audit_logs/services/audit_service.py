"""
Service for creating audit logs.
"""
from typing import Optional, Dict, Any
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
import logging

from audit_logs.models import AuditLog
from users.models import User
from organizations.models import Organization

logger = logging.getLogger('audit_logs')


class AuditService:
    """Service for creating audit logs."""
    
    @staticmethod
    def get_client_ip(request) -> Optional[str]:
        """Extract client IP address from request."""
        if not request:
            return None
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0].strip()
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
    
    @staticmethod
    def get_user_agent(request) -> str:
        """Extract user agent from request."""
        if not request:
            return ''
        return request.META.get('HTTP_USER_AGENT', '')[:500]
    
    @staticmethod
    def get_organization(user: Optional[User], obj: Optional[Any] = None) -> Optional[Organization]:
        """Determine organization from user or object."""
        if user and user.organization:
            return user.organization
        
        if obj and hasattr(obj, 'organization'):
            return obj.organization
        
        return None
    
    @staticmethod
    def _generate_description(
        action_type: str,
        user: Optional[User],
        obj: Optional[Any],
        changes: Optional[Dict[str, Any]]
    ) -> str:
        """Generate human-readable description."""
        user_name = user.get_full_name() if user else 'System'
        
        descriptions = {
            'vendor_create': lambda: f"{user_name} created vendor: {obj.company_name if obj else 'Unknown'}",
            'vendor_update': lambda: f"{user_name} updated vendor: {obj.company_name if obj else 'Unknown'}",
            'vendor_delete': lambda: f"{user_name} deleted vendor: {obj.company_name if obj else 'Unknown'}",
            'questionnaire_send': lambda: f"{user_name} sent questionnaire to vendor: {obj.vendor.company_name if obj and hasattr(obj, 'vendor') and obj.vendor else 'Unknown'}",
            'questionnaire_create': lambda: f"{user_name} created questionnaire for vendor: {obj.vendor.company_name if obj and hasattr(obj, 'vendor') and obj.vendor else 'Unknown'}",
            'scan_initiate': lambda: f"{user_name} initiated {obj.scan_type if obj and hasattr(obj, 'scan_type') else 'unknown'} scan for vendor: {obj.vendor.company_name if obj and hasattr(obj, 'vendor') and obj.vendor else 'Unknown'}",
            'login': lambda: f"{user_name} logged in",
            'logout': lambda: f"{user_name} logged out",
            'login_failed': lambda: f"Failed login attempt for user: {obj if isinstance(obj, str) else 'Unknown'}",
            'user_create': lambda: f"{user_name} created user: {obj.username if obj and hasattr(obj, 'username') else 'Unknown'}",
            'user_update': lambda: f"{user_name} updated user: {obj.username if obj and hasattr(obj, 'username') else 'Unknown'}",
            'user_delete': lambda: f"{user_name} deleted user: {obj.username if obj and hasattr(obj, 'username') else 'Unknown'}",
            'user_invite': lambda: f"{user_name} invited user: {obj if isinstance(obj, str) else 'Unknown'}",
            'poc_create': lambda: f"{user_name} created POC: {obj.name if obj and hasattr(obj, 'name') else 'Unknown'}",
            'poc_update': lambda: f"{user_name} updated POC: {obj.name if obj and hasattr(obj, 'name') else 'Unknown'}",
            'poc_delete': lambda: f"{user_name} deleted POC: {obj.name if obj and hasattr(obj, 'name') else 'Unknown'}",
            'organization_create': lambda: f"{user_name} created organization: {obj.name if obj and hasattr(obj, 'name') else 'Unknown'}",
            'organization_update': lambda: f"{user_name} updated organization: {obj.name if obj and hasattr(obj, 'name') else 'Unknown'}",
            'settings_update': lambda: f"{user_name} updated settings",
        }
        
        if action_type in descriptions:
            try:
                return descriptions[action_type]()
            except Exception as e:
                logger.warning(f"Error generating description for {action_type}: {e}")
        
        return f"{user_name} performed {action_type}"
    
    @staticmethod
    @transaction.atomic
    def log_action(
        action_type: str,
        user: Optional[User] = None,
        request=None,
        obj: Optional[Any] = None,
        changes: Optional[Dict[str, Any]] = None,
        description: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        organization: Optional[Organization] = None
    ) -> Optional[AuditLog]:
        """
        Create an audit log entry.
        
        Args:
            action_type: Type of action (from AuditLog.ACTION_TYPES)
            user: User who performed the action
            request: Django request object (for IP, user agent, path)
            obj: Object affected by the action
            changes: Dictionary with 'old' and 'new' keys for updates
            description: Human-readable description
            metadata: Additional metadata
            organization: Organization (auto-detected if not provided)
            
        Returns:
            Created AuditLog instance or None if logging fails
        """
        try:
            # Auto-detect organization if not provided
            if not organization:
                organization = AuditService.get_organization(user, obj)
            
            # Extract request metadata
            ip_address = None
            user_agent = ''
            request_path = ''
            request_method = ''
            
            if request:
                ip_address = AuditService.get_client_ip(request)
                user_agent = AuditService.get_user_agent(request)
                request_path = request.path[:500] if hasattr(request, 'path') else ''
                request_method = request.method if hasattr(request, 'method') else ''
            
            # Generate description if not provided
            if not description:
                description = AuditService._generate_description(
                    action_type, user, obj, changes
                )
            
            # Get content type for object
            content_type = None
            object_id = None
            if obj:
                try:
                    content_type = ContentType.objects.get_for_model(obj)
                    object_id = obj.pk
                except Exception as e:
                    logger.warning(f"Could not get content type for object: {e}")
            
            # Create audit log
            audit_log = AuditLog.objects.create(
                organization=organization,
                user=user,
                action_type=action_type,
                action_description=description,
                content_type=content_type,
                object_id=object_id,
                changes=changes or {},
                ip_address=ip_address,
                user_agent=user_agent,
                request_path=request_path,
                request_method=request_method,
                metadata=metadata or {}
            )
            
            return audit_log
        except Exception as e:
            # Don't break the application if logging fails
            logger.error(f"Failed to create audit log: {e}", exc_info=True)
            return None


