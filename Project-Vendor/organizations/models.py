"""
Organization models for multi-tenant support.
"""
from django.db import models
from django.utils import timezone
import secrets


class Organization(models.Model):
    """Organization model for multi-tenant support."""
    
    name = models.CharField(max_length=255, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Invitation fields
    invitation_email = models.EmailField(
        blank=True,
        null=True,
        help_text='Email address to send organization invitation (POC email)'
    )
    invitation_token = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        unique=True,
        help_text='Unique token for invitation link'
    )
    invitation_sent_at = models.DateTimeField(blank=True, null=True)
    invitation_accepted_at = models.DateTimeField(blank=True, null=True)
    invitation_expires_at = models.DateTimeField(blank=True, null=True, help_text='Expiration time for invitation link')
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['invitation_token']),
        ]
    
    def __str__(self):
        return self.name
    
    def generate_invitation_token(self):
        """Generate a unique invitation token."""
        token = secrets.token_urlsafe(32)
        # Ensure uniqueness
        while Organization.objects.filter(invitation_token=token).exists():
            token = secrets.token_urlsafe(32)
        self.invitation_token = token
        return token

