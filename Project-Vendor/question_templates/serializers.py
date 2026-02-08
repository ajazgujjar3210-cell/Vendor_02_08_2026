"""
Serializers for question_templates app.
"""
from rest_framework import serializers
from .models import QuestionTemplate, Question, SetupQuestion


class QuestionSerializer(serializers.ModelSerializer):
    """Serializer for Question."""
    weightage_display = serializers.SerializerMethodField()
    
    def get_weightage_display(self, obj):
        """Get weightage display name."""
        weightage_map = {
            0.5: 'Low',
            1.0: 'Medium',
            1.5: 'High',
            2.0: 'Critical'
        }
        return weightage_map.get(float(obj.weightage), 'Medium')
    
    class Meta:
        model = Question
        fields = [
            'id', 'question_text', 'question_type', 'category',
            'domain', 'control', 'framework', 'order', 'is_required', 'help_text', 
            'weightage', 'weightage_display', 'created_at'
        ]
        read_only_fields = ['created_at', 'weightage_display']


class QuestionTemplateSerializer(serializers.ModelSerializer):
    """Serializer for QuestionTemplate."""
    questions = QuestionSerializer(many=True, read_only=True)
    question_count = serializers.IntegerField(source='questions.count', read_only=True)
    frameworks = serializers.SerializerMethodField()
    
    class Meta:
        model = QuestionTemplate
        fields = [
            'id', 'name', 'description', 'category', 'framework', 'frameworks',
            'scope', 'organization', 'is_active', 'status', 'questions',
            'question_count', 'generation_status', 'generation_task_id',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at', 'generation_status', 'generation_task_id', 'frameworks']
    
    def get_frameworks(self, obj):
        """Get all unique frameworks from template's questions."""
        # Get frameworks from questions
        question_frameworks = obj.questions.exclude(framework='').exclude(framework__isnull=True).values_list('framework', flat=True).distinct()
        frameworks_list = list(question_frameworks)
        
        # If template has a framework field set, include it
        if obj.framework and obj.framework not in frameworks_list:
            frameworks_list.append(obj.framework)
        
        return frameworks_list
    
    def to_representation(self, instance):
        """Override to make category optional in representation."""
        ret = super().to_representation(instance)
        # Category is still in the model but optional in form
        return ret


class QuestionTemplateCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating question templates."""
    questions = QuestionSerializer(many=True, write_only=True)
    
    class Meta:
        model = QuestionTemplate
        fields = [
            'name', 'description', 'category', 'framework',
            'scope', 'is_active', 'questions'
        ]
    
    def validate(self, data):
        """Make category optional."""
        # Category is optional now - can be blank
        if 'category' in data and data['category'] == '':
            data['category'] = 'custom'  # Set default if empty
        return data


class SetupQuestionSerializer(serializers.ModelSerializer):
    """Serializer for SetupQuestion."""
    weightage_display = serializers.SerializerMethodField()
    
    def get_weightage_display(self, obj):
        """Get weightage display name."""
        weightage_map = {
            0.5: 'Low',
            1.0: 'Medium',
            1.5: 'High',
            2.0: 'Critical'
        }
        return weightage_map.get(float(obj.weightage), 'Medium')
    
    class Meta:
        model = SetupQuestion
        fields = [
            'id', 'question_text', 'question_type', 'category',
            'domain', 'control', 'framework', 'order', 'is_required',
            'weightage', 'weightage_display', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at', 'weightage_display']
    
    def validate(self, data):
        """Make category optional."""
        if 'category' in data and data['category'] == '':
            data['category'] = 'custom'
        return data


class SetupQuestionExportSerializer(serializers.ModelSerializer):
    """Serializer for exporting SetupQuestion to Excel."""
    
    class Meta:
        model = SetupQuestion
        fields = [
            'question_text', 'domain', 'control', 'framework',
            'question_type', 'category', 'is_required', 'weightage', 'order'
        ]


class SetupQuestionImportSerializer(serializers.Serializer):
    """Serializer for importing SetupQuestion from Excel."""
    question_text = serializers.CharField(required=True)
    domain = serializers.CharField(required=False, allow_blank=True)
    control = serializers.CharField(required=False, allow_blank=True)
    framework = serializers.CharField(required=False, allow_blank=True)
    question_type = serializers.CharField(required=False, default='yes_no')
    category = serializers.CharField(required=False, allow_blank=True, default='custom')
    is_required = serializers.BooleanField(required=False, default=True)
    weightage = serializers.DecimalField(max_digits=3, decimal_places=1, required=False, default=1.0)
    order = serializers.IntegerField(required=False, default=0)

