"""
Notification service for creating and managing notifications.
"""
from typing import Optional
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.core.exceptions import ImproperlyConfigured
import logging

logger = logging.getLogger(__name__)

try:
    from core.models import Notification
    NOTIFICATION_MODEL_AVAILABLE = True
except (ImportError, ImproperlyConfigured) as e:
    NOTIFICATION_MODEL_AVAILABLE = False
    logger.warning(f"Notification model not available: {str(e)}. Run migrations to enable notifications.")

from users.models import User


class NotificationService:
    """Service for notification management."""
    
    @staticmethod
    @transaction.atomic
    def create_notification(
        user: User,
        notification_type: str,
        title: str,
        message: str,
        priority: str = 'medium',
        content_object=None
    ) -> Optional['Notification']:
        """
        Create a new notification.
        
        Args:
            user: User to notify
            notification_type: Type of notification
            title: Notification title
            message: Notification message
            priority: Priority level (low, medium, high, urgent)
            content_object: Related object (Assessment, SecurityScan, etc.)
            
        Returns:
            Created Notification instance or None if model not available
        """
        if not NOTIFICATION_MODEL_AVAILABLE:
            logger.debug("Notification model not available, skipping notification creation")
            return None
        
        try:
            content_type = None
            object_id = None
            
            if content_object:
                content_type = ContentType.objects.get_for_model(content_object)
                object_id = content_object.id
            
            notification = Notification.objects.create(
                user=user,
                notification_type=notification_type,
                title=title,
                message=message,
                priority=priority,
                content_type=content_type,
                object_id=object_id
            )
            
            return notification
        except Exception as e:
            # Check if it's a table doesn't exist error
            error_str = str(e).lower()
            if 'no such table' in error_str or 'does not exist' in error_str:
                logger.warning(f"Notification table does not exist. Run migrations: python manage.py migrate core")
            else:
                logger.warning(f"Failed to create notification: {str(e)}")
            return None
    
    @staticmethod
    def create_assessment_completed_notification(assessment):
        """
        Create notification when assessment is completed.
        
        Args:
            assessment: Assessment instance
        """
        if not NOTIFICATION_MODEL_AVAILABLE:
            return
        
        try:
            # Get users from the organization who should be notified
            organization = assessment.vendor.organization
            users = User.objects.filter(organization=organization, is_active=True)
            
            for user in users:
                NotificationService.create_notification(
                    user=user,
                    notification_type='assessment_completed',
                    title='Assessment Completed',
                    message=f'Assessment for {assessment.vendor.company_name} has been completed. Risk Score: {assessment.risk_score}%',
                    priority='medium',
                    content_object=assessment
                )
        except Exception as e:
            logger.warning(f"Failed to create assessment completed notification: {str(e)}")
    
    @staticmethod
    def create_assessment_overdue_notification(assessment):
        """
        Create notification when assessment becomes overdue.
        
        Args:
            assessment: Assessment instance
        """
        if not NOTIFICATION_MODEL_AVAILABLE:
            return
        
        try:
            # Get users from the organization who should be notified
            organization = assessment.vendor.organization
            users = User.objects.filter(organization=organization, is_active=True)
            
            for user in users:
                NotificationService.create_notification(
                    user=user,
                    notification_type='assessment_overdue',
                    title='Assessment Overdue',
                    message=f'Assessment for {assessment.vendor.company_name} is overdue and requires immediate attention.',
                    priority='urgent',
                    content_object=assessment
                )
        except Exception as e:
            logger.warning(f"Failed to create assessment overdue notification: {str(e)}")
    
    @staticmethod
    def create_scan_completed_notification(scan):
        """
        Create notification when scan is completed.
        
        Args:
            scan: SecurityScan instance
        """
        if not NOTIFICATION_MODEL_AVAILABLE:
            return
        
        try:
            # Get users from the organization who should be notified
            organization = scan.vendor.organization
            users = User.objects.filter(organization=organization, is_active=True)
            
            critical_count = scan.critical_findings_count
            findings_count = scan.findings_count
            
            message = f'Security scan for {scan.vendor.company_name} has been completed.'
            if critical_count > 0:
                message += f' Found {critical_count} critical vulnerabilities.'
            priority = 'high' if critical_count > 0 else 'medium'
            
            for user in users:
                NotificationService.create_notification(
                    user=user,
                    notification_type='scan_completed',
                    title='Scan Completed',
                    message=message,
                    priority=priority,
                    content_object=scan
                )
        except Exception as e:
            logger.warning(f"Failed to create scan completed notification: {str(e)}")
    
    @staticmethod
    def create_scan_failed_notification(scan, error_message: str = None):
        """
        Create notification when scan fails.
        
        Args:
            scan: SecurityScan instance
            error_message: Optional error message
        """
        if not NOTIFICATION_MODEL_AVAILABLE:
            return
        
        try:
            # Get users from the organization who should be notified
            organization = scan.vendor.organization
            users = User.objects.filter(organization=organization, is_active=True)
            
            message = f'Security scan for {scan.vendor.company_name} has failed.'
            if error_message:
                message += f' Error: {error_message}'
            
            for user in users:
                NotificationService.create_notification(
                    user=user,
                    notification_type='scan_failed',
                    title='Scan Failed',
                    message=message,
                    priority='high',
                    content_object=scan
                )
        except Exception as e:
            logger.warning(f"Failed to create scan failed notification: {str(e)}")

