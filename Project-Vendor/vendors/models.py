"""
Vendor models for vendor management.
"""
from django.db import models
from django.utils import timezone
from encrypted_model_fields.fields import EncryptedCharField
from django.core.validators import URLValidator

from organizations.models import Organization
from users.models import User


class Vendor(models.Model):
    """Vendor model for vendor management."""
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('rejected', 'Rejected'),
    ]
    
    RISK_LEVEL_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ]
    
    PROJECT_CATEGORY_CHOICES = [
        ('civil', 'Civil'),
        ('information_security', 'Information Security'),
        ('finance', 'Finance'),
        ('hr', 'HR'),
        ('custom', 'Custom'),
    ]
    
    INDUSTRY_CATEGORY_CHOICES = [
        ('cloud_provider', 'Cloud Provider'),
        ('software_vendor', 'Software Vendor'),
        ('consulting', 'Consulting'),
        ('managed_services', 'Managed Services'),
        ('mssp', 'MSSP (Managed Security Service Provider)'),
        ('other', 'Other'),
    ]
    
    OWNERSHIP_TYPE_CHOICES = [
        ('local', 'Local'),
        ('foreign', 'Foreign'),
        ('joint_venture', 'Joint Venture'),
    ]
    
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name='vendors'
    )
    company_name = models.CharField(max_length=255)
    domain_name = models.CharField(max_length=255)
    company_website = models.URLField(blank=True)
    contact_person_name = models.CharField(max_length=255)
    contact_person_email = EncryptedCharField(max_length=255)
    project_name = models.CharField(max_length=255, blank=True, default='')  # Keep for backward compatibility; optional
    projects = models.JSONField(default=list, blank=True, help_text='List of project names assigned to this vendor')
    projects_m2m = models.ManyToManyField(
        'assessments.Project',
        related_name='vendors',
        blank=True,
        help_text='Projects linked to this vendor'
    )
    project_category = models.CharField(max_length=50, choices=PROJECT_CATEGORY_CHOICES, blank=True)
    custom_category = models.CharField(max_length=255, blank=True)
    country_of_operation = models.CharField(max_length=255)
    industry_category = models.CharField(max_length=50, choices=INDUSTRY_CATEGORY_CHOICES, blank=True)
    ownership_type = models.CharField(max_length=20, choices=OWNERSHIP_TYPE_CHOICES, blank=True)
    hosting_locations = models.TextField(blank=True)
    assessment_deadline = models.DateTimeField(null=True, blank=True)
    
    # Auto-generated fields
    cyber_risk_vendor_id = models.CharField(max_length=50, unique=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    risk_level = models.CharField(max_length=20, choices=RISK_LEVEL_CHOICES, default='low')
    risk_score = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    compliance_score = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    
    # Metadata
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_vendors'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['organization', 'status']),
            models.Index(fields=['cyber_risk_vendor_id']),
            models.Index(fields=['risk_level']),
        ]
    
    def __str__(self):
        return f"{self.company_name} ({self.cyber_risk_vendor_id})"


class VendorPOC(models.Model):
    """Vendor Point of Contact model."""
    
    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name='pocs'
    )
    name = models.CharField(max_length=255)
    email = EncryptedCharField(max_length=255)
    phone = models.CharField(max_length=50, blank=True)
    title = models.CharField(max_length=255, blank=True)
    is_primary = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-is_primary', 'name']
        indexes = [
            models.Index(fields=['vendor', 'is_primary']),
        ]
    
    def __str__(self):
        return f"{self.name} - {self.vendor.company_name}"


def get_default_field_requirements():
    """Default field requirements - all required except optional fields. project_name omitted (always optional)."""
    return {
        'company_name': True,
        'domain_name': True,
        'company_website': True,
        'contact_person_name': True,
        'contact_person_email': True,
        'project_category': True,
        'custom_category': False,
        'country_of_operation': True,
        'industry_category': True,
        'ownership_type': True,
        'hosting_locations': False,
        'assessment_deadline': False,
    }


class VendorFieldSettings(models.Model):
    """Vendor field requirements settings per organization."""
    
    organization = models.OneToOneField(
        Organization,
        on_delete=models.CASCADE,
        related_name='vendor_field_settings'
    )
    field_requirements = models.JSONField(
        default=get_default_field_requirements,
        help_text='Dictionary mapping field names to required (True) or optional (False)'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Vendor Field Settings'
        verbose_name_plural = 'Vendor Field Settings'
        ordering = ['-updated_at']
    
    def __str__(self):
        return f"Vendor Field Settings - {self.organization.name}"
    
    def get_field_requirement(self, field_name: str) -> bool:
        """Get requirement status for a specific field."""
        return self.field_requirements.get(field_name, True)  # Default to required if not found
    
    def set_field_requirement(self, field_name: str, required: bool):
        """Set requirement status for a specific field."""
        self.field_requirements[field_name] = required
        self.save(update_fields=['field_requirements', 'updated_at'])
