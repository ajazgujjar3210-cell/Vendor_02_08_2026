"""
Serializers for organizations app.
"""
from rest_framework import serializers
from .models import Organization


class OrganizationSerializer(serializers.ModelSerializer):
    """Serializer for Organization."""
    
    class Meta:
        model = Organization
        fields = [
            'id', 'name', 'description', 'is_active',
            'invitation_email', 'invitation_token', 'invitation_sent_at', 'invitation_accepted_at',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'created_at', 'updated_at', 'invitation_token',
            'invitation_sent_at', 'invitation_accepted_at'
        ]

