"""
Admin configuration for questionnaires app.
"""
from django.contrib import admin
from .models import Questionnaire, QuestionnaireQuestion, QuestionnaireResponse, QuestionnaireResponseFile


class QuestionnaireQuestionInline(admin.TabularInline):
    """Inline admin for QuestionnaireQuestion."""
    model = QuestionnaireQuestion
    extra = 0


class QuestionnaireResponseInline(admin.TabularInline):
    """Inline admin for QuestionnaireResponse."""
    model = QuestionnaireResponse
    extra = 0
    readonly_fields = ['created_at', 'updated_at']


@admin.register(Questionnaire)
class QuestionnaireAdmin(admin.ModelAdmin):
    """Admin for Questionnaire."""
    list_display = ['title', 'vendor', 'status', 'completion_percentage', 'created_at']
    list_filter = ['status', 'created_at']
    search_fields = ['title', 'vendor__company_name']
    readonly_fields = ['access_token', 'completion_percentage', 'created_at', 'updated_at']
    inlines = [QuestionnaireQuestionInline, QuestionnaireResponseInline]


@admin.register(QuestionnaireQuestion)
class QuestionnaireQuestionAdmin(admin.ModelAdmin):
    """Admin for QuestionnaireQuestion."""
    list_display = ['questionnaire', 'question', 'order']
    list_filter = ['questionnaire']


class QuestionnaireResponseFileInline(admin.TabularInline):
    """Inline admin for QuestionnaireResponseFile."""
    model = QuestionnaireResponseFile
    extra = 0
    readonly_fields = ['file_size', 'file_size_display', 'mime_type', 'created_at', 'updated_at']
    fields = ['file', 'original_filename', 'file_size', 'file_size_display', 'mime_type', 'created_at']


@admin.register(QuestionnaireResponse)
class QuestionnaireResponseAdmin(admin.ModelAdmin):
    """Admin for QuestionnaireResponse."""
    list_display = ['questionnaire', 'question', 'answer', 'file_count', 'created_at']
    list_filter = ['questionnaire', 'created_at']
    inlines = [QuestionnaireResponseFileInline]
    
    def file_count(self, obj):
        """Display count of attached files."""
        return obj.file_count
    file_count.short_description = 'Files'


@admin.register(QuestionnaireResponseFile)
class QuestionnaireResponseFileAdmin(admin.ModelAdmin):
    """Admin for QuestionnaireResponseFile."""
    list_display = ['original_filename', 'response', 'file_size_display', 'mime_type', 'created_at']
    list_filter = ['created_at', 'mime_type']
    search_fields = ['original_filename', 'response__questionnaire__title']
    readonly_fields = ['file_size', 'file_size_display', 'mime_type', 'created_at', 'updated_at']

