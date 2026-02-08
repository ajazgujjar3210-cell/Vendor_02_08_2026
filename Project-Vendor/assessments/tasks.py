"""
Celery tasks for assessments app.
"""
from celery import shared_task
from django.utils import timezone
import logging

from assessments.models import Assessment
from users.models import User
from core.services.notification_service import NotificationService
from notifications.services.email_service import EmailService

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def check_reassessment_due(self):
    """
    Find approved assessments due for reassessment and notify org admins.
    Runs daily via Celery beat. Idempotent; per-assessment errors do not stop the rest.
    """
    try:
        today = timezone.now().date()
        due_assessments = list(
            Assessment.objects.filter(
                approval_status__in=('approved', 'approved_with_controls'),
                next_reassessment_date__isnull=False,
                next_reassessment_date__lte=today,
            ).select_related('vendor', 'vendor__organization', 'questionnaire', 'questionnaire__project')
        )

        notified_count = 0
        errors = []

        for assessment in due_assessments:
            try:
                org = assessment.vendor.organization
                questionnaire_id = assessment.questionnaire_id
                vendor_name = assessment.vendor.company_name
                project_name = (
                    assessment.questionnaire.project.name
                    if assessment.questionnaire.project_id
                    else getattr(assessment.questionnaire, 'project_name', '') or ''
                )
                due_date = assessment.next_reassessment_date
                message = (
                    f"Vendor {vendor_name} (Project {project_name or 'N/A'}) is due for reassessment on {due_date}."
                )
                link_path = f"/dashboard/questionnaires/{questionnaire_id}/"
                full_message = f"{message} Link: {link_path}"

                # Notify org admins (and optionally all active org users; plan says org admins)
                org_admins = User.objects.filter(
                    organization=org,
                    role='organization_admin',
                    is_active=True,
                )
                if not org_admins.exists():
                    org_admins = User.objects.filter(organization=org, is_active=True)

                for user in org_admins:
                    try:
                        NotificationService.create_notification(
                            user=user,
                            notification_type='assessment_overdue',
                            title='Reassessment due',
                            message=full_message,
                            priority='medium',
                            content_object=assessment,
                        )
                        if user.email:
                            EmailService.send_platform_notification(
                                recipient_email=user.email,
                                recipient_name=user.get_full_name() or user.email,
                                subject=f"Reassessment due: {vendor_name}",
                                message=full_message,
                            )
                        notified_count += 1
                    except Exception as e:
                        err_msg = f"Failed to notify user {user.id} for assessment {assessment.id}: {str(e)}"
                        logger.warning(err_msg)
                        errors.append(err_msg)
            except Exception as e:
                err_msg = f"Error processing assessment {assessment.id}: {str(e)}"
                logger.error(err_msg, exc_info=True)
                errors.append(err_msg)

        logger.info(f"check_reassessment_due: processed {len(due_assessments)} due, notified {notified_count}, errors {len(errors)}")
        return {'due_count': len(due_assessments), 'notified': notified_count, 'errors_count': len(errors)}
    except Exception as exc:
        logger.error(f"check_reassessment_due failed: {str(exc)}", exc_info=True)
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))
