"""
Assessment models for assessment workflow.
"""
from django.db import models
from django.utils import timezone

from organizations.models import Organization
from vendors.models import Vendor, VendorPOC
from questionnaires.models import Questionnaire
from users.models import User


class Project(models.Model):
    """Assessment project - links vendors and questionnaires to a named project."""
    name = models.CharField(max_length=255)
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='assessment_projects'
    )
    description = models.TextField(blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(fields=['organization', 'name'], name='unique_project_name_per_org')
        ]

    def __str__(self):
        return f"{self.name} ({self.organization.name})"


class Assessment(models.Model):
    """Assessment model for vendor responses."""
    
    STATUS_CHOICES = [
        ('submitted', 'Submitted'),
        ('in_review', 'In Review'),
        ('pending_clarification', 'Pending Clarification'),
        ('completed', 'Completed'),
    ]
    
    APPROVAL_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('approved_with_controls', 'Approved with Compensating Controls'),
        ('rejected', 'Rejected'),
        ('escalated', 'Escalated'),
    ]
    
    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name='assessments'
    )
    questionnaire = models.OneToOneField(
        Questionnaire,
        on_delete=models.CASCADE,
        related_name='assessment'
    )
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default='submitted')
    approval_status = models.CharField(max_length=30, choices=APPROVAL_STATUS_CHOICES, default='pending')
    risk_score = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    compliance_score = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    reviewer = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_assessments'
    )
    reviewer_notes = models.TextField(blank=True)
    approval_notes = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    next_reassessment_date = models.DateField(null=True, blank=True)
    reassessment_interval_months = models.PositiveSmallIntegerField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['vendor', 'status']),
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['vendor', '-updated_at']),
            models.Index(fields=['reviewer', 'status']),
        ]
    
    def __str__(self):
        return f"Assessment for {self.vendor.company_name} - {self.questionnaire.title}"

