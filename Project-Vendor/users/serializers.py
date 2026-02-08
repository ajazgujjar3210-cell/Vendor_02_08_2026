"""
Serializers for users app.
"""
from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from .models import User


def validate_signup_password(value):
    """Validate password for sign-up with specific requirements."""
    import re
    
    if len(value) < 8:
        raise serializers.ValidationError('Password must be at least 8 characters long.')
    
    if not re.search(r'[A-Z]', value):
        raise serializers.ValidationError('Password must contain at least one capital letter.')
    
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', value):
        raise serializers.ValidationError('Password must contain at least one special character.')
    
    return value


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User."""
    
    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'role', 'organization', 'is_active', 'mfa_enabled',
            'date_joined', 'last_login'
        ]
        read_only_fields = ['id', 'date_joined', 'last_login', 'mfa_enabled']
    
    def to_representation(self, instance):
        """Customize representation."""
        representation = super().to_representation(instance)
        if instance.organization:
            representation['organization'] = {
                'id': instance.organization.id,
                'name': instance.organization.name
            }
        # Add invitation status
        if instance.invitation_token:
            if instance.invitation_accepted_at:
                representation['invitation_status'] = 'accepted'
            elif instance.invitation_expires_at and timezone.now() > instance.invitation_expires_at:
                representation['invitation_status'] = 'expired'
            else:
                representation['invitation_status'] = 'pending'
        else:
            representation['invitation_status'] = 'none'
        return representation


class UserCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating users."""
    password = serializers.CharField(write_only=True, validators=[validate_password])
    
    class Meta:
        model = User
        fields = [
            'username', 'email', 'password', 'first_name', 'last_name',
            'role', 'organization_id', 'is_active'
        ]
    
    def create(self, validated_data):
        """Create user with hashed password."""
        password = validated_data.pop('password')
        user = User.objects.create_user(password=password, **validated_data)
        return user


class LoginSerializer(serializers.Serializer):
    """Serializer for login."""
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)
    code = serializers.CharField(required=False, allow_blank=True)


class MFASetupSerializer(serializers.Serializer):
    """Serializer for MFA setup."""
    code = serializers.CharField()


class MFASetupSignupSerializer(serializers.Serializer):
    """Serializer for starting MFA setup during signup."""
    token = serializers.CharField(required=True)


class MFAConfirmSignupSerializer(serializers.Serializer):
    """Serializer for confirming MFA setup during signup."""
    token = serializers.CharField(required=True)
    code = serializers.CharField(required=True, min_length=6, max_length=6)


class PasswordChangeSerializer(serializers.Serializer):
    """Serializer for password change."""
    old_password = serializers.CharField()
    new_password = serializers.CharField(validators=[validate_signup_password])
    
    def validate(self, attrs):
        """Validate that old and new passwords are different."""
        old_password = attrs.get('old_password')
        new_password = attrs.get('new_password')
        
        if old_password and new_password and old_password == new_password:
            raise serializers.ValidationError({
                'new_password': 'New password must be different from your current password.'
            })
        
        return attrs


class SignUpSerializer(serializers.Serializer):
    """Serializer for organization invitation sign-up."""
    token = serializers.CharField(required=True)
    password = serializers.CharField(write_only=True, validators=[validate_signup_password])
    password_confirm = serializers.CharField(write_only=True)
    
    def validate(self, attrs):
        """Validate that passwords match."""
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({'password_confirm': 'Passwords do not match.'})
        return attrs


class UserInvitationSerializer(serializers.Serializer):
    """Serializer for creating users with invitations (no password required)."""
    email = serializers.EmailField(required=True)
    role = serializers.ChoiceField(
        choices=[('simple_user', 'Simple User'), ('view_only', 'View Only')],
        required=True
    )
    first_name = serializers.CharField(max_length=30, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=30, required=False, allow_blank=True)
    
    def validate_email(self, value):
        """Validate email is not already in use in the same organization."""
        # Get organization from context (set in view)
        organization = self.context.get('organization')
        if organization:
            # Check if email exists in THIS organization only
            if User.objects.filter(email=value, organization=organization).exists():
                raise serializers.ValidationError('A user with this email already exists in your organization.')
        else:
            # For users without organization, check global uniqueness (users with organization=None)
            if User.objects.filter(email=value, organization__isnull=True).exists():
                raise serializers.ValidationError('A user with this email already exists.')
        return value
    
    def validate_role(self, value):
        """Validate role is either simple_user or view_only."""
        if value not in ['simple_user', 'view_only']:
            raise serializers.ValidationError('Role must be either "simple_user" or "view_only".')
        return value


class UserInvitationAcceptSerializer(serializers.Serializer):
    """Serializer for accepting user invitations and setting password."""
    token = serializers.CharField(required=True)
    password = serializers.CharField(write_only=True, validators=[validate_signup_password])
    password_confirm = serializers.CharField(write_only=True)
    
    def validate(self, attrs):
        """Validate that passwords match."""
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({'password_confirm': 'Passwords do not match.'})
        return attrs


class UserListSerializer(serializers.ModelSerializer):
    """Serializer for listing users with detailed information."""
    organization_name = serializers.SerializerMethodField()
    invitation_status = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name', 'full_name',
            'role', 'organization', 'organization_name', 'is_active',
            'mfa_enabled', 'date_joined', 'last_login', 'updated_at',
            'invitation_token', 'invitation_sent_at', 'invitation_accepted_at',
            'invitation_expires_at', 'invitation_status'
        ]
        read_only_fields = [
            'id', 'date_joined', 'last_login', 'updated_at', 'mfa_enabled',
            'invitation_token', 'invitation_sent_at', 'invitation_accepted_at',
            'invitation_expires_at', 'invitation_status'
        ]
    
    def validate_email(self, value):
        """Validate email uniqueness within organization."""
        instance = self.instance
        if instance:
            # Get organization from instance
            organization = instance.organization
            
            # Check if email exists for another user in the same organization
            existing_user = User.objects.filter(
                email=value, 
                organization=organization
            ).exclude(id=instance.id).first()
            
            if existing_user:
                raise serializers.ValidationError(
                    f'A user with email "{value}" already exists in this organization.'
                )
        return value
    
    def validate_role(self, value):
        """Validate role change - prevent organization admin from changing their own role."""
        # Get the instance being updated
        instance = self.instance
        
        # If updating an existing instance
        if instance:
            # Get the request user from context
            request = self.context.get('request')
            request_user = request.user if request else None
            
            # Check if the user is trying to change their own role
            if request_user and request_user.id == instance.id:
                # If user is organization admin, they cannot change their own role
                # Check both current role and new role to prevent any role change
                current_role = instance.role if hasattr(instance, 'role') else request_user.role
                if current_role == 'organization_admin' and value != 'organization_admin':
                    raise serializers.ValidationError(
                        'You cannot change your own role. Organization admins must remain as organization admin.'
                    )
        
        return value
    
    def get_organization_name(self, obj):
        """Get organization name."""
        return obj.organization.name if obj.organization else None
    
    def get_invitation_status(self, obj):
        """Get invitation status."""
        if not obj.invitation_token:
            return 'none'
        if obj.invitation_accepted_at:
            return 'accepted'
        if obj.invitation_expires_at and timezone.now() > obj.invitation_expires_at:
            return 'expired'
        return 'pending'
    
    def get_full_name(self, obj):
        """Get full name."""
        return obj.get_full_name()

