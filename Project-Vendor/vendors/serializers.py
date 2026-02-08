"""
Serializers for vendors app.
"""
from rest_framework import serializers
from .models import Vendor, VendorPOC, VendorFieldSettings


class OptionalChoiceField(serializers.ChoiceField):
    """ChoiceField that allows empty string for optional fields."""
    
    def to_internal_value(self, data):
        """Allow empty string for optional choice fields."""
        if data == '' or data is None:
            return ''
        return super().to_internal_value(data)


class VendorPOCSerializer(serializers.ModelSerializer):
    """Serializer for VendorPOC."""
    vendor_id = serializers.IntegerField(write_only=True, required=False)
    
    class Meta:
        model = VendorPOC
        fields = [
            'id', 'vendor_id', 'name', 'email', 'phone', 'title',
            'is_primary', 'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class VendorSerializer(serializers.ModelSerializer):
    """Serializer for Vendor."""
    pocs = VendorPOCSerializer(many=True, read_only=True)
    poc_count = serializers.IntegerField(source='pocs.count', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    assessment_deadline = serializers.DateTimeField(required=False, allow_null=True)
    questionnaire_status = serializers.SerializerMethodField()
    questionnaire_risk_score = serializers.SerializerMethodField()
    questionnaire_compliance_score = serializers.SerializerMethodField()
    approval_status = serializers.SerializerMethodField()
    latest_assessment_id = serializers.SerializerMethodField()
    can_approve_reject = serializers.SerializerMethodField()
    
    def get_questionnaire_status(self, obj):
        """Get status from latest questionnaire."""
        from questionnaires.models import Questionnaire
        latest_questionnaire = Questionnaire.objects.filter(
            vendor=obj,
            is_archived=False
        ).order_by('-updated_at', '-created_at').first()
        
        if latest_questionnaire:
            return latest_questionnaire.status
        return obj.status  # Fallback to vendor's own status
    
    def get_questionnaire_risk_score(self, obj):
        """Get risk score from latest completed assessment (which comes from questionnaire)."""
        from assessments.models import Assessment
        from questionnaires.models import Questionnaire
        
        # Get latest questionnaire status
        latest_questionnaire = Questionnaire.objects.filter(
            vendor=obj,
            is_archived=False
        ).order_by('-updated_at', '-created_at').first()
        
        questionnaire_status = latest_questionnaire.status if latest_questionnaire else obj.status
        
        # Check if this is a first-time assessment (no completed assessment exists)
        has_completed_assessment = Assessment.objects.filter(
            vendor=obj,
            status='completed'
        ).exists()
        
        # If in_progress and no completed assessment (first-time), return None
        if questionnaire_status == 'in_progress' and not has_completed_assessment:
            return None
        
        # If expired/overdue, return None for risk score
        if questionnaire_status == 'expired':
            return None
        
        # Get latest COMPLETED assessment (not just latest assessment)
        # This ensures previous scores remain visible even when new assessment starts
        latest_completed_assessment = Assessment.objects.filter(
            vendor=obj,
            status='completed'
        ).order_by('-updated_at', '-created_at').first()
        
        if latest_completed_assessment and latest_completed_assessment.risk_score is not None:
            return float(latest_completed_assessment.risk_score)
        
        # Fallback to vendor's own risk score
        return float(obj.risk_score) if obj.risk_score is not None else 0.0
    
    project_ids = serializers.SerializerMethodField()
    projects_detail = serializers.SerializerMethodField()
    display_project_name = serializers.SerializerMethodField()

    def get_project_ids(self, obj):
        """Return list of project IDs from projects_m2m."""
        return list(obj.projects_m2m.values_list('id', flat=True))

    def get_projects_detail(self, obj):
        """Return list of {id, name} from projects_m2m."""
        return [{'id': p.id, 'name': p.name} for p in obj.projects_m2m.all()]

    def get_display_project_name(self, obj):
        """Project name to show in list: from projects_m2m, else latest questionnaire's project, else vendor.project_name."""
        detail = self.get_projects_detail(obj)
        if detail:
            return detail[0]['name']
        from questionnaires.models import Questionnaire
        latest_q = Questionnaire.objects.filter(
            vendor=obj, is_archived=False
        ).select_related('project').order_by('-updated_at', '-created_at').first()
        if latest_q and latest_q.project_id:
            return latest_q.project.name
        return obj.project_name or ''

    def get_questionnaire_compliance_score(self, obj):
        """Get compliance score from latest completed assessment (which comes from questionnaire)."""
        from assessments.models import Assessment
        from questionnaires.models import Questionnaire
        
        # Get latest questionnaire status
        latest_questionnaire = Questionnaire.objects.filter(
            vendor=obj,
            is_archived=False
        ).order_by('-updated_at', '-created_at').first()
        
        questionnaire_status = latest_questionnaire.status if latest_questionnaire else obj.status
        
        # Check if this is a first-time assessment (no completed assessment exists)
        has_completed_assessment = Assessment.objects.filter(
            vendor=obj,
            status='completed'
        ).exists()
        
        # If in_progress and no completed assessment (first-time), return None
        if questionnaire_status == 'in_progress' and not has_completed_assessment:
            return None
        
        # If expired/overdue, return None for compliance score
        if questionnaire_status == 'expired':
            return None
        
        # Get latest COMPLETED assessment (not just latest assessment)
        # This ensures previous scores remain visible even when new assessment starts
        latest_completed_assessment = Assessment.objects.filter(
            vendor=obj,
            status='completed'
        ).order_by('-updated_at', '-created_at').first()
        
        if latest_completed_assessment and latest_completed_assessment.compliance_score is not None:
            return float(latest_completed_assessment.compliance_score)
        
        # Fallback to vendor's own compliance score
        return float(obj.compliance_score) if obj.compliance_score is not None else 0.0
    
    def get_approval_status(self, obj):
        """Get assessment approval status (pending, approved, rejected, etc.) from latest assessment."""
        from assessments.models import Assessment
        latest = Assessment.objects.filter(vendor=obj).order_by('-updated_at', '-created_at').first()
        return latest.approval_status if latest else None
    
    def get_latest_assessment_id(self, obj):
        """Get latest assessment id for this vendor (for approve/reject API)."""
        from assessments.models import Assessment
        latest = Assessment.objects.filter(vendor=obj).order_by('-updated_at', '-created_at').first()
        return latest.id if latest else None
    
    def get_can_approve_reject(self, obj):
        """True when vendor has an assessment with questionnaire completed/expired and approval_status pending."""
        from assessments.models import Assessment
        from questionnaires.models import Questionnaire
        latest_assessment = Assessment.objects.filter(
            vendor=obj
        ).select_related('questionnaire').order_by('-updated_at', '-created_at').first()
        if not latest_assessment:
            return False
        q = latest_assessment.questionnaire
        if q.status not in ('completed', 'expired'):
            return False
        return latest_assessment.approval_status == 'pending'
    
    class Meta:
        model = Vendor
        fields = [
            'id', 'company_name', 'domain_name', 'company_website',
            'contact_person_name', 'contact_person_email',
            'project_name', 'projects', 'project_ids', 'projects_detail', 'display_project_name',
            'project_category', 'custom_category',
            'country_of_operation', 'industry_category', 'ownership_type',
            'hosting_locations', 'assessment_deadline',
            'cyber_risk_vendor_id', 'status', 'risk_level',
            'risk_score', 'compliance_score',
            'questionnaire_status', 'questionnaire_risk_score', 'questionnaire_compliance_score',
            'approval_status', 'latest_assessment_id', 'can_approve_reject',
            'pocs', 'poc_count', 'created_by_name',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'cyber_risk_vendor_id', 'created_at', 'updated_at',
            'risk_score', 'compliance_score',
            'questionnaire_status', 'questionnaire_risk_score', 'questionnaire_compliance_score',
            'approval_status', 'latest_assessment_id', 'can_approve_reject'
        ]


class VendorFieldSettingsSerializer(serializers.ModelSerializer):
    """Serializer for Vendor Field Settings."""
    organization_name = serializers.CharField(source='organization.name', read_only=True)
    
    class Meta:
        model = VendorFieldSettings
        fields = [
            'id', 'organization', 'organization_name',
            'field_requirements', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'organization', 'created_at', 'updated_at']


class VendorCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating vendors with dynamic validation."""
    assessment_deadline = serializers.DateTimeField(required=False, allow_null=True)
    project_ids = serializers.ListField(child=serializers.IntegerField(), required=False, allow_empty=True)
    projects = serializers.ListField(child=serializers.CharField(), required=False, allow_empty=True)
    project_name = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = Vendor
        fields = [
            'company_name', 'domain_name', 'company_website',
            'contact_person_name', 'contact_person_email',
            'project_name', 'projects', 'project_ids',
            'project_category', 'custom_category',
            'country_of_operation', 'industry_category', 'ownership_type',
            'hosting_locations', 'assessment_deadline'
        ]
    
    def __init__(self, *args, **kwargs):
        """Dynamically set field requirements based on organization settings."""
        super().__init__(*args, **kwargs)
        
        # Get organization from context
        organization = self.context.get('organization')
        if organization:
            # Get or create vendor field settings
            try:
                settings = VendorFieldSettings.objects.get(organization=organization)
            except VendorFieldSettings.DoesNotExist:
                settings = VendorFieldSettings.objects.create(organization=organization)
            
            field_requirements = settings.field_requirements
            
            # Dynamically set required/optional for each field (project_name always optional)
            for field_name, is_required in field_requirements.items():
                if field_name == 'project_name':
                    continue  # project_name always optional, skip
                if field_name in self.fields:
                    # Set required status
                    self.fields[field_name].required = is_required
                    self.fields[field_name].allow_blank = not is_required
                    
                    # For URLField and EmailField, also set allow_null
                    if hasattr(self.fields[field_name], 'allow_null'):
                        self.fields[field_name].allow_null = not is_required
                    
                    # For choice fields, allow empty string if optional
                    if isinstance(self.fields[field_name], serializers.ChoiceField):
                        if not is_required:
                            self.fields[field_name].allow_blank = True
                            # Replace with OptionalChoiceField to allow empty strings
                            original_field = self.fields[field_name]
                            self.fields[field_name] = OptionalChoiceField(
                                choices=original_field.choices,
                                required=False,
                                allow_blank=True
                            )
    
    def validate(self, attrs):
        """Validate fields based on organization's field requirements."""
        # Get organization from context (set in view)
        organization = self.context.get('organization')
        if not organization:
            # If no organization in context, use default validation
            return attrs
        
        # Get or create vendor field settings for organization
        try:
            settings = VendorFieldSettings.objects.get(organization=organization)
        except VendorFieldSettings.DoesNotExist:
            # Create default settings if they don't exist
            settings = VendorFieldSettings.objects.create(
                organization=organization
            )
        
        # Validate each field based on settings (project_name always optional)
        field_requirements = settings.field_requirements
        
        for field_name, is_required in field_requirements.items():
            if field_name == 'project_name':
                continue  # project_name always optional
            field_value = attrs.get(field_name)
            
            if is_required:
                # Check if required field is missing or empty
                if not field_value or (isinstance(field_value, str) and not field_value.strip()):
                    # Handle special case for custom_category
                    if field_name == 'custom_category':
                        # Only required if project_category is 'custom'
                        if attrs.get('project_category') == 'custom':
                            raise serializers.ValidationError({
                                field_name: 'This field is required when project category is "Custom".'
                            })
                    else:
                        raise serializers.ValidationError({
                            field_name: 'This field is required.'
                        })
            else:
                # For optional fields, handle empty values
                # For choice fields, if empty string, convert to None or default
                if field_value == '' or (isinstance(field_value, str) and not field_value.strip()):
                    if field_name in ['industry_category', 'ownership_type', 'project_category']:
                        # For optional choice fields, remove from attrs so model uses default or we handle in service
                        # Actually, we'll keep empty string and handle in service layer
                        pass
                    elif field_name in ['company_website', 'contact_person_email']:
                        # For URL/Email fields, if optional and empty, set to empty string
                        attrs[field_name] = ''
                    else:
                        # For text fields, empty string is fine
                        attrs[field_name] = ''
        
        return attrs

