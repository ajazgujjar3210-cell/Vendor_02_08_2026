"""
Serializers for security_scans app.
"""
from rest_framework import serializers
from .models import SecurityScan, ScanFinding


class ScanFindingSerializer(serializers.ModelSerializer):
    """Serializer for ScanFinding."""
    
    class Meta:
        model = ScanFinding
        fields = [
            'id', 'title', 'description', 'severity',
            'evidence', 'cwe_reference', 'scanner', 'remediation', 'created_at'
        ]
        read_only_fields = ['created_at']


class SecurityScanSerializer(serializers.ModelSerializer):
    """Serializer for SecurityScan."""
    vendor_name = serializers.SerializerMethodField()
    target_url = serializers.SerializerMethodField()
    findings = serializers.SerializerMethodField()
    findings_count = serializers.SerializerMethodField()
    critical_findings_count = serializers.IntegerField(read_only=True)
    progress_percentage = serializers.IntegerField(read_only=True)
    current_step = serializers.CharField(read_only=True)
    progress_log = serializers.JSONField(read_only=True)
    scan_metadata = serializers.JSONField(read_only=True)
    
    def get_vendor_name(self, obj):
        """Get vendor name from vendor or archived vendor info."""
        if obj.vendor:
            return obj.vendor.company_name
        elif obj.archived_vendor_info:
            return obj.archived_vendor_info.get('company_name', 'Unknown Vendor')
        return 'Unknown Vendor'
    
    def get_target_url(self, obj):
        """Get target URL from vendor's company_website or domain_name, or archived vendor info."""
        if obj.vendor:
            return obj.vendor.company_website or obj.vendor.domain_name or ''
        elif obj.archived_vendor_info:
            return obj.archived_vendor_info.get('company_website') or obj.archived_vendor_info.get('domain_name', '')
        return ''
    
    def get_findings(self, obj):
        """Get findings excluding ZAP error/skipped findings."""
        # Exclude ZAP-related error findings
        findings = obj.findings.all().exclude(
            scanner='zap'
        ).exclude(
            title__icontains='ZAP'
        ).exclude(
            title__icontains='Scan Error'
        ).exclude(
            description__icontains='ZAP scan failed'
        )
        return ScanFindingSerializer(findings, many=True).data
    
    def get_findings_count(self, obj):
        """Get count of findings excluding ZAP error/skipped findings."""
        return obj.findings.all().exclude(
            scanner='zap'
        ).exclude(
            title__icontains='ZAP'
        ).exclude(
            title__icontains='Scan Error'
        ).exclude(
            description__icontains='ZAP scan failed'
        ).count()
    
    class Meta:
        model = SecurityScan
        fields = [
            'id', 'vendor', 'vendor_name', 'target_url', 'scan_type', 'status',
            'risk_score', 'findings', 'findings_count',
            'critical_findings_count', 'progress_percentage', 'current_step',
            'progress_log', 'scan_metadata', 'initiated_by',
            'started_at', 'completed_at', 'created_at', 'updated_at',
            'is_archived', 'archived_vendor_info', 'archived_at'
        ]
        read_only_fields = [
            'status', 'risk_score', 'started_at', 'completed_at',
            'created_at', 'updated_at', 'is_archived', 'archived_vendor_info', 'archived_at'
        ]

