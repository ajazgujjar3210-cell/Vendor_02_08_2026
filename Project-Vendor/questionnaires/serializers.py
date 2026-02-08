"""
Serializers for questionnaires app.
"""
from rest_framework import serializers
from django.conf import settings
from .models import Questionnaire, QuestionnaireQuestion, QuestionnaireResponse, QuestionnaireResponseFile


class QuestionnaireQuestionSerializer(serializers.ModelSerializer):
    """Serializer for QuestionnaireQuestion."""
    question_text = serializers.CharField(source='question.question_text', read_only=True)
    question_type = serializers.CharField(source='question.question_type', read_only=True)
    category = serializers.CharField(source='question.category', read_only=True)
    is_required = serializers.BooleanField(source='question.is_required', read_only=True)
    
    class Meta:
        model = QuestionnaireQuestion
        fields = [
            'id', 'question', 'question_text', 'question_type',
            'category', 'is_required', 'order'
        ]


class QuestionnaireResponseFileSerializer(serializers.ModelSerializer):
    """Serializer for QuestionnaireResponseFile."""
    file_url = serializers.SerializerMethodField()
    file_size_display = serializers.CharField(read_only=True)
    
    class Meta:
        model = QuestionnaireResponseFile
        fields = [
            'id', 'file_url', 'original_filename', 'file_size',
            'file_size_display', 'mime_type', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'file_url', 'file_size', 'file_size_display', 
                          'mime_type', 'created_at', 'updated_at']
    
    def get_file_url(self, obj):
        """Get file URL for download."""
        if obj.file:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.file.url)
            return obj.file.url
        return None


class QuestionnaireResponseSerializer(serializers.ModelSerializer):
    """Serializer for QuestionnaireResponse."""
    files = QuestionnaireResponseFileSerializer(many=True, read_only=True)
    file_count = serializers.IntegerField(read_only=True)
    
    class Meta:
        model = QuestionnaireResponse
        fields = [
            'id', 'question', 'answer', 'evidence',
            'notes', 'files', 'file_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at', 'files', 'file_count']


class QuestionnaireAssessmentSummarySerializer(serializers.Serializer):
    """Read-only summary of linked assessment for questionnaire detail."""
    id = serializers.IntegerField(read_only=True)
    approval_status = serializers.CharField(read_only=True)
    next_reassessment_date = serializers.DateField(read_only=True, allow_null=True)
    reassessment_interval_months = serializers.IntegerField(read_only=True, allow_null=True)
    project_name = serializers.CharField(read_only=True, allow_blank=True)


class QuestionnaireSerializer(serializers.ModelSerializer):
    """Serializer for Questionnaire."""
    vendor_name = serializers.SerializerMethodField()
    project_id = serializers.SerializerMethodField()
    project_display_name = serializers.SerializerMethodField()
    assessment = serializers.SerializerMethodField()
    questions = QuestionnaireQuestionSerializer(many=True, read_only=True)
    responses = QuestionnaireResponseSerializer(many=True, read_only=True)
    completion_percentage = serializers.IntegerField(read_only=True)
    questions_count = serializers.IntegerField(source='questions.count', read_only=True)
    responses_count = serializers.IntegerField(source='responses.count', read_only=True)
    deadline = serializers.DateTimeField(required=False, allow_null=True)
    contact_email = serializers.EmailField(required=False, allow_null=True, allow_blank=True)
    
    def get_assessment(self, obj):
        """Nested read-only assessment for questionnaire detail (id, approval_status, reassessment fields, project_name)."""
        assessment = getattr(obj, 'assessment', None)
        if assessment is None:
            return None
        project_name = obj.project.name if obj.project_id else (obj.project_name or '')
        return {
            'id': assessment.id,
            'approval_status': assessment.approval_status,
            'next_reassessment_date': assessment.next_reassessment_date,
            'reassessment_interval_months': assessment.reassessment_interval_months,
            'project_name': project_name,
        }
    
    def get_vendor_name(self, obj):
        """Get vendor name from vendor or archived vendor info."""
        if obj.vendor:
            return obj.vendor.company_name
        elif obj.archived_vendor_info:
            return obj.archived_vendor_info.get('company_name', 'Unknown Vendor')
        return 'Unknown Vendor'
    
    def get_project_id(self, obj):
        """Get project id when project FK is set."""
        return obj.project_id if obj.project_id else None
    
    def get_project_display_name(self, obj):
        """Display project name from project FK or project_name."""
        if obj.project:
            return obj.project.name
        return obj.project_name or ''
    
    class Meta:
        model = Questionnaire
        fields = [
            'id', 'vendor', 'vendor_name', 'title', 'project_id', 'project_display_name', 'project_name', 'description',
            'assessment_type', 'assessment_scope',
            'status', 'access_token', 'deadline', 'contact_email', 'sent_at',
            'completed_at', 'completion_percentage',
            'assessment', 'questions', 'responses', 'questions_count', 'responses_count',
            'created_at', 'updated_at', 'is_archived', 'archived_vendor_info', 'archived_at'
        ]
        read_only_fields = [
            'access_token', 'status', 'sent_at', 'completed_at',
            'completion_percentage', 'created_at', 'updated_at',
            'is_archived', 'archived_vendor_info', 'archived_at'
        ]
    
    def to_representation(self, instance):
        """Override to check deadline and update status if expired."""
        from django.utils import timezone
        
        # Check if deadline has passed and status is not completed/declined
        if (instance.deadline and 
            instance.deadline < timezone.now() and 
            instance.status not in ['completed', 'declined', 'expired']):
            # Update status to expired
            instance.status = 'expired'
            instance.save(update_fields=['status'])
        
        return super().to_representation(instance)


class QuestionnaireCreateSerializer(serializers.Serializer):
    """Serializer for creating questionnaires."""
    vendor_id = serializers.IntegerField()
    title = serializers.CharField()
    project_id = serializers.IntegerField(required=False, allow_null=True)
    project_name = serializers.CharField(required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)
    assessment_type = serializers.ChoiceField(
        choices=Questionnaire.ASSESSMENT_TYPE_CHOICES,
        required=False,
        allow_blank=True
    )
    assessment_scope = serializers.ListField(
        child=serializers.ChoiceField(choices=Questionnaire.ASSESSMENT_SCOPE_CHOICES),
        required=False,
        allow_empty=True
    )
    deadline = serializers.DateTimeField(required=False, allow_null=True)
    contact_email = serializers.EmailField(required=False, allow_blank=True, allow_null=True)
    template_ids = serializers.ListField(
        child=serializers.IntegerField(),
        min_length=1
    )

