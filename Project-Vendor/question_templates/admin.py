"""
Admin configuration for question_templates app.
"""
from django.contrib import admin
from .models import QuestionTemplate, Question


class QuestionInline(admin.TabularInline):
    """Inline admin for Question."""
    model = Question
    extra = 1


@admin.register(QuestionTemplate)
class QuestionTemplateAdmin(admin.ModelAdmin):
    """Admin for QuestionTemplate."""
    list_display = ['name', 'category', 'framework', 'scope', 'is_active', 'created_at']
    list_filter = ['category', 'framework', 'scope', 'is_active', 'created_at']
    search_fields = ['name', 'description']
    inlines = [QuestionInline]


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    """Admin for Question."""
    list_display = ['question_text', 'template', 'question_type', 'order', 'is_required']
    list_filter = ['question_type', 'template', 'is_required']
    search_fields = ['question_text']

