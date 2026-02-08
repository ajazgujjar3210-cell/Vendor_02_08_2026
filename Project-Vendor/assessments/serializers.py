"""
Serializers for assessments app.
"""
from rest_framework import serializers
from .models import Assessment, Project


class ProjectCreateSerializer(serializers.Serializer):
    """Serializer for creating a Project (name, optional description, optional vendor_id to link)."""
    name = serializers.CharField(max_length=255, trim_whitespace=True)
    description = serializers.CharField(required=False, allow_blank=True, default='')
    vendor_id = serializers.IntegerField(required=False, allow_null=True)


class AssessmentSerializer(serializers.ModelSerializer):
    """Serializer for Assessment."""
    vendor_name = serializers.CharField(source='vendor.company_name', read_only=True)
    questionnaire_title = serializers.CharField(source='questionnaire.title', read_only=True)
    reviewer_name = serializers.CharField(source='reviewer.get_full_name', read_only=True)
    
    class Meta:
        model = Assessment
        fields = [
            'id', 'vendor', 'vendor_name', 'questionnaire',
            'questionnaire_title', 'status',
            'approval_status', 'risk_score', 'compliance_score',
            'reviewer', 'reviewer_name', 'reviewer_notes',
            'approval_notes', 'submitted_at', 'reviewed_at',
            'approved_at', 'next_reassessment_date', 'reassessment_interval_months',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'risk_score', 'compliance_score', 'submitted_at',
            'reviewed_at', 'approved_at', 'created_at', 'updated_at'
        ]

