"""
Admin configuration for security_scans app.
"""
from django.contrib import admin
from .models import SecurityScan, ScanFinding


class ScanFindingInline(admin.TabularInline):
    """Inline admin for ScanFinding."""
    model = ScanFinding
    extra = 0
    readonly_fields = ['created_at']


@admin.register(SecurityScan)
class SecurityScanAdmin(admin.ModelAdmin):
    """Admin for SecurityScan."""
    list_display = [
        'vendor', 'scan_type', 'status', 'risk_score',
        'findings_count', 'created_at'
    ]
    list_filter = ['scan_type', 'status', 'created_at']
    search_fields = ['vendor__company_name']
    readonly_fields = ['started_at', 'completed_at', 'created_at', 'updated_at']
    inlines = [ScanFindingInline]


@admin.register(ScanFinding)
class ScanFindingAdmin(admin.ModelAdmin):
    """Admin for ScanFinding."""
    list_display = ['title', 'scan', 'severity', 'scanner', 'created_at']
    list_filter = ['severity', 'scanner', 'created_at']
    search_fields = ['title', 'description']

