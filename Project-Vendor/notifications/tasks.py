"""
Celery tasks for async email sending.
"""
from celery import shared_task
from django.utils import timezone
import logging

from notifications.models import EmailLog
from notifications.services.email_service import EmailService

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def send_email_async(
    self,
    email_log_id: int,
    cc: list = None,
    bcc: list = None,
    attachments: list = None
):
    """
    Async task to send email.
    
    Args:
        email_log_id: ID of EmailLog instance
        cc: CC recipients
        bcc: BCC recipients
        attachments: List of attachments
    """
    try:
        email_log = EmailLog.objects.get(id=email_log_id)
        EmailService._send_email_sync(email_log, cc, bcc, attachments)
    except EmailLog.DoesNotExist:
        logger.error(f"EmailLog with id {email_log_id} not found")
    except Exception as exc:
        logger.error(f"Failed to send email {email_log_id}: {str(exc)}")
        # Retry with exponential backoff
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))

