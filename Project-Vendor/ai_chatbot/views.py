"""
AI Chatbot views for template generation.
"""
import logging
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
from organizations.models import Organization
from question_templates.models import QuestionTemplate

from .services.template_generator_service import AITemplateGeneratorService
from .tasks import generate_ai_template_task

logger = logging.getLogger(__name__)


class AITemplateGeneratorView(APIView):
    """API view for generating templates using AI."""
    
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        """
        Generate a template using AI.
        
        Request body:
        {
            "template_name": "ISO 27001 Security Assessment",
            "vendor_id": 1,
            "framework": "iso27001",
            "category": "information_security",
            "domain": "Access Control",
            "control": "AC-1",
            "additional_context": "Optional additional context"
        }
        """
        try:
            # Get user's organization
            user = request.user
            if not hasattr(user, 'organization') or not user.organization:
                return Response(
                    {'error': 'User must belong to an organization'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            organization = user.organization
            
            # Validate request data
            template_name = request.data.get('template_name', '')
            vendor_id = request.data.get('vendor_id')
            framework = request.data.get('framework', '')
            category = request.data.get('category', 'custom')
            domain = request.data.get('domain', '')
            control = request.data.get('control', '')
            additional_context = request.data.get('additional_context', '')
            
            if not vendor_id:
                return Response(
                    {'error': 'vendor_id is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if not template_name:
                return Response(
                    {'error': 'template_name is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Check if AI is enabled
            from django.conf import settings
            if not getattr(settings, 'AI_TEMPLATE_GENERATOR_ENABLED', True):
                return Response(
                    {'error': 'AI template generator is disabled'},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE
                )
            
            # Check if there's already an active generation in progress for this organization
            # Only check templates with active Celery tasks (not just status='generating')
            from celery.result import AsyncResult
            from django.utils import timezone
            from datetime import timedelta
            
            ongoing_templates = QuestionTemplate.objects.filter(
                organization=organization,
                generation_status='generating',
                generation_task_id__isnull=False
            )
            
            active_generation = False
            for template in ongoing_templates:
                if template.generation_task_id:
                    try:
                        task_result = AsyncResult(template.generation_task_id)
                        # Check if task is actually running (PENDING, PROGRESS, or STARTED states)
                        if task_result.state in ['PENDING', 'PROGRESS', 'STARTED']:
                            active_generation = True
                            break
                        # If task is in FAILURE or REVOKED state, mark template as failed
                        elif task_result.state in ['FAILURE', 'REVOKED']:
                            template.generation_status = 'failed'
                            template.description = 'Generation task failed or was cancelled'
                            template.save()
                    except Exception:
                        # If we can't check the task, check if template was created recently (within last 10 minutes)
                        # If older than 10 minutes, assume it's stuck and allow new generation
                        if template.created_at and (timezone.now() - template.created_at) < timedelta(minutes=10):
                            active_generation = True
                            break
                        else:
                            # Mark as failed if older than 10 minutes
                            template.generation_status = 'failed'
                            template.description = 'Generation timed out or task was lost'
                            template.save()
            
            if active_generation:
                return Response(
                    {'error': 'A questionnaire generation is already in progress. Please wait for it to complete before starting a new one.'},
                    status=status.HTTP_409_CONFLICT
                )
            
            # Create placeholder template immediately
            placeholder_template = QuestionTemplate.objects.create(
                name=template_name,
                description=f'AI generation in progress...',
                framework=framework,
                category=category,
                scope='organization',
                organization=organization,
                is_active=False,  # Inactive until generation completes
                generation_status='generating',
                generation_task_id=''  # Will be set after task creation
            )
            
            # Start async task
            task = generate_ai_template_task.delay(
                template_name=template_name,
                vendor_id=vendor_id,
                framework=framework,
                category=category,
                organization_id=organization.id,
                domain=domain,
                control=control,
                additional_context=additional_context,
                user_id=user.id,
                template_id=placeholder_template.id  # Pass template ID to update it
            )
            
            # Update placeholder with task ID
            placeholder_template.generation_task_id = task.id
            placeholder_template.save()
            
            # Log AI template generation
            try:
                from audit_logs.services.audit_service import AuditService
                AuditService.log_action(
                    action_type='template_generate_ai',
                    user=user,
                    request=request,
                    obj=placeholder_template,
                    description=f"{user.get_full_name()} initiated AI template generation: {template_name}"
                )
            except Exception:
                pass  # Don't break AI generation if logging fails
            
            logger.info(
                f"🚀 [AI Generation] Task started: '{template_name}' "
                f"(Task ID: {task.id}, Template ID: {placeholder_template.id}, Vendor: {vendor_id}, Framework: {framework})"
            )
            
            return Response(
                {
                    'success': True,
                    'task_id': task.id,
                    'template_id': placeholder_template.id,
                    'status': 'processing',
                    'message': 'Template generation started. You will be notified when it completes.'
                },
                status=status.HTTP_202_ACCEPTED
            )
            
        except ValueError as e:
            logger.error(f"Validation error in AI template generation: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        except ConnectionError as e:
            logger.error(f"Connection error in AI template generation: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        except TimeoutError as e:
            logger.error(f"Timeout error in AI template generation: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_504_GATEWAY_TIMEOUT
            )
        except Exception as e:
            logger.exception(f"Unexpected error in AI template generation: {str(e)}")
            return Response(
                {'error': 'An unexpected error occurred while generating the template'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class AITemplateStatusView(APIView):
    """API view for checking AI template generation status."""
    
    permission_classes = [IsAuthenticated]
    
    def get(self, request, task_id):
        """
        Check the status of an AI template generation task.
        
        Returns:
            {
                "status": "processing|success|error",
                "template": {...} (if success),
                "error": "..." (if error),
                "progress": "..." (optional)
            }
        """
        try:
            from celery.result import AsyncResult
            
            task_result = AsyncResult(task_id)
            
            if task_result.state == 'PENDING':
                return Response({
                    'status': 'processing',
                    'message': 'Task is waiting to be processed'
                }, status=status.HTTP_200_OK)
            
            elif task_result.state == 'PROGRESS':
                return Response({
                    'status': 'processing',
                    'progress': task_result.info.get('progress', ''),
                    'message': task_result.info.get('message', 'Generating template...')
                }, status=status.HTTP_200_OK)
            
            elif task_result.state == 'SUCCESS':
                result = task_result.result
                if result.get('status') == 'success':
                    return Response({
                        'status': 'success',
                        'template': result.get('template'),
                        'template_name': result.get('template_name'),
                        'questions_count': result.get('questions_count', 0)
                    }, status=status.HTTP_200_OK)
                else:
                    return Response({
                        'status': 'error',
                        'error': result.get('error', 'Unknown error occurred')
                    }, status=status.HTTP_200_OK)
            
            elif task_result.state == 'FAILURE':
                return Response({
                    'status': 'error',
                    'error': str(task_result.info) if task_result.info else 'Task failed'
                }, status=status.HTTP_200_OK)
            
            else:
                return Response({
                    'status': 'processing',
                    'state': task_result.state,
                    'message': 'Task is being processed'
                }, status=status.HTTP_200_OK)
                
        except Exception as e:
            logger.exception(f"Error checking task status: {str(e)}")
            return Response(
                {'error': 'Failed to check task status'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class AITemplateSaveView(APIView):
    """API view for saving generated templates."""
    
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        """
        Save a generated template to database.
        
        Request body:
        {
            "template": {
                "name": "Template name",
                "description": "Description",
                "framework": "iso27001",
                "category": "information_security",
                "questions": [...]
            }
        }
        """
        try:
            # Get user's organization
            user = request.user
            if not hasattr(user, 'organization') or not user.organization:
                return Response(
                    {'error': 'User must belong to an organization'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            organization = user.organization
            
            # Validate request data
            template_data = request.data.get('template')
            if not template_data:
                return Response(
                    {'error': 'template data is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Add framework and category to template_data if provided
            if 'framework' not in template_data:
                template_data['framework'] = request.data.get('framework', '')
            if 'category' not in template_data:
                template_data['category'] = request.data.get('category', 'custom')
            
            # Save template
            service = AITemplateGeneratorService()
            template = service.save_template(
                template_data=template_data,
                organization=organization,
                framework=request.data.get('framework', ''),
                category=request.data.get('category', 'custom'),
                created_by=user
            )
            
            # Return template data
            return Response(
                {
                    'success': True,
                    'template_id': template.id,
                    'message': 'Template saved successfully'
                },
                status=status.HTTP_201_CREATED
            )
            
        except ValueError as e:
            logger.error(f"Validation error in saving template: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            logger.exception(f"Unexpected error in saving template: {str(e)}")
            return Response(
                {'error': 'An unexpected error occurred while saving the template'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
