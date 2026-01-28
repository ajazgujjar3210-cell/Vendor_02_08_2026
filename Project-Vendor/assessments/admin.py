"""
Admin configuration for assessments app.
"""
from django.contrib import admin
from .models import Assessment


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    """Admin for Assessment."""
    list_display = [
        'vendor', 'questionnaire', 'status', 'approval_status',
        'risk_score', 'compliance_score', 'created_at'
    ]
    list_filter = ['status', 'approval_status', 'created_at']
    search_fields = ['vendor__company_name', 'questionnaire__title']

