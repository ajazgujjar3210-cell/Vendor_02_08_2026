"""
Email models for the notifications app.
"""
from django.db import models
from django.utils import timezone
from encrypted_model_fields.fields import EncryptedCharField


class EmailTemplate(models.Model):
    """Email template for reusable email content."""
    
    EMAIL_TYPES = [
        ('vendor_questionnaire', 'Vendor Questionnaire'),
        ('assessment_reminder', 'Assessment Reminder'),
        ('approval_notification', 'Approval Notification'),
        ('rejection_notification', 'Rejection Notification'),
        ('scan_completion', 'Scan Completion'),
        ('platform_notification', 'Platform Notification'),
        ('custom', 'Custom'),
    ]
    
    name = models.CharField(max_length=100, unique=True)
    email_type = models.CharField(max_length=50, choices=EMAIL_TYPES)
    subject = models.CharField(max_length=200)
    body_html = models.TextField(help_text='HTML email body with template variables')
    body_text = models.TextField(help_text='Plain text email body with template variables')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return self.name


class EmailLog(models.Model):
    """Log of all sent emails for audit purposes."""
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('sent', 'Sent'),
        ('failed', 'Failed'),
    ]
    
    template = models.ForeignKey(
        EmailTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    email_type = models.CharField(max_length=50)
    recipient_email = EncryptedCharField(max_length=255)
    recipient_name = models.CharField(max_length=255, blank=True)
    subject = models.CharField(max_length=200)
    body_html = models.TextField(blank=True)
    body_text = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    error_message = models.TextField(blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient_email', 'status']),
            models.Index(fields=['email_type', 'created_at']),
        ]
    
    def __str__(self):
        return f"{self.email_type} to {self.recipient_email} - {self.status}"

