"""
Serializers for organizations app.
"""
from rest_framework import serializers
from .models import Organization


class OrganizationSerializer(serializers.ModelSerializer):
    """Serializer for Organization."""
    invitation_expiration_hours = serializers.IntegerField(
        required=False,
        min_value=1,
        max_value=8760,  # Max 1 year
        help_text='Number of hours until invitation expires (default: 8 hours)'
    )
    user_count = serializers.SerializerMethodField()
    vendor_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Organization
        fields = [
            'id', 'name', 'description', 'is_active',
            'invitation_email', 'invitation_token', 'invitation_sent_at', 
            'invitation_accepted_at', 'invitation_expires_at',
            'invitation_expiration_hours',
            'user_count', 'vendor_count',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'created_at', 'updated_at', 'invitation_token',
            'invitation_sent_at', 'invitation_accepted_at', 'invitation_expires_at',
            'user_count', 'vendor_count'
        ]
    
    def validate_name(self, value):
        """Validate organization name uniqueness (case-insensitive)."""
        if not value or not value.strip():
            raise serializers.ValidationError('Organization name is required.')
        
        value = value.strip()
        
        # Check uniqueness (exclude current instance if updating, case-insensitive)
        instance = self.instance
        queryset = Organization.objects.filter(name__iexact=value)
        if instance:
            queryset = queryset.exclude(id=instance.id)
        
        if queryset.exists():
            raise serializers.ValidationError(
                f'An organization with the name "{value}" already exists. Please choose a different name.'
            )
        
        return value
    
    def validate_invitation_email(self, value):
        """Validate invitation email uniqueness (case-insensitive)."""
        if not value:
            return value
        
        value = value.strip().lower()  # Normalize email to lowercase
        
        # Check uniqueness (exclude current instance if updating, case-insensitive)
        instance = self.instance
        queryset = Organization.objects.filter(invitation_email__iexact=value)
        if instance:
            queryset = queryset.exclude(id=instance.id)
        
        if queryset.exists():
            raise serializers.ValidationError(
                f'An organization with the email "{value}" already exists. Please use a different email address.'
            )
        
        return value
    
    def get_user_count(self, obj):
        """Get the count of users for this organization."""
        # Use annotated count if available (from optimized queryset), otherwise count
        if hasattr(obj, 'user_count'):
            return obj.user_count
        return obj.users.count()
    
    def get_vendor_count(self, obj):
        """Get the count of vendors for this organization."""
        # Use annotated count if available (from optimized queryset), otherwise count
        if hasattr(obj, 'vendor_count'):
            return obj.vendor_count
        return obj.vendors.count()
    
    def to_representation(self, instance):
        """Calculate invitation_expiration_hours from invitation_expires_at for read operations."""
        representation = super().to_representation(instance)
        # Calculate hours from expiration date
        if instance.invitation_expires_at and instance.invitation_sent_at:
            from datetime import timedelta
            time_diff = instance.invitation_expires_at - instance.invitation_sent_at
            hours = int(time_diff.total_seconds() / 3600)
            representation['invitation_expiration_hours'] = hours if hours > 0 else 8
        else:
            representation['invitation_expiration_hours'] = 8  # Default value
        return representation

