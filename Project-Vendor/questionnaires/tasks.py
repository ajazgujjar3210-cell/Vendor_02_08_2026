"""
Celery tasks for questionnaires app.
"""
from celery import shared_task
from django.utils import timezone
from datetime import timedelta
import logging

from questionnaires.models import Questionnaire
from vendors.models import VendorPOC
from notifications.services.email_service import EmailService

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def send_deadline_reminders(self):
    """
    Send deadline reminders for questionnaires.
    Sends reminders 3 days before deadline and 1 day before deadline.
    Runs daily via Celery beat.
    """
    try:
        today = timezone.now().date()
        three_days_later = today + timedelta(days=3)
        one_day_later = today + timedelta(days=1)
        
        # Find questionnaires that need 3-day reminders
        questionnaires_3_days = Questionnaire.objects.filter(
            deadline__date=three_days_later,
            status__in=['sent', 'in_progress'],
            is_archived=False,
            vendor__isnull=False
        ).exclude(
            reminders_sent__has_key='3_days'  # Exclude if 3-day reminder already sent
        )
        
        # Find questionnaires that need 1-day reminders
        questionnaires_1_day = Questionnaire.objects.filter(
            deadline__date=one_day_later,
            status__in=['sent', 'in_progress'],
            is_archived=False,
            vendor__isnull=False
        ).exclude(
            reminders_sent__has_key='1_day'  # Exclude if 1-day reminder already sent
        )
        
        reminders_sent_count = 0
        errors = []
        
        # Send 3-day reminders
        for questionnaire in questionnaires_3_days:
            try:
                # Get all active POCs for this vendor
                active_pocs = questionnaire.vendor.pocs.filter(is_active=True)
                
                if not active_pocs.exists():
                    logger.warning(f"No active POCs found for questionnaire {questionnaire.id}")
                    continue
                
                # Send reminder to all active POCs
                for poc in active_pocs:
                    try:
                        EmailService.send_deadline_reminder(
                            vendor_email=poc.email,
                            vendor_name=poc.name,
                            questionnaire_title=questionnaire.title,
                            access_token=questionnaire.access_token,
                            deadline=questionnaire.deadline.strftime('%Y-%m-%d %H:%M') if questionnaire.deadline else 'Not specified',
                            days_remaining=3,
                            contact_email=questionnaire.contact_email
                        )
                        reminders_sent_count += 1
                        logger.info(f"Sent 3-day reminder to {poc.email} for questionnaire {questionnaire.id}")
                    except Exception as e:
                        error_msg = f"Failed to send 3-day reminder to {poc.email} for questionnaire {questionnaire.id}: {str(e)}"
                        logger.error(error_msg)
                        errors.append(error_msg)
                
                # Mark 3-day reminder as sent
                if not questionnaire.reminders_sent:
                    questionnaire.reminders_sent = {}
                questionnaire.reminders_sent['3_days'] = today.isoformat()
                questionnaire.save(update_fields=['reminders_sent'])
                
            except Exception as e:
                error_msg = f"Error processing 3-day reminder for questionnaire {questionnaire.id}: {str(e)}"
                logger.error(error_msg)
                errors.append(error_msg)
        
        # Send 1-day reminders
        for questionnaire in questionnaires_1_day:
            try:
                # Get all active POCs for this vendor
                active_pocs = questionnaire.vendor.pocs.filter(is_active=True)
                
                if not active_pocs.exists():
                    logger.warning(f"No active POCs found for questionnaire {questionnaire.id}")
                    continue
                
                # Send reminder to all active POCs
                for poc in active_pocs:
                    try:
                        EmailService.send_deadline_reminder(
                            vendor_email=poc.email,
                            vendor_name=poc.name,
                            questionnaire_title=questionnaire.title,
                            access_token=questionnaire.access_token,
                            deadline=questionnaire.deadline.strftime('%Y-%m-%d %H:%M') if questionnaire.deadline else 'Not specified',
                            days_remaining=1,
                            contact_email=questionnaire.contact_email
                        )
                        reminders_sent_count += 1
                        logger.info(f"Sent 1-day reminder to {poc.email} for questionnaire {questionnaire.id}")
                    except Exception as e:
                        error_msg = f"Failed to send 1-day reminder to {poc.email} for questionnaire {questionnaire.id}: {str(e)}"
                        logger.error(error_msg)
                        errors.append(error_msg)
                
                # Mark 1-day reminder as sent
                if not questionnaire.reminders_sent:
                    questionnaire.reminders_sent = {}
                questionnaire.reminders_sent['1_day'] = today.isoformat()
                questionnaire.save(update_fields=['reminders_sent'])
                
            except Exception as e:
                error_msg = f"Error processing 1-day reminder for questionnaire {questionnaire.id}: {str(e)}"
                logger.error(error_msg)
                errors.append(error_msg)
        
        logger.info(f"Deadline reminder task completed. Sent {reminders_sent_count} reminders. Errors: {len(errors)}")
        
        if errors:
            logger.warning(f"Reminder errors: {'; '.join(errors[:10])}")  # Log first 10 errors
        
        return {
            'reminders_sent': reminders_sent_count,
            'errors_count': len(errors),
            'errors': errors[:10]  # Return first 10 errors
        }
        
    except Exception as exc:
        logger.error(f"Failed to send deadline reminders: {str(exc)}", exc_info=True)
        # Retry with exponential backoff
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))

