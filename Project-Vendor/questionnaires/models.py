"""
Questionnaire models.
"""
from django.db import models
from django.utils import timezone
import secrets
import uuid
import os

from vendors.models import Vendor
from question_templates.models import QuestionTemplate, Question


class Questionnaire(models.Model):
    """Questionnaire model."""
    
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('sent', 'Sent'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('expired', 'Expired'),
        ('declined', 'Declined'),
    ]
    
    ASSESSMENT_TYPE_CHOICES = [
        ('initial', 'Initial'),
        ('periodic', 'Periodic'),
        ('triggered_by_incident', 'Triggered by incident'),
    ]
    
    ASSESSMENT_SCOPE_CHOICES = [
        ('data_protection', 'Data Protection'),
        ('cloud_security', 'Cloud Security'),
        ('infrastructure_security', 'Infrastructure Security'),
        ('application_security', 'Application Security'),
        ('compliance', 'Compliance'),
        ('other', 'Other'),
    ]
    
    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='questionnaires'
    )
    title = models.CharField(max_length=255)
    project = models.ForeignKey(
        'assessments.Project',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='questionnaires'
    )
    project_name = models.CharField(max_length=255, blank=True, default='')
    assessment_type = models.CharField(max_length=30, choices=ASSESSMENT_TYPE_CHOICES, blank=True, default='')
    assessment_scope = models.JSONField(default=list, blank=True, help_text='List of scope codes e.g. ["data_protection", "cloud_security"]')
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    access_token = models.CharField(max_length=100, unique=True, blank=True)
    deadline = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Reminder tracking
    reminders_sent = models.JSONField(
        default=dict,
        blank=True,
        help_text='Track which deadline reminders have been sent. Format: {"3_days": "2026-01-11", "1_day": "2026-01-13"}'
    )
    
    # Archive fields
    is_archived = models.BooleanField(default=False, help_text='True if vendor was deleted and this questionnaire is archived')
    archived_vendor_info = models.JSONField(
        default=dict, 
        blank=True, 
        help_text='Snapshot of vendor information at time of archiving (company_name, cyber_risk_vendor_id, etc.)'
    )
    archived_at = models.DateTimeField(null=True, blank=True, help_text='Timestamp when this questionnaire was archived')
    
    # Templates used to create this questionnaire
    templates = models.ManyToManyField(QuestionTemplate, related_name='questionnaires')
    contact_email = models.EmailField(
        blank=True,
        null=True,
        help_text='Reply-to email for vendor questions'
    )
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['vendor', 'status']),
            models.Index(fields=['access_token']),
            models.Index(fields=['is_archived', 'vendor']),
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['deadline', 'status']),
        ]
    
    def __str__(self):
        return f"{self.title} - {self.vendor.company_name}"
    
    @property
    def completion_percentage(self):
        """Calculate completion percentage."""
        # Use prefetch to ensure we get fresh data
        total_questions = self.questions.count()
        if total_questions == 0:
            return 0
        # More robust check - exclude empty strings, None, and whitespace-only answers
        answered_questions = self.responses.filter(
            answer__isnull=False
        ).exclude(
            answer=''
        ).exclude(
            answer__isnull=True
        ).count()
        percentage = (answered_questions / total_questions) * 100
        return round(percentage)


class QuestionnaireQuestion(models.Model):
    """Questions in a questionnaire (copied from templates)."""
    
    questionnaire = models.ForeignKey(
        Questionnaire,
        on_delete=models.CASCADE,
        related_name='questions'
    )
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='questionnaire_questions'
    )
    order = models.IntegerField(default=0)
    
    class Meta:
        ordering = ['order', 'id']
        unique_together = ['questionnaire', 'question']
    
    def __str__(self):
        return f"{self.questionnaire.title} - {self.question.question_text[:50]}"


def questionnaire_file_upload_path(instance, filename):
    """Generate secure file path for questionnaire response files."""
    # Use UUID for secure file naming
    file_ext = os.path.splitext(filename)[1]
    unique_filename = f"{uuid.uuid4()}{file_ext}"
    return f"questionnaires/{instance.response.questionnaire.id}/responses/{instance.response.id}/{unique_filename}"


class QuestionnaireResponse(models.Model):
    """Vendor responses to questionnaire questions."""
    
    questionnaire = models.ForeignKey(
        Questionnaire,
        on_delete=models.CASCADE,
        related_name='responses'
    )
    question = models.ForeignKey(
        QuestionnaireQuestion,
        on_delete=models.CASCADE,
        related_name='responses'
    )
    answer = models.TextField(blank=True)
    evidence = models.URLField(blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['questionnaire', 'question']
        ordering = ['question__order']
        indexes = [
            models.Index(fields=['questionnaire', 'question']),
        ]
    
    def get_attached_files(self):
        """Get all files attached to this response."""
        return self.files.all()
    
    @property
    def file_count(self):
        """Get count of attached files."""
        return self.files.count()


class QuestionnaireResponseFile(models.Model):
    """Files attached to questionnaire responses."""
    
    response = models.ForeignKey(
        QuestionnaireResponse,
        on_delete=models.CASCADE,
        related_name='files'
    )
    file = models.FileField(
        upload_to=questionnaire_file_upload_path,
        max_length=500
    )
    original_filename = models.CharField(max_length=255)
    file_size = models.BigIntegerField(help_text='File size in bytes')
    mime_type = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['response']),
        ]
    
    def __str__(self):
        return f"{self.original_filename} - {self.response.questionnaire.title}"
    
    def save(self, *args, **kwargs):
        """Override save to store original filename and file size."""
        # Get original filename from the uploaded file if not already set
        if self.file and hasattr(self.file, 'name') and not self.original_filename:
            # If file is being uploaded, get name from the UploadedFile object
            if hasattr(self.file, 'original_name'):
                self.original_filename = self.file.original_name
            elif hasattr(self.file, 'name'):
                # Extract original name from file path if it's a temporary upload
                import os
                self.original_filename = os.path.basename(self.file.name)
        
        # Ensure upload directory exists before saving file
        if self.file and hasattr(self.file, 'name'):
            import os
            from django.conf import settings
            # Get the upload path
            upload_path = questionnaire_file_upload_path(self, self.file.name)
            full_path = os.path.join(settings.MEDIA_ROOT, upload_path)
            directory = os.path.dirname(full_path)
            
            # Create directory if it doesn't exist
            if directory and not os.path.exists(directory):
                try:
                    os.makedirs(directory, mode=0o775, exist_ok=True)
                except (OSError, PermissionError) as e:
                    # Log error but don't fail - Django will handle it
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.warning(f"Could not create directory {directory}: {str(e)}")
        
        if self.file:
            self.file_size = self.file.size
            # Try to detect MIME type
            try:
                import mimetypes
                filename = self.original_filename or (hasattr(self.file, 'name') and os.path.basename(self.file.name)) or ''
                self.mime_type = mimetypes.guess_type(filename)[0] or ''
            except:
                self.mime_type = ''
        super().save(*args, **kwargs)
    
    @property
    def file_size_display(self):
        """Return human-readable file size."""
        size = self.file_size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.2f} {unit}"
            size /= 1024.0
        return f"{size:.2f} TB"

