"""
Questionnaire service for business logic.
"""
from typing import Dict, Any, List
from django.db import transaction
from django.db.utils import OperationalError
from django.utils import timezone
import secrets
import time

from questionnaires.models import Questionnaire, QuestionnaireQuestion, QuestionnaireResponse, QuestionnaireResponseFile
from vendors.models import Vendor
from question_templates.models import QuestionTemplate
from core.utils.exceptions import ValidationError, NotFoundError
from notifications.services.email_service import EmailService
import logging

logger = logging.getLogger(__name__)


class QuestionnaireService:
    """Service for questionnaire management."""
    
    @staticmethod
    def generate_access_token() -> str:
        """Generate unique access token for vendor access."""
        return secrets.token_urlsafe(32)
    
    @staticmethod
    @transaction.atomic
    def create_questionnaire(data: Dict[str, Any]) -> Questionnaire:
        """
        Create a new questionnaire.
        
        Args:
            data: Questionnaire data dictionary
            
        Returns:
            Created Questionnaire instance
        """
        vendor_id = data['vendor_id']
        template_ids = data.get('template_ids', [])
        
        try:
            vendor = Vendor.objects.get(id=vendor_id)
        except Vendor.DoesNotExist:
            raise NotFoundError(f'Vendor with id {vendor_id} not found.')
        
        # Resolve project: prefer project_id, else create/resolve from project_name (backward compat)
        project = None
        project_name_value = data.get('project_name', '') or ''
        project_id = data.get('project_id')
        if project_id and vendor.organization_id:
            from assessments.models import Project
            try:
                project = Project.objects.get(id=project_id, organization=vendor.organization)
            except Project.DoesNotExist:
                pass
        if project is None and project_name_value and vendor.organization_id:
            from assessments.models import Project
            project, _ = Project.objects.get_or_create(
                organization=vendor.organization,
                name=project_name_value.strip(),
                defaults={'description': ''}
            )
        if project:
            project_name_value = project.name
        
        # Generate access token
        access_token = QuestionnaireService.generate_access_token()
        contact_email = (data.get('contact_email') or '').strip() or None
        
        questionnaire = Questionnaire.objects.create(
            vendor=vendor,
            title=data['title'],
            project=project,
            project_name=project_name_value,
            description=data.get('description', ''),
            assessment_type=data.get('assessment_type', '') or '',
            assessment_scope=data.get('assessment_scope', []) or [],
            access_token=access_token,
            deadline=data.get('deadline'),
            contact_email=contact_email,
            status='draft'
        )
        
        # Add templates
        templates = QuestionTemplate.objects.filter(id__in=template_ids)
        questionnaire.templates.set(templates)
        
        # Create questionnaire questions from templates
        for template in templates:
            for question in template.questions.all():
                QuestionnaireQuestion.objects.create(
                    questionnaire=questionnaire,
                    question=question,
                    order=question.order
                )
        
        return questionnaire
    
    @staticmethod
    @transaction.atomic
    def send_questionnaire(questionnaire_id: int) -> Questionnaire:
        """
        Send questionnaire to vendor.
        
        Args:
            questionnaire_id: Questionnaire ID
            
        Returns:
            Updated Questionnaire instance
        """
        try:
            questionnaire = Questionnaire.objects.select_related('vendor', 'vendor__organization').get(id=questionnaire_id)
        except Questionnaire.DoesNotExist:
            raise NotFoundError(f'Questionnaire with id {questionnaire_id} not found.')
        
        # Allow resending if deadline has passed (expired) or if it's a draft or sent
        # But don't allow if completed or declined
        if questionnaire.status in ['completed', 'declined']:
            raise ValidationError('Cannot resend a completed or declined questionnaire.')
        
        # Get all active POCs (not just primary)
        active_pocs = questionnaire.vendor.pocs.filter(is_active=True)
        if not active_pocs.exists():
            raise ValidationError('Vendor must have at least one active POC.')
        
        # Get organization name from vendor
        organization_name = None
        if questionnaire.vendor and questionnaire.vendor.organization:
            organization_name = questionnaire.vendor.organization.name
        
        # Send email to all active POCs
        email_errors = []
        for poc in active_pocs:
            try:
                EmailService.send_vendor_questionnaire(
                    vendor_email=poc.email,
                    vendor_name=poc.name,
                    questionnaire_title=questionnaire.title,
                    access_token=questionnaire.access_token,
                    deadline=questionnaire.deadline.strftime('%Y-%m-%d') if questionnaire.deadline else None,
                    organization_name=organization_name,
                    contact_email=questionnaire.contact_email
                )
            except Exception as e:
                error_msg = str(e)
                logger.warning(f"Failed to send questionnaire email to POC {poc.email}: {error_msg}")
                
                # Extract more user-friendly error message if available
                if 'DNS lookup failure' in error_msg or 'lookup failure' in error_msg:
                    user_friendly_error = f"Email configuration error: Cannot send from the configured sender domain. Please check your email settings (EMAIL_HOST_USER and DEFAULT_FROM_EMAIL)."
                elif 'authentication' in error_msg.lower() or 'credentials' in error_msg.lower():
                    user_friendly_error = f"Email authentication failed: Please check your email credentials (EMAIL_HOST_USER and EMAIL_HOST_PASSWORD)."
                else:
                    user_friendly_error = error_msg
                
                email_errors.append(f"Failed to send to {poc.email}: {user_friendly_error}")
        
        # If all emails failed, raise an error
        if len(email_errors) == len(active_pocs):
            raise ValidationError(f'Failed to send questionnaire emails: {"; ".join(email_errors)}')
        
        # Log if some emails failed
        if email_errors:
            logger.warning(f"Some questionnaire emails failed to send: {'; '.join(email_errors)}")
        
        # Update status to sent and update sent_at timestamp
        questionnaire.status = 'sent'
        questionnaire.sent_at = timezone.now()
        questionnaire.save()
        
        return questionnaire
    
    @staticmethod
    def send_reminder(questionnaire_id: int, escalation: bool = False) -> Dict[str, Any]:
        """
        Send manual deadline reminder to vendor POCs.
        
        Args:
            questionnaire_id: Questionnaire ID
            escalation: If True, use days_remaining=1 (urgent tone)
            
        Returns:
            dict with sent_count and message
        """
        try:
            questionnaire = Questionnaire.objects.select_related('vendor').get(id=questionnaire_id)
        except Questionnaire.DoesNotExist:
            raise NotFoundError(f'Questionnaire with id {questionnaire_id} not found.')
        
        if questionnaire.status not in ['sent', 'in_progress']:
            raise ValidationError('Reminder can only be sent for questionnaires that are sent or in progress.')
        
        if questionnaire.status == 'completed':
            raise ValidationError('Cannot send reminder for a completed questionnaire.')
        
        if not questionnaire.deadline:
            raise ValidationError('Questionnaire has no deadline.')
        
        if not questionnaire.vendor:
            raise ValidationError('Questionnaire has no vendor.')
        
        active_pocs = questionnaire.vendor.pocs.filter(is_active=True)
        if not active_pocs.exists():
            raise ValidationError('Vendor has no active POCs.')
        
        if escalation:
            days_remaining = 1
        else:
            now_date = timezone.now().date()
            deadline_date = questionnaire.deadline.date() if questionnaire.deadline else now_date
            delta_days = (deadline_date - now_date).days
            days_remaining = max(1, delta_days) if delta_days > 0 else 1  # Overdue or today -> show 1 day
        
        deadline_str = questionnaire.deadline.strftime('%Y-%m-%d %H:%M') if questionnaire.deadline else 'Not specified'
        sent_count = 0
        for poc in active_pocs:
            try:
                EmailService.send_deadline_reminder(
                    vendor_email=poc.email,
                    vendor_name=poc.name,
                    questionnaire_title=questionnaire.title,
                    access_token=questionnaire.access_token,
                    deadline=deadline_str,
                    days_remaining=days_remaining,
                    contact_email=questionnaire.contact_email
                )
                sent_count += 1
            except Exception as e:
                logger.warning(f"Failed to send manual reminder to {poc.email}: {e}")
        
        if not questionnaire.reminders_sent:
            questionnaire.reminders_sent = {}
        key = 'manual_escalation' if escalation else 'manual'
        questionnaire.reminders_sent[key] = timezone.now().date().isoformat()
        questionnaire.save(update_fields=['reminders_sent'])
        
        return {
            'sent_count': sent_count,
            'message': f'Reminder sent to {sent_count} recipient(s).'
        }
    
    @staticmethod
    @transaction.atomic
    def decline_consent(questionnaire_id: int) -> Questionnaire:
        """
        Mark questionnaire as declined when vendor declines security scan consent.
        
        Args:
            questionnaire_id: Questionnaire ID
            
        Returns:
            Updated Questionnaire instance
        """
        try:
            questionnaire = Questionnaire.objects.select_related('vendor').get(id=questionnaire_id)
        except Questionnaire.DoesNotExist:
            raise NotFoundError(f'Questionnaire with id {questionnaire_id} not found.')
        
        if questionnaire.status not in ['sent', 'draft']:
            raise ValidationError('Only sent or draft questionnaires can be declined.')
        
        # Update status to declined
        questionnaire.status = 'declined'
        questionnaire.save()
        
        return questionnaire
    
    @staticmethod
    def get_questionnaire_by_token(access_token: str) -> Questionnaire:
        """
        Get questionnaire by access token.
        
        Args:
            access_token: Access token
            
        Returns:
            Questionnaire instance
        """
        try:
            return Questionnaire.objects.prefetch_related(
                'questions__question',
                'responses'
            ).get(access_token=access_token)
        except Questionnaire.DoesNotExist:
            raise NotFoundError('Invalid access token.')
    
    @staticmethod
    @transaction.atomic
    def mark_as_opened(access_token: str) -> Questionnaire:
        """
        Mark questionnaire as opened (change status from 'sent' to 'in_progress').
        
        Args:
            access_token: Access token
            
        Returns:
            Updated Questionnaire instance
        """
        try:
            questionnaire = Questionnaire.objects.get(access_token=access_token)
        except Questionnaire.DoesNotExist:
            raise NotFoundError('Invalid access token.')
        
        # Only update status if it's currently 'sent'
        if questionnaire.status == 'sent':
            questionnaire.status = 'in_progress'
            questionnaire.save(update_fields=['status'])
        
        return questionnaire
    
    @staticmethod
    @transaction.atomic
    def submit_response(questionnaire_id: int, question_id: int, data: Dict[str, Any], files: List = None) -> QuestionnaireResponse:
        """
        Submit a response to a question.
        
        Args:
            questionnaire_id: Questionnaire ID
            question_id: QuestionnaireQuestion ID
            data: Response data
            files: List of uploaded files (from request.FILES)
            
        Returns:
            Created/Updated QuestionnaireResponse instance
        """
        # File validation constants
        MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
        MAX_FILES_PER_QUESTION = 10  # Reasonable limit
        
        if files is None:
            files = []
        max_retries = 3
        retry_delay = 0.1  # 100ms delay between retries
        
        for attempt in range(max_retries):
            try:
                questionnaire = Questionnaire.objects.get(id=questionnaire_id)
            except Questionnaire.DoesNotExist:
                raise NotFoundError(f'Questionnaire with id {questionnaire_id} not found.')
            except OperationalError as e:
                if 'database is locked' in str(e).lower() and attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))  # Exponential backoff
                    continue
                raise
            
            try:
                questionnaire_question = QuestionnaireQuestion.objects.get(
                    id=question_id,
                    questionnaire=questionnaire
                )
            except QuestionnaireQuestion.DoesNotExist:
                raise NotFoundError(f'Question with id {question_id} not found.')
            except OperationalError as e:
                if 'database is locked' in str(e).lower() and attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                raise
            
            # Check if a response already exists for this question
            # This allows updating existing responses even if status is 'completed'
            # (which handles batch submission scenarios where one response triggers completion)
            existing_response = QuestionnaireResponse.objects.filter(
                questionnaire=questionnaire,
                question=questionnaire_question
            ).first()
            
            # Allow saving responses if:
            # 1. Status is not 'completed', OR
            # 2. We're updating an existing response (supports batch submissions), OR
            # 3. Questionnaire was just completed (within last 60 seconds) - allows batch submissions
            #    where one response triggers completion and subsequent responses are still being saved
            #    Note: 60 seconds is sufficient for large questionnaires (100+ questions with 500ms delays)
            if questionnaire.status == 'completed':
                # Allow if updating existing response (most common case - responses were auto-saved as drafts)
                if existing_response is not None:
                    pass  # Allow update
                # Allow if questionnaire was just completed (within 60 seconds) - batch submission window
                elif questionnaire.completed_at is not None:
                    time_since_completion = (timezone.now() - questionnaire.completed_at).total_seconds()
                    if time_since_completion <= 60:
                        pass  # Allow save within batch submission window
                    else:
                        # Block new responses for questionnaires completed more than 60 seconds ago
                        raise ValidationError('This questionnaire has already been submitted and cannot be edited.')
                else:
                    # Edge case: status is 'completed' but completed_at is None
                    # This shouldn't happen in normal flow, but handle gracefully
                    # Allow if updating existing response, otherwise block
                    if existing_response is None:
                        raise ValidationError('This questionnaire has already been submitted and cannot be edited.')
            
            try:
                response, created = QuestionnaireResponse.objects.update_or_create(
                    questionnaire=questionnaire,
                    question=questionnaire_question,
                    defaults={
                        'answer': data.get('answer', ''),
                        'evidence': data.get('evidence', ''),
                        'notes': data.get('notes', '')
                    }
                )
                
                # Handle file uploads
                if files:
                    # Validate file count
                    if len(files) > MAX_FILES_PER_QUESTION:
                        raise ValidationError(f'Maximum {MAX_FILES_PER_QUESTION} files allowed per question.')
                    
                    # Delete existing files if updating response
                    if not created:
                        existing_files = QuestionnaireResponseFile.objects.filter(response=response)
                        for existing_file in existing_files:
                            existing_file.file.delete(save=False)
                        existing_files.delete()
                    
                    # Validate and save new files
                    for uploaded_file in files:
                        # Validate file size
                        if uploaded_file.size > MAX_FILE_SIZE:
                            raise ValidationError(
                                f'File "{uploaded_file.name}" exceeds maximum size of {MAX_FILE_SIZE / (1024*1024):.0f} MB.'
                            )
                        
                        # Validate file has a name
                        if not uploaded_file.name:
                            continue
                        
                        # Create QuestionnaireResponseFile
                        response_file = QuestionnaireResponseFile(
                            response=response,
                            file=uploaded_file
                        )
                        # Set original filename before saving
                        response_file.original_filename = uploaded_file.name
                        response_file.save()
                
                # Update questionnaire status
                if questionnaire.status == 'sent':
                    questionnaire.status = 'in_progress'
                    questionnaire.save()
                
                # Force refresh from database to get latest responses
                # Use select_related and prefetch_related to ensure we get fresh data
                questionnaire = Questionnaire.objects.prefetch_related('responses', 'questions').get(id=questionnaire.id)
                
                # Check if completed - calculate manually to ensure accuracy
                total_questions = questionnaire.questions.count()
                answered_questions = questionnaire.responses.filter(answer__isnull=False).exclude(answer='').count()
                completion = round((answered_questions / total_questions * 100)) if total_questions > 0 else 0
                old_status = questionnaire.status
                
                # Log completion status for debugging (logger is already defined at module level)
                logger.info(f"Questionnaire {questionnaire.id}: completion={completion}%, status={old_status}, total_questions={total_questions}, answered={answered_questions}, response_id={response.id if response else 'N/A'}")
                
                # Update completion if it's different (force recalculation)
                if completion >= 100:
                    questionnaire.status = 'completed'
                    questionnaire.completed_at = timezone.now()
                    questionnaire.save()
                    
                    # Create or update assessment and calculate scores
                    try:
                        from assessments.models import Assessment
                        from assessments.services.assessment_service import AssessmentService
                        
                        # Get or create assessment for this questionnaire
                        assessment, created = Assessment.objects.get_or_create(
                            questionnaire=questionnaire,
                            defaults={
                                'vendor': questionnaire.vendor,
                                'status': 'submitted'
                            }
                        )
                        
                        # Calculate scores (this will also update vendor risk score)
                        AssessmentService.calculate_scores(assessment.id)
                        
                        # Update vendor status to completed
                        vendor = questionnaire.vendor
                        vendor.status = 'completed'
                        vendor.save(update_fields=['status'])
                    except Exception as e:
                        # Log error but don't fail the response submission
                        # Use module-level logger (already defined at top of file)
                        logger.error(f"Error creating/updating assessment for questionnaire {questionnaire.id}: {str(e)}")
                        pass
                return response
            except OperationalError as e:
                if 'database is locked' in str(e).lower() and attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                raise

