"""
Admin configuration for notifications app.
"""
from django.contrib import admin
from .models import EmailTemplate, EmailLog


@admin.register(EmailTemplate)
class EmailTemplateAdmin(admin.ModelAdmin):
    """Admin for EmailTemplate."""
    list_display = ['name', 'email_type', 'is_active', 'created_at']
    list_filter = ['email_type', 'is_active', 'created_at']
    search_fields = ['name', 'subject']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(EmailLog)
class EmailLogAdmin(admin.ModelAdmin):
    """Admin for EmailLog."""
    list_display = ['recipient_email', 'email_type', 'status', 'sent_at', 'created_at']
    list_filter = ['email_type', 'status', 'created_at']
    search_fields = ['recipient_email', 'subject']
    readonly_fields = ['created_at', 'sent_at']
    date_hierarchy = 'created_at'

