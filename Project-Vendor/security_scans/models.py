"""
Security scan models.
"""
from django.db import models
from django.utils import timezone

from vendors.models import Vendor
from users.models import User


class SecurityScan(models.Model):
    """Security scan model."""
    
    SCAN_TYPE_CHOICES = [
        ('quick', 'Quick Scan'),
        ('standard', 'Standard Scan'),
        ('deep', 'Deep Scan'),
        ('asset_discovery', 'Asset Discovery Scan'),
    ]
    
    STATUS_CHOICES = [
        ('queued', 'Queued'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    SEVERITY_CHOICES = [
        ('critical', 'Critical'),
        ('high', 'High'),
        ('medium', 'Medium'),
        ('low', 'Low'),
        ('info', 'Info'),
    ]
    
    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='security_scans'
    )
    scan_type = models.CharField(max_length=20, choices=SCAN_TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='queued')
    risk_score = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)
    progress_percentage = models.IntegerField(default=0)  # 0-100
    current_step = models.CharField(max_length=255, blank=True)  # Current scanning step
    progress_log = models.JSONField(default=list, blank=True)  # List of progress updates
    scan_metadata = models.JSONField(default=dict, blank=True)  # Store subdomains, SSL details, headers, etc.
    initiated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='initiated_scans'
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Archive fields
    is_archived = models.BooleanField(default=False, help_text='True if vendor was deleted and this scan is archived')
    archived_vendor_info = models.JSONField(
        default=dict, 
        blank=True, 
        help_text='Snapshot of vendor information at time of archiving (company_name, cyber_risk_vendor_id, etc.)'
    )
    archived_at = models.DateTimeField(null=True, blank=True, help_text='Timestamp when this scan was archived')
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['vendor', 'status']),
            models.Index(fields=['scan_type', 'created_at']),
            models.Index(fields=['is_archived', 'vendor']),
        ]
    
    def __str__(self):
        vendor_name = self.vendor.company_name if self.vendor else "Unknown Vendor"
        return f"{self.scan_type} scan for {vendor_name} - {self.status}"
    
    @property
    def findings_count(self):
        """Get total findings count."""
        return self.findings.count()
    
    @property
    def critical_findings_count(self):
        """Get critical findings count."""
        return self.findings.filter(severity='critical').count()


class ScanFinding(models.Model):
    """Security scan finding model."""
    
    SEVERITY_CHOICES = [
        ('critical', 'Critical'),
        ('high', 'High'),
        ('medium', 'Medium'),
        ('low', 'Low'),
        ('info', 'Info'),
    ]
    
    scan = models.ForeignKey(
        SecurityScan,
        on_delete=models.CASCADE,
        related_name='findings'
    )
    title = models.CharField(max_length=255)
    description = models.TextField()
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES)
    evidence = models.TextField(blank=True)
    cwe_reference = models.CharField(max_length=50, blank=True)
    scanner = models.CharField(max_length=50, blank=True)  # 'nmap' or 'zap'
    remediation = models.TextField(blank=True, help_text='Solution/remediation steps for this finding')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-severity', 'id']
        indexes = [
            models.Index(fields=['scan', 'severity']),
        ]
    
    def __str__(self):
        return f"{self.severity.upper()}: {self.title}"

