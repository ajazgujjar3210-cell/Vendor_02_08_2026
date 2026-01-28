"""
Admin configuration for vendors app.
"""
from django.contrib import admin
from .models import Vendor, VendorPOC


class VendorPOCInline(admin.TabularInline):
    """Inline admin for VendorPOC."""
    model = VendorPOC
    extra = 1


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    """Admin for Vendor."""
    list_display = [
        'company_name', 'cyber_risk_vendor_id', 'status',
        'risk_level', 'organization', 'created_at'
    ]
    list_filter = ['status', 'risk_level', 'organization', 'created_at']
    search_fields = ['company_name', 'domain_name', 'cyber_risk_vendor_id']
    readonly_fields = ['cyber_risk_vendor_id', 'created_at', 'updated_at']
    inlines = [VendorPOCInline]


@admin.register(VendorPOC)
class VendorPOCAdmin(admin.ModelAdmin):
    """Admin for VendorPOC."""
    list_display = ['name', 'email', 'vendor', 'is_primary', 'is_active']
    list_filter = ['is_primary', 'is_active', 'vendor']
    search_fields = ['name', 'email']

