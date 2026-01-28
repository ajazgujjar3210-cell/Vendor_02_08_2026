"""
Serializers for notifications app.
"""
from rest_framework import serializers
from .models import EmailTemplate, EmailLog


class EmailTemplateSerializer(serializers.ModelSerializer):
    """Serializer for EmailTemplate."""
    
    class Meta:
        model = EmailTemplate
        fields = [
            'id', 'name', 'email_type', 'subject',
            'body_html', 'body_text', 'is_active',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class EmailLogSerializer(serializers.ModelSerializer):
    """Serializer for EmailLog."""
    
    class Meta:
        model = EmailLog
        fields = [
            'id', 'template', 'email_type', 'recipient_email',
            'recipient_name', 'subject', 'status', 'error_message',
            'sent_at', 'created_at'
        ]
        read_only_fields = [
            'id', 'status', 'error_message', 'sent_at', 'created_at'
        ]

