"""
Serializers for assessments app.
"""
from rest_framework import serializers
from .models import Assessment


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
            'approved_at', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'risk_score', 'compliance_score', 'submitted_at',
            'reviewed_at', 'approved_at', 'created_at', 'updated_at'
        ]

