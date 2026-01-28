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


class QuestionnaireSerializer(serializers.ModelSerializer):
    """Serializer for Questionnaire."""
    vendor_name = serializers.SerializerMethodField()
    questions = QuestionnaireQuestionSerializer(many=True, read_only=True)
    responses = QuestionnaireResponseSerializer(many=True, read_only=True)
    completion_percentage = serializers.IntegerField(read_only=True)
    questions_count = serializers.IntegerField(source='questions.count', read_only=True)
    responses_count = serializers.IntegerField(source='responses.count', read_only=True)
    deadline = serializers.DateTimeField(required=False, allow_null=True)
    
    def get_vendor_name(self, obj):
        """Get vendor name from vendor or archived vendor info."""
        if obj.vendor:
            return obj.vendor.company_name
        elif obj.archived_vendor_info:
            return obj.archived_vendor_info.get('company_name', 'Unknown Vendor')
        return 'Unknown Vendor'
    
    class Meta:
        model = Questionnaire
        fields = [
            'id', 'vendor', 'vendor_name', 'title', 'project_name', 'description',
            'status', 'access_token', 'deadline', 'sent_at',
            'completed_at', 'completion_percentage',
            'questions', 'responses', 'questions_count', 'responses_count',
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
    project_name = serializers.CharField()
    description = serializers.CharField(required=False, allow_blank=True)
    deadline = serializers.DateTimeField(required=False, allow_null=True)
    template_ids = serializers.ListField(
        child=serializers.IntegerField(),
        min_length=1
    )

