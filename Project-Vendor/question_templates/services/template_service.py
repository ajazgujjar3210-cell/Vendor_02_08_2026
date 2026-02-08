"""
Question template service for business logic.
"""
from typing import Dict, Any, List
from django.db import transaction

from question_templates.models import QuestionTemplate, Question
from organizations.models import Organization
from core.utils.exceptions import ValidationError, NotFoundError


class TemplateService:
    """Service for question template management."""
    
    @staticmethod
    @transaction.atomic
    def create_template(data: Dict[str, Any], organization: Organization = None) -> QuestionTemplate:
        """
        Create a new question template.
        
        Args:
            data: Template data dictionary
            organization: Organization instance (optional)
            
        Returns:
            Created QuestionTemplate instance
        """
        questions_data = data.pop('questions', [])
        
        template = QuestionTemplate.objects.create(
            name=data['name'],
            description=data.get('description', ''),
            category=data['category'],
            framework=data.get('framework', ''),
            scope=data.get('scope', 'organization'),
            organization=organization,
            is_active=data.get('is_active', True)
        )
        
        # Create questions
        for idx, question_data in enumerate(questions_data):
            Question.objects.create(
                template=template,
                question_text=question_data['question_text'],
                question_type=question_data.get('question_type', 'yes_no'),
                category=question_data.get('category', ''),
                domain=question_data.get('domain', ''),
                control=question_data.get('control', ''),
                framework=question_data.get('framework', ''),
                order=question_data.get('order', idx),
                is_required=question_data.get('is_required', True),
                help_text=question_data.get('help_text', ''),
                weightage=question_data.get('weightage', 1.0)
            )
        
        return template
    
    @staticmethod
    @transaction.atomic
    def update_template(template_id: int, data: Dict[str, Any]) -> QuestionTemplate:
        """
        Update a question template.
        
        Args:
            template_id: Template ID
            data: Updated data dictionary
            
        Returns:
            Updated QuestionTemplate instance
        """
        try:
            template = QuestionTemplate.objects.get(id=template_id)
        except QuestionTemplate.DoesNotExist:
            raise NotFoundError(f'Template with id {template_id} not found.')
        
        updatable_fields = ['name', 'description', 'category', 'framework', 'is_active']
        for field in updatable_fields:
            if field in data:
                setattr(template, field, data[field])
        
        template.save()
        return template
    
    @staticmethod
    def get_template(template_id: int) -> QuestionTemplate:
        """
        Get template by ID.
        
        Args:
            template_id: Template ID
            
        Returns:
            QuestionTemplate instance
        """
        try:
            return QuestionTemplate.objects.prefetch_related('questions').get(id=template_id)
        except QuestionTemplate.DoesNotExist:
            raise NotFoundError(f'Template with id {template_id} not found.')

