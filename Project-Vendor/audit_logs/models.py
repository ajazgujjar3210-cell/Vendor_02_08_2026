"""
Audit log models for tracking user actions.
"""
from django.db import models
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey

from users.models import User
from organizations.models import Organization


class AuditLog(models.Model):
    """Audit log model to track all user actions in the system."""
    
    ACTION_TYPES = [
        # Authentication
        ('login', 'Login'),
        ('logout', 'Logout'),
        ('login_failed', 'Login Failed'),
        ('password_reset', 'Password Reset'),
        ('password_change', 'Password Change'),
        ('mfa_enabled', 'MFA Enabled'),
        ('mfa_disabled', 'MFA Disabled'),
        
        # Vendor Operations
        ('vendor_create', 'Vendor Created'),
        ('vendor_update', 'Vendor Updated'),
        ('vendor_delete', 'Vendor Deleted'),
        ('vendor_view', 'Vendor Viewed'),
        ('vendor_risk_calculated', 'Vendor Risk Calculated'),
        
        # POC Operations
        ('poc_create', 'POC Created'),
        ('poc_update', 'POC Updated'),
        ('poc_delete', 'POC Deleted'),
        
        # Questionnaire Operations
        ('questionnaire_create', 'Questionnaire Created'),
        ('questionnaire_send', 'Questionnaire Sent'),
        ('questionnaire_update', 'Questionnaire Updated'),
        ('questionnaire_delete', 'Questionnaire Deleted'),
        ('questionnaire_view', 'Questionnaire Viewed'),
        ('questionnaire_response_submitted', 'Questionnaire Response Submitted'),
        ('questionnaire_consent_declined', 'Questionnaire Consent Declined'),
        
        # Security Scan Operations
        ('scan_initiate', 'Scan Initiated'),
        ('scan_complete', 'Scan Completed'),
        ('scan_failed', 'Scan Failed'),
        ('scan_view', 'Scan Viewed'),
        ('scan_download', 'Scan Report Downloaded'),
        
        # User Management
        ('user_create', 'User Created'),
        ('user_update', 'User Updated'),
        ('user_delete', 'User Deleted'),
        ('user_invite', 'User Invited'),
        ('user_activate', 'User Activated'),
        ('user_deactivate', 'User Deactivated'),
        
        # Organization Management
        ('organization_create', 'Organization Created'),
        ('organization_update', 'Organization Updated'),
        ('organization_delete', 'Organization Deleted'),
        
        # Settings
        ('settings_update', 'Settings Updated'),
        
        # Template Operations
        ('template_create', 'Template Created'),
        ('template_update', 'Template Updated'),
        ('template_delete', 'Template Deleted'),
        ('template_generate_ai', 'AI Template Generated'),
        
        # General
        ('export', 'Data Exported'),
        ('import', 'Data Imported'),
        ('bulk_action', 'Bulk Action Performed'),
    ]
    
    # Core fields
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='audit_logs',
        null=True,
        blank=True,
        help_text='Organization this log belongs to'
    )
    
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
        help_text='User who performed the action'
    )
    
    action_type = models.CharField(
        max_length=50,
        choices=ACTION_TYPES,
        help_text='Type of action performed'
    )
    
    action_description = models.TextField(
        help_text='Human-readable description of the action'
    )
    
    # Generic foreign key to track any model instance
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text='Type of object affected'
    )
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')
    
    # Change tracking
    changes = models.JSONField(
        default=dict,
        blank=True,
        help_text='JSON object containing old and new values for updates'
    )
    
    # Request metadata
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=500, blank=True)
    request_path = models.CharField(max_length=500, blank=True)
    request_method = models.CharField(max_length=10, blank=True)
    
    # Timestamp
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    
    # Additional metadata
    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text='Additional context-specific data'
    )
    
    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['organization', '-timestamp']),
            models.Index(fields=['user', '-timestamp']),
            models.Index(fields=['action_type', '-timestamp']),
            models.Index(fields=['timestamp']),
        ]
        verbose_name = 'Audit Log'
        verbose_name_plural = 'Audit Logs'
    
    def __str__(self):
        user_str = self.user.get_full_name() if self.user else 'System'
        return f"{self.action_type} by {user_str} at {self.timestamp}"
