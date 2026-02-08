"""
Serializers for audit logs.
"""
from rest_framework import serializers
from audit_logs.models import AuditLog
from users.serializers import UserSerializer


class AuditLogSerializer(serializers.ModelSerializer):
    """Serializer for AuditLog."""
    
    user_details = serializers.SerializerMethodField()
    organization_name = serializers.CharField(source='organization.name', read_only=True)
    content_object_repr = serializers.SerializerMethodField()
    
    class Meta:
        model = AuditLog
        fields = [
            'id', 'organization', 'organization_name', 'user', 'user_details',
            'action_type', 'action_description', 'content_type', 'object_id',
            'content_object_repr', 'changes', 'ip_address', 'user_agent',
            'request_path', 'request_method', 'timestamp', 'metadata'
        ]
        read_only_fields = fields
    
    def get_user_details(self, obj):
        """Get user details."""
        if obj.user:
            return {
                'id': obj.user.id,
                'username': obj.user.username,
                'email': obj.user.email,
                'full_name': obj.user.get_full_name(),
                'role': obj.user.role
            }
        return None
    
    def get_content_object_repr(self, obj):
        """Get string representation of content object."""
        if obj.content_object:
            return str(obj.content_object)
        return None


