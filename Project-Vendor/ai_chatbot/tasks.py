"""
Celery tasks for AI template generation.
"""
from celery import shared_task
import logging
from django.db import transaction
from organizations.models import Organization
from vendors.models import Vendor
from .services.template_generator_service import AITemplateGeneratorService

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def generate_ai_template_task(
    self,
    template_name: str,
    vendor_id: int,
    framework: str,
    category: str,
    organization_id: int,
    domain: str = '',
    control: str = '',
    additional_context: str = '',
    user_id: int = None,
    template_id: int = None
):
    """
    Async task to generate AI template.
    
    Args:
        template_name: Name for the template
        vendor_id: ID of the vendor
        framework: Framework for the template
        category: Category for the template
        organization_id: ID of the organization
        domain: Optional domain filter
        control: Optional control filter
        additional_context: Optional additional context
        user_id: ID of user who initiated the task
        template_id: ID of placeholder template to update
    
    Returns:
        Dict with task result containing template_data or error
    """
    from question_templates.models import QuestionTemplate, Question
    from django.utils import timezone
    
    try:
        logger.info(f"🚀 [Celery Task] Starting AI template generation: '{template_name}'")
        
        # Update progress: Starting
        if template_id:
            try:
                placeholder = QuestionTemplate.objects.get(id=template_id)
                placeholder.generation_status = 'generating'
                placeholder.description = 'AI generation in progress... (0%)'
                placeholder.save()
                self.update_state(state='PROGRESS', meta={'progress': 0, 'message': 'Starting generation...'})
            except QuestionTemplate.DoesNotExist:
                logger.warning(f"Placeholder template {template_id} not found")
        
        # Get organization
        try:
            organization = Organization.objects.get(id=organization_id)
        except Organization.DoesNotExist:
            error_msg = f"Organization with ID {organization_id} not found"
            logger.error(f"❌ [Celery Task] {error_msg}")
            if template_id:
                try:
                    placeholder = QuestionTemplate.objects.get(id=template_id)
                    placeholder.generation_status = 'failed'
                    placeholder.description = f'Generation failed: {error_msg}'
                    placeholder.save()
                except:
                    pass
            return {
                'status': 'error',
                'error': error_msg
            }
        
        # Update progress: Fetching data (20%)
        if template_id:
            try:
                placeholder = QuestionTemplate.objects.get(id=template_id)
                placeholder.description = 'AI generation in progress... (20%) - Fetching reference data'
                placeholder.save()
                self.update_state(state='PROGRESS', meta={'progress': 20, 'message': 'Fetching reference data...'})
            except:
                pass
        
        # Generate template
        service = AITemplateGeneratorService()
        template_data = service.generate_template(
            template_name=template_name,
            vendor_id=vendor_id,
            framework=framework,
            category=category,
            domain=domain,
            control=control,
            organization=organization,
            additional_context=additional_context
        )
        
        # Update progress: Processing AI (60%)
        if template_id:
            try:
                placeholder = QuestionTemplate.objects.get(id=template_id)
                placeholder.description = 'AI generation in progress... (60%) - Processing with AI'
                placeholder.save()
                self.update_state(state='PROGRESS', meta={'progress': 60, 'message': 'Processing with AI...'})
            except:
                pass
        
        # Update progress: Saving (80%)
        if template_id:
            try:
                placeholder = QuestionTemplate.objects.get(id=template_id)
                placeholder.description = 'AI generation in progress... (80%) - Saving template'
                placeholder.save()
                self.update_state(state='PROGRESS', meta={'progress': 80, 'message': 'Saving template...'})
            except:
                pass
        
        # Update the placeholder template with actual data
        if template_id:
            try:
                placeholder = QuestionTemplate.objects.get(id=template_id)
                
                # Delete old questions if any
                placeholder.questions.all().delete()
                
                # Update template
                placeholder.name = template_data['name']
                placeholder.description = template_data.get('description', '')
                placeholder.framework = template_data.get('framework', framework)
                placeholder.category = template_data.get('category', category)
                placeholder.is_active = True
                placeholder.generation_status = 'completed'
                placeholder.generation_task_id = None  # Clear task ID
                placeholder.save()
                
                # Create questions
                for q_data in template_data['questions']:
                    Question.objects.create(
                        template=placeholder,
                        question_text=q_data['question_text'],
                        question_type=q_data['question_type'],
                        domain=q_data.get('domain', ''),
                        control=q_data.get('control', ''),
                        weightage=q_data.get('weightage', 1.0),
                        is_required=q_data.get('is_required', True),
                        order=q_data.get('order', 0)
                    )
                
                logger.info(
                    f"✅ [Celery Task] Template updated successfully: ID {placeholder.id}, "
                    f"'{template_name}' with {len(template_data.get('questions', []))} questions"
                )
            except QuestionTemplate.DoesNotExist:
                logger.error(f"Placeholder template {template_id} not found for update")
            except Exception as e:
                logger.exception(f"Error updating placeholder template: {str(e)}")
        
        logger.info(
            f"✅ [Celery Task] Template generated successfully: '{template_name}' "
            f"with {len(template_data.get('questions', []))} questions"
        )
        
        return {
            'status': 'success',
            'template': template_data,
            'template_name': template_name,
            'template_id': template_id,
            'questions_count': len(template_data.get('questions', []))
        }
        
    except ValueError as e:
        error_msg = str(e)
        logger.error(f"❌ [Celery Task] Validation error: {error_msg}")
        
        # Update placeholder with error
        if template_id:
            try:
                from question_templates.models import QuestionTemplate
                placeholder = QuestionTemplate.objects.get(id=template_id)
                placeholder.generation_status = 'failed'
                placeholder.description = f'Generation failed: {error_msg}'
                placeholder.save()
            except:
                pass
        
        return {
            'status': 'error',
            'error': error_msg
        }
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        logger.exception(f"❌ [Celery Task] {error_msg}")
        
        # Update placeholder with error
        if template_id:
            try:
                from question_templates.models import QuestionTemplate
                placeholder = QuestionTemplate.objects.get(id=template_id)
                placeholder.generation_status = 'failed'
                placeholder.description = f'Generation failed: {error_msg}'
                placeholder.save()
            except:
                pass
        
        # Retry on certain errors
        if self.request.retries < self.max_retries:
            logger.info(f"🔄 [Celery Task] Retrying (attempt {self.request.retries + 1}/{self.max_retries})...")
            raise self.retry(exc=e, countdown=60 * (2 ** self.request.retries))
        
        return {
            'status': 'error',
            'error': error_msg
        }

