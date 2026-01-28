"""
Serializers for core app.
"""
from rest_framework import serializers
from core.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    """Serializer for Notification model."""
    
    type_display = serializers.SerializerMethodField()
    priority_display = serializers.SerializerMethodField()
    time_ago = serializers.SerializerMethodField()
    
    class Meta:
        model = Notification
        fields = [
            'id',
            'notification_type',
            'type_display',
            'title',
            'message',
            'priority',
            'priority_display',
            'is_read',
            'read_at',
            'created_at',
            'time_ago',
            'object_id',
        ]
        read_only_fields = [
            'id',
            'created_at',
            'read_at',
            'type_display',
            'priority_display',
            'time_ago',
        ]
    
    def get_type_display(self, obj):
        """Get human-readable notification type."""
        type_map = {
            'assessment_completed': 'Assessment Completed',
            'assessment_overdue': 'Assessment Overdue',
            'scan_completed': 'Scan Completed',
            'scan_failed': 'Scan Failed',
        }
        return type_map.get(obj.notification_type, obj.notification_type)
    
    def get_priority_display(self, obj):
        """Get human-readable priority."""
        return obj.get_priority_display()
    
    def get_time_ago(self, obj):
        """Get time ago string."""
        from django.utils import timezone
        from datetime import timedelta
        
        now = timezone.now()
        diff = now - obj.created_at
        
        if diff < timedelta(minutes=1):
            return 'Just now'
        elif diff < timedelta(hours=1):
            minutes = int(diff.total_seconds() / 60)
            return f'{minutes} minute{"s" if minutes > 1 else ""} ago'
        elif diff < timedelta(days=1):
            hours = int(diff.total_seconds() / 3600)
            return f'{hours} hour{"s" if hours > 1 else ""} ago'
        elif diff < timedelta(days=7):
            days = diff.days
            return f'{days} day{"s" if days > 1 else ""} ago'
        else:
            return obj.created_at.strftime('%b %d, %Y')

