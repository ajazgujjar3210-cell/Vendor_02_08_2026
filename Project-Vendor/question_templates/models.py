"""
Question template models.
"""
from django.db import models
from organizations.models import Organization


class QuestionTemplate(models.Model):
    """Question template for reusable questions."""
    
    CATEGORY_CHOICES = [
        ('civil', 'Civil'),
        ('information_security', 'Information Security'),
        ('finance', 'Finance'),
        ('hr', 'HR'),
        ('custom', 'Custom'),
    ]
    
    FRAMEWORK_CHOICES = [
        ('sbp', 'SBP Framework'),
        ('iso27001', 'ISO 27001'),
        ('iso27036_3', 'ISO 27036-3'),
        ('nist800_53', 'NIST 800-53'),
        ('nist800_171', 'NIST 800-171'),
        ('gdpr', 'GDPR'),
        ('pdpa', 'PDPA'),
        ('custom', 'Custom'),
    ]
    
    SCOPE_CHOICES = [
        ('global', 'Global'),
        ('organization', 'Organization'),
    ]
    
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('published', 'Published'),
    ]
    
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, blank=True, default='custom')
    framework = models.CharField(max_length=50, choices=FRAMEWORK_CHOICES, blank=True)
    scope = models.CharField(max_length=20, choices=SCOPE_CHOICES, default='organization')
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='question_templates'
    )
    is_active = models.BooleanField(default=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='published',
        help_text='Draft templates are saved but not visible in main list'
    )
    generation_status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending'),
            ('generating', 'Generating'),
            ('completed', 'Completed'),
            ('failed', 'Failed'),
        ],
        null=True,
        blank=True,
        help_text='Status of AI generation if this template is being generated'
    )
    generation_task_id = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        help_text='Celery task ID for tracking generation progress'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return self.name


class Question(models.Model):
    """Question model within a template."""
    
    QUESTION_TYPE_CHOICES = [
        ('yes_no', 'Yes/No'),
        ('yes_no_partial', 'Yes/No/Partial'),
        ('multi_select', 'Multi-select'),
        ('file_upload', 'File Upload'),
        ('evidence_based', 'Evidence-based'),
    ]
    
    template = models.ForeignKey(
        QuestionTemplate,
        on_delete=models.CASCADE,
        related_name='questions'
    )
    question_text = models.TextField()
    question_type = models.CharField(max_length=20, choices=QUESTION_TYPE_CHOICES, default='yes_no')
    category = models.CharField(max_length=50, blank=True)
    domain = models.CharField(max_length=255, blank=True, help_text='Domain for the question')
    control = models.CharField(max_length=255, blank=True, help_text='Control identifier for the question')
    framework = models.CharField(max_length=50, blank=True, help_text='Framework for the question')
    order = models.IntegerField(default=0)
    is_required = models.BooleanField(default=True)
    help_text = models.TextField(blank=True)  # Keep for backward compatibility
    weightage = models.DecimalField(max_digits=3, decimal_places=1, default=1.0, 
                                    help_text='Weightage: 0.5=Low, 1.0=Medium, 1.5=High, 2.0=Critical')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['order', 'id']
    
    def __str__(self):
        return f"{self.template.name} - {self.question_text[:50]}"


class SetupQuestion(models.Model):
    """Setup question for questionnaire setup (not tied to templates)."""
    
    QUESTION_TYPE_CHOICES = [
        ('yes_no', 'Yes/No'),
        ('yes_no_partial', 'Yes/No/Partial'),
        ('multi_select', 'Multi-select'),
        ('file_upload', 'File Upload'),
        ('evidence_based', 'Evidence-based'),
    ]
    
    CATEGORY_CHOICES = [
        ('civil', 'Civil'),
        ('information_security', 'Information Security'),
        ('finance', 'Finance'),
        ('hr', 'HR'),
        ('custom', 'Custom'),
    ]
    
    FRAMEWORK_CHOICES = [
        ('sbp', 'SBP Framework'),
        ('iso27001', 'ISO 27001'),
        ('iso27036_3', 'ISO 27036-3'),
        ('nist800_53', 'NIST 800-53'),
        ('nist800_171', 'NIST 800-171'),
        ('gdpr', 'GDPR'),
        ('pdpa', 'PDPA'),
        ('custom', 'Custom'),
    ]
    
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='setup_questions'
    )
    question_text = models.TextField()
    question_type = models.CharField(max_length=20, choices=QUESTION_TYPE_CHOICES, default='yes_no')
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, blank=True, default='custom')
    domain = models.CharField(max_length=255, blank=True, help_text='Domain for the question')
    control = models.CharField(max_length=255, blank=True, help_text='Control identifier for the question')
    framework = models.CharField(max_length=50, choices=FRAMEWORK_CHOICES, blank=True)
    order = models.IntegerField(default=0)
    is_required = models.BooleanField(default=True)
    weightage = models.DecimalField(max_digits=3, decimal_places=1, default=1.0, 
                                    help_text='Weightage: 0.5=Low, 1.0=Medium, 1.5=High, 2.0=Critical')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['order', 'id']
        verbose_name = 'Setup Question'
        verbose_name_plural = 'Setup Questions'
    
    def __str__(self):
        return self.question_text[:50]

