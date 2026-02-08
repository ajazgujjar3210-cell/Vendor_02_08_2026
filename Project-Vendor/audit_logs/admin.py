"""
Admin configuration for audit logs.
"""
from django.contrib import admin
from audit_logs.models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Admin interface for AuditLog."""
    list_display = ['id', 'timestamp', 'user', 'action_type', 'organization', 'ip_address']
    list_filter = ['action_type', 'timestamp', 'organization']
    search_fields = ['action_description', 'user__username', 'user__email', 'ip_address']
    readonly_fields = [
        'organization', 'user', 'action_type', 'action_description',
        'content_type', 'object_id', 'changes', 'ip_address', 'user_agent',
        'request_path', 'request_method', 'timestamp', 'metadata'
    ]
    ordering = ['-timestamp']
    date_hierarchy = 'timestamp'
    
    def has_add_permission(self, request):
        """Prevent manual creation of audit logs."""
        return False
    
    def has_change_permission(self, request, obj=None):
        """Prevent modification of audit logs."""
        return False
    
    def has_delete_permission(self, request, obj=None):
        """Only super admins can delete audit logs."""
        return request.user.is_superuser
