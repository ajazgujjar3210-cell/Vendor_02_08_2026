"""
Assessment service for business logic.
"""
from typing import Dict, Any
from django.db import transaction
from django.utils import timezone

from assessments.models import Assessment
from vendors.models import Vendor
from questionnaires.models import Questionnaire
from users.models import User
from core.utils.exceptions import ValidationError, NotFoundError
from core.services.scoring_service import ScoringService
from core.services.notification_service import NotificationService
from notifications.services.email_service import EmailService


class AssessmentService:
    """Service for assessment management."""
    
    @staticmethod
    @transaction.atomic
    def create_assessment(data: Dict[str, Any]) -> Assessment:
        """
        Create a new assessment from a questionnaire.
        
        Args:
            data: Assessment data dictionary
            
        Returns:
            Created Assessment instance
        """
        questionnaire_id = data.get('questionnaire_id')
        vendor_id = data.get('vendor_id')
        
        try:
            questionnaire = Questionnaire.objects.get(id=questionnaire_id)
        except Questionnaire.DoesNotExist:
            raise NotFoundError(f'Questionnaire with id {questionnaire_id} not found.')
        
        try:
            vendor = Vendor.objects.get(id=vendor_id)
        except Vendor.DoesNotExist:
            raise NotFoundError(f'Vendor with id {vendor_id} not found.')
        
        if questionnaire.vendor != vendor:
            raise ValidationError('Questionnaire vendor mismatch.')
        
        # Check if assessment already exists
        if Assessment.objects.filter(questionnaire=questionnaire).exists():
            raise ValidationError('Assessment already exists for this questionnaire.')
        
        assessment = Assessment.objects.create(
            vendor=vendor,
            questionnaire=questionnaire,
            status='submitted'
        )
        
        # Calculate initial scores
        AssessmentService.calculate_scores(assessment.id)
        
        # Invalidate dashboard cache for the organization
        try:
            from core.cache_utils import invalidate_dashboard_cache
            if vendor.organization:
                invalidate_dashboard_cache(organization_id=vendor.organization.id)
        except Exception:
            pass  # Don't break assessment creation if cache invalidation fails
        
        return assessment
    
    @staticmethod
    @transaction.atomic
    def calculate_scores(assessment_id: int) -> Dict[str, float]:
        """
        Calculate risk and compliance scores for an assessment.
        
        Args:
            assessment_id: Assessment ID
            
        Returns:
            Dictionary with risk_score and compliance_score
        """
        try:
            assessment = Assessment.objects.select_related(
                'questionnaire', 'vendor'
            ).prefetch_related(
                'questionnaire__responses__question__question',
                'questionnaire__questions__question'
            ).get(id=assessment_id)
        except Assessment.DoesNotExist:
            raise NotFoundError(f'Assessment with id {assessment_id} not found.')
        
        # Calculate risk score based on question weightages
        # Get all questions in the questionnaire with their weightages
        total_weightage = 0.0
        risk_weightage = 0.0
        
        for questionnaire_question in assessment.questionnaire.questions.all():
            question = questionnaire_question.question
            weightage = float(question.weightage) if question.weightage else 1.0
            total_weightage += weightage
            
            # Check if there's a response for this question
            response = assessment.questionnaire.responses.filter(
                question=questionnaire_question
            ).first()
            
            if response:
                answer = response.answer.lower().strip() if response.answer else ''
                # If answer is "no", "n", "false", or empty, it contributes to risk
                if answer in ['no', 'n', 'false', ''] or not answer:
                    risk_weightage += weightage
        
        # Calculate risk score: (risk_weightage / total_weightage) * 100
        # If no questions answered, risk score is 0
        if total_weightage > 0:
            risk_score = (risk_weightage / total_weightage) * 100
        else:
            risk_score = 0.0
        
        # Ensure risk score is between 0 and 100
        risk_score = max(0.0, min(100.0, risk_score))
        
        # Calculate compliance score as inversely proportional to risk score
        # Compliance = 100 - Risk Score
        # If risk is 0%, compliance is 100%
        # If risk is 100%, compliance is 0%
        compliance_score = 100.0 - risk_score
        compliance_score = max(0.0, min(100.0, compliance_score))
        
        assessment.risk_score = risk_score
        assessment.compliance_score = compliance_score
        assessment.save()
        
        # Update vendor risk score based on assessment
        AssessmentService.update_vendor_risk_score(assessment.vendor)
        
        return {
            'risk_score': float(risk_score),
            'compliance_score': float(compliance_score)
        }
    
    @staticmethod
    @transaction.atomic
    def approve_assessment(
        assessment_id: int,
        reviewer: User,
        notes: str = '',
        with_controls: bool = False
    ) -> Assessment:
        """
        Approve an assessment.
        
        Args:
            assessment_id: Assessment ID
            reviewer: User approving the assessment
            notes: Approval notes
            with_controls: Whether approved with compensating controls
            
        Returns:
            Updated Assessment instance
        """
        try:
            assessment = Assessment.objects.select_related('vendor', 'questionnaire', 'questionnaire__project').get(id=assessment_id)
        except Assessment.DoesNotExist:
            raise NotFoundError(f'Assessment with id {assessment_id} not found.')
        
        assessment.approval_status = 'approved_with_controls' if with_controls else 'approved'
        assessment.approval_notes = notes
        assessment.reviewer = reviewer
        assessment.reviewed_at = timezone.now()
        assessment.approved_at = timezone.now()
        assessment.status = 'completed'
        assessment.save()
        
        # Create in-app notification (if table exists)
        try:
            NotificationService.create_assessment_completed_notification(assessment)
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Could not create assessment completed notification: {str(e)}")
        
        # Send notification email (include project name)
        primary_poc = assessment.vendor.pocs.filter(is_primary=True, is_active=True).first()
        project_name = None
        if assessment.questionnaire.project:
            project_name = assessment.questionnaire.project.name
        elif getattr(assessment.questionnaire, 'project_name', None):
            project_name = assessment.questionnaire.project_name or ''
        if primary_poc:
            EmailService.send_approval_notification(
                vendor_email=primary_poc.email,
                vendor_name=primary_poc.name,
                assessment_title=assessment.questionnaire.title,
                approved=True,
                notes=notes,
                project_name=project_name
            )
        
        return assessment
    
    @staticmethod
    @transaction.atomic
    def reject_assessment(
        assessment_id: int,
        reviewer: User,
        notes: str
    ) -> Assessment:
        """
        Reject an assessment.
        
        Args:
            assessment_id: Assessment ID
            reviewer: User rejecting the assessment
            notes: Rejection notes
            
        Returns:
            Updated Assessment instance
        """
        try:
            assessment = Assessment.objects.select_related('vendor', 'questionnaire', 'questionnaire__project').get(id=assessment_id)
        except Assessment.DoesNotExist:
            raise NotFoundError(f'Assessment with id {assessment_id} not found.')
        
        assessment.approval_status = 'rejected'
        assessment.approval_notes = notes
        assessment.reviewer = reviewer
        assessment.reviewed_at = timezone.now()
        assessment.status = 'completed'
        assessment.save()
        
        # Create in-app notification (if table exists)
        try:
            NotificationService.create_assessment_completed_notification(assessment)
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Could not create assessment completed notification: {str(e)}")
        
        # Send notification email (include project name)
        primary_poc = assessment.vendor.pocs.filter(is_primary=True, is_active=True).first()
        project_name = None
        if assessment.questionnaire.project:
            project_name = assessment.questionnaire.project.name
        elif getattr(assessment.questionnaire, 'project_name', None):
            project_name = assessment.questionnaire.project_name or ''
        if primary_poc:
            EmailService.send_approval_notification(
                vendor_email=primary_poc.email,
                vendor_name=primary_poc.name,
                assessment_title=assessment.questionnaire.title,
                approved=False,
                notes=notes,
                project_name=project_name
            )
        
        return assessment
    
    @staticmethod
    @transaction.atomic
    def schedule_reassessment(
        assessment_id: int,
        next_reassessment_date,
        interval_months: int = None
    ) -> Assessment:
        """
        Set next reassessment date for an approved assessment.
        Only allowed when approval_status is approved or approved_with_controls.
        """
        try:
            assessment = Assessment.objects.select_related('vendor', 'questionnaire').get(id=assessment_id)
        except Assessment.DoesNotExist:
            raise NotFoundError(f'Assessment with id {assessment_id} not found.')
        if assessment.approval_status not in ('approved', 'approved_with_controls'):
            raise ValidationError('Reassessment can only be scheduled for approved assessments.')
        assessment.next_reassessment_date = next_reassessment_date
        assessment.reassessment_interval_months = interval_months
        assessment.save(update_fields=['next_reassessment_date', 'reassessment_interval_months', 'updated_at'])
        return assessment
    
    @staticmethod
    @transaction.atomic
    def update_vendor_risk_score(vendor):
        """
        Update vendor risk score and compliance score based on assessments.
        Compliance score is inversely proportional to risk score.
        
        Args:
            vendor: Vendor instance
        """
        # Get the most recent assessment with calculated risk score (any status)
        # Prioritize by updated_at to get the latest calculated score
        latest_assessment = Assessment.objects.filter(
            vendor=vendor
        ).exclude(
            risk_score__isnull=True
        ).order_by('-updated_at').first()
        
        if latest_assessment and latest_assessment.risk_score is not None:
            # Use the most recent assessment's risk score
            vendor.risk_score = latest_assessment.risk_score
            
            # Calculate compliance score as inversely proportional to risk score
            # Use assessment's compliance score if available, otherwise calculate from risk score
            if latest_assessment.compliance_score is not None:
                vendor.compliance_score = latest_assessment.compliance_score
            else:
                vendor.compliance_score = 100.0 - float(latest_assessment.risk_score)
            
            # Update risk level based on score
            risk_level = ScoringService.get_risk_level(float(latest_assessment.risk_score))
            vendor.risk_level = risk_level
            vendor.save(update_fields=['risk_score', 'compliance_score', 'risk_level'])
        else:
            # If no assessments with risk score, set default
            vendor.risk_score = 0.0
            vendor.compliance_score = 100.0  # If no risk, full compliance
            vendor.risk_level = 'low'
            vendor.save(update_fields=['risk_score', 'compliance_score', 'risk_level'])

