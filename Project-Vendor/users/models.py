"""
User models for authentication and authorization.
"""
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.utils import timezone
from encrypted_model_fields.fields import EncryptedCharField

from organizations.models import Organization
from .managers import UserManager


class User(AbstractBaseUser, PermissionsMixin):
    """Custom user model with role-based access control."""
    
    ROLE_CHOICES = [
        ('super_admin', 'Super Admin'),
        ('organization_admin', 'Organization Admin'),
        ('simple_user', 'Simple User'),
        ('view_only', 'View Only'),
    ]
    
    username = models.CharField(max_length=150, unique=True)
    email = models.EmailField()  # Unique per organization, not globally
    first_name = models.CharField(max_length=30, blank=True)
    last_name = models.CharField(max_length=30, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='simple_user')
    organization = models.ForeignKey(
        Organization,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users'
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    last_login = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # MFA fields
    mfa_enabled = models.BooleanField(default=False)
    mfa_secret = EncryptedCharField(max_length=255, blank=True)
    
    # Invitation fields
    invitation_token = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        help_text='Unique token for user invitation link'
    )
    invitation_sent_at = models.DateTimeField(null=True, blank=True)
    invitation_accepted_at = models.DateTimeField(null=True, blank=True)
    invitation_expires_at = models.DateTimeField(null=True, blank=True)
    
    # Password reset fields
    password_reset_token = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        help_text='Unique token for password reset link'
    )
    password_reset_token_expires_at = models.DateTimeField(null=True, blank=True)
    
    # Email change fields
    pending_email = models.EmailField(
        null=True,
        blank=True,
        help_text='Pending email address for email change (set when email change is initiated)'
    )
    
    objects = UserManager()
    
    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['email']
    
    class Meta:
        ordering = ['-date_joined']
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['organization', 'role']),
        ]
        constraints = [
            # Email must be unique per organization
            # Note: For users without organization (organization=None), 
            # email uniqueness is enforced in application logic
            models.UniqueConstraint(
                fields=['email', 'organization'],
                name='unique_email_per_organization'
            ),
        ]
    
    def __str__(self):
        return self.username
    
    def get_full_name(self):
        """Return the full name of the user."""
        return f"{self.first_name} {self.last_name}".strip() or self.username
    
    def get_short_name(self):
        """Return the short name of the user."""
        return self.first_name or self.username
    
    def generate_invitation_token(self):
        """Generate a unique invitation token."""
        import secrets
        token = secrets.token_urlsafe(32)
        # Ensure uniqueness
        while User.objects.filter(invitation_token=token).exists():
            token = secrets.token_urlsafe(32)
        self.invitation_token = token
        return token
    
    def is_invitation_valid(self):
        """Check if invitation is still valid (not expired). Invitation can be used multiple times."""
        if not self.invitation_token:
            return False
        # Allow multiple uses - only check expiration
        if self.invitation_expires_at and timezone.now() > self.invitation_expires_at:
            return False
        return True
    
    def generate_password_reset_token(self):
        """Generate a unique password reset token."""
        import secrets
        token = secrets.token_urlsafe(32)
        # Ensure uniqueness
        while User.objects.filter(password_reset_token=token).exists():
            token = secrets.token_urlsafe(32)
        self.password_reset_token = token
        return token
    
    def is_password_reset_token_valid(self):
        """Check if password reset token is still valid (not expired)."""
        if not self.password_reset_token:
            return False
        if self.password_reset_token_expires_at and timezone.now() > self.password_reset_token_expires_at:
            return False
        return True

