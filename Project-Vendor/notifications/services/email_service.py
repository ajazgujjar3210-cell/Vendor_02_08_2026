"""
Core email service for sending emails across the platform.
"""
from django.core.mail import EmailMultiAlternatives
from django.template import Context, Template
from django.conf import settings
from django.utils import timezone
from typing import List, Optional, Dict, Any
import logging

from notifications.models import EmailTemplate, EmailLog

logger = logging.getLogger(__name__)


class EmailService:
    """Centralized email sending service."""
    
    @staticmethod
    def send_email(
        recipient_email: str,
        subject: str,
        body_html: str = '',
        body_text: str = '',
        recipient_name: str = '',
        cc: Optional[List[str]] = None,
        bcc: Optional[List[str]] = None,
        attachments: Optional[List] = None,
        email_type: str = 'custom',
        template_name: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        async_send: bool = True
    ) -> EmailLog:
        """
        Send an email.
        
        Args:
            recipient_email: Recipient email address
            subject: Email subject
            body_html: HTML email body
            body_text: Plain text email body
            recipient_name: Recipient name
            cc: CC recipients
            bcc: BCC recipients
            attachments: List of attachments
            email_type: Type of email
            template_name: Name of email template to use
            context: Template context variables
            async_send: Whether to send asynchronously via Celery
            
        Returns:
            EmailLog instance
        """
        # Load template if specified
        if template_name:
            try:
                template = EmailTemplate.objects.get(name=template_name, is_active=True)
                # Only override if not provided
                if not subject:
                    subject = template.subject
                if not body_html:
                    body_html = template.body_html
                if not body_text:
                    body_text = template.body_text
            except EmailTemplate.DoesNotExist:
                logger.warning(f"Email template '{template_name}' not found, using provided content")
                # Ensure subject is provided if template doesn't exist
                if not subject:
                    subject = f"Notification from Vendor Assessment Platform"
        
        # Ensure subject is always provided
        if not subject:
            subject = f"Notification from Vendor Assessment Platform"
        
        # Render templates with context
        if context and subject:
            try:
                subject_template = Template(subject)
                template_context = Context(context)
                subject = subject_template.render(template_context)
            except Exception as e:
                logger.warning(f"Error rendering subject template: {str(e)}")
        
        if context and body_html:
            try:
                body_html_template = Template(body_html)
                template_context = Context(context)
                body_html = body_html_template.render(template_context)
            except Exception as e:
                logger.warning(f"Error rendering HTML body template: {str(e)}")
        
        if context and body_text:
            try:
                body_text_template = Template(body_text)
                template_context = Context(context)
                body_text = body_text_template.render(template_context)
            except Exception as e:
                logger.warning(f"Error rendering text body template: {str(e)}")
        
        # Create email log
        email_log = EmailLog.objects.create(
            template=EmailTemplate.objects.filter(name=template_name).first() if template_name else None,
            email_type=email_type,
            recipient_email=recipient_email,
            recipient_name=recipient_name,
            subject=subject,
            body_html=body_html,
            body_text=body_text,
            status='pending'
        )
        
        # Send email
        # Check if async sending is enabled in settings
        use_async = async_send and getattr(settings, 'EMAIL_ASYNC_SEND', False)
        
        if use_async:
            try:
                # Import here to avoid circular import
                from notifications.tasks import send_email_async
                # Try to queue the task
                result = send_email_async.delay(email_log.id, cc, bcc, attachments)
                logger.info(f"Email queued for async sending: {email_log.id}")
            except Exception as e:
                # If Celery/Redis is not available, fall back to synchronous sending
                logger.warning(f"Celery/Redis not available ({str(e)}). Sending email synchronously instead.")
                EmailService._send_email_sync(email_log, cc, bcc, attachments)
        else:
            # Send synchronously (no Redis/Celery required)
            EmailService._send_email_sync(email_log, cc, bcc, attachments)
        
        return email_log
    
    @staticmethod
    def _send_email_sync(
        email_log: EmailLog,
        cc: Optional[List[str]] = None,
        bcc: Optional[List[str]] = None,
        attachments: Optional[List] = None
    ):
        """Send email synchronously."""
        try:
            # Determine from_email based on email provider
            # Gmail doesn't allow sending from arbitrary domains
            email_host = settings.EMAIL_HOST.lower()
            is_gmail = 'gmail' in email_host or 'google' in email_host
            
            if is_gmail:
                # For Gmail, must use EMAIL_HOST_USER as from_email
                from_email = settings.EMAIL_HOST_USER
                if not from_email:
                    raise ValueError('EMAIL_HOST_USER must be set when using Gmail SMTP')
            else:
                # For other providers, use DEFAULT_FROM_EMAIL if available, otherwise EMAIL_HOST_USER
                from_email = settings.DEFAULT_FROM_EMAIL or settings.EMAIL_HOST_USER
            
            # Format with display name if not already formatted
            if '<' not in from_email and '@' in from_email:
                from_email = f"Vendor Assessment Platform <{from_email}>"
            
            email = EmailMultiAlternatives(
                subject=email_log.subject,
                body=email_log.body_text,
                from_email=from_email,
                to=[email_log.recipient_email],
                cc=cc or [],
                bcc=bcc or []
            )
            
            # Add Reply-To header
            # If DEFAULT_FROM_EMAIL is set and different from from_email, use it as reply-to
            if settings.DEFAULT_FROM_EMAIL:
                reply_to_email = settings.DEFAULT_FROM_EMAIL
                if '<' in reply_to_email:
                    # Extract email from "Name <email@domain.com>" format
                    reply_to_email = reply_to_email.split('<')[1].split('>')[0]
                # Only set reply-to if it's different from from_email
                if reply_to_email != from_email.replace('Vendor Assessment Platform <', '').replace('>', ''):
                    email.reply_to = [reply_to_email]
            
            if email_log.body_html:
                email.attach_alternative(email_log.body_html, "text/html")
            
            if attachments:
                for attachment in attachments:
                    email.attach(*attachment)
            
            email.send()
            
            email_log.status = 'sent'
            email_log.sent_at = timezone.now()
            email_log.save()
            
            logger.info(f"Email sent successfully to {email_log.recipient_email}")
            
        except Exception as e:
            email_log.status = 'failed'
            error_message = str(e)
            email_log.error_message = error_message
            email_log.save()
            
            # Provide more helpful error messages for common issues
            error_str = str(e).lower()
            if 'temporary lookup failure' in error_str or 'lookup failure' in error_str:
                logger.error(f"DNS lookup failure when sending email to {email_log.recipient_email}. "
                           f"This usually means the sender domain ({from_email}) is not properly configured. "
                           f"Error: {error_message}")
                raise ValueError(
                    f"Email sending failed: DNS lookup failure for sender domain. "
                    f"When using Gmail SMTP, you must use your Gmail address as the sender. "
                    f"Please check your EMAIL_HOST_USER and DEFAULT_FROM_EMAIL settings. "
                    f"Original error: {error_message}"
                )
            elif 'authentication' in error_str or 'login' in error_str or 'credentials' in error_str:
                logger.error(f"Authentication failed when sending email to {email_log.recipient_email}: {error_message}")
                raise ValueError(
                    f"Email authentication failed. Please check your EMAIL_HOST_USER and EMAIL_HOST_PASSWORD settings. "
                    f"Original error: {error_message}"
                )
            else:
                logger.error(f"Failed to send email to {email_log.recipient_email}: {error_message}")
                raise
    
    @staticmethod
    def send_vendor_questionnaire(
        vendor_email: str,
        vendor_name: str,
        questionnaire_title: str,
        access_token: str,
        deadline: Optional[str] = None,
        questionnaire_url: Optional[str] = None,
        organization_name: Optional[str] = None
    ) -> EmailLog:
        """Send vendor questionnaire email."""
        if not questionnaire_url:
            base_url = settings.EMAIL_BASE_URL
            questionnaire_url = f"{base_url}/api/questionnaires/vendor/{access_token}/"
        
        # Use organization name if provided, otherwise use generic text
        organization_text = f"<strong>{organization_name}</strong>" if organization_name else "We"
        organization_text_plain = organization_name if organization_name else "We"
        organization_greeting = f"{organization_name} would like to conduct your assessment" if organization_name else "We would like to conduct your assessment"
        
        context = {
            'vendor_name': vendor_name,
            'questionnaire_title': questionnaire_title,
            'access_token': access_token,
            'questionnaire_url': questionnaire_url,
            'deadline': deadline or 'Not specified',
            'organization_name': organization_name,
        }
        
        # Default subject and body if template doesn't exist
        default_subject = f"Vendor Assessment Questionnaire: {questionnaire_title}"
        default_body_html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #1e3a8a; border-bottom: 2px solid #1e3a8a; padding-bottom: 10px;">Vendor Assessment Questionnaire</h2>
                <p>Dear {vendor_name},</p>
                <p>We hope this message finds you well.</p>
                <p>{organization_text} would like to conduct a vendor assessment to evaluate your organization's security practices and compliance standards. This assessment is an important part of our vendor risk management process.</p>
                <p>You have been invited to complete the following vendor assessment questionnaire: <strong>{questionnaire_title}</strong></p>
                <p>Please click the button below to access and complete the questionnaire:</p>
                <p style="text-align: center; margin: 30px 0;">
                    <a href="{questionnaire_url}" style="background-color: #1e3a8a; color: white; padding: 12px 30px; text-decoration: none; border-radius: 5px; display: inline-block; font-weight: bold;">Access Questionnaire</a>
                </p>
                <p><strong>Deadline:</strong> {deadline or 'Not specified'}</p>
                <p>If you have any questions or need assistance, please do not hesitate to contact us.</p>
                <p>Thank you for your cooperation and we look forward to working with you.</p>
                <p>Best regards,<br>{organization_name or 'Vendor Assessment Platform'}</p>
            </div>
        </body>
        </html>
        """
        default_body_text = f"""
Vendor Assessment Questionnaire

Dear {vendor_name},

We hope this message finds you well.

{organization_text_plain} would like to conduct a vendor assessment to evaluate your organization's security practices and compliance standards. This assessment is an important part of our vendor risk management process.

You have been invited to complete the following vendor assessment questionnaire: {questionnaire_title}

Please access the questionnaire using this link:
{questionnaire_url}

Deadline: {deadline or 'Not specified'}

If you have any questions or need assistance, please do not hesitate to contact us.

Thank you for your cooperation and we look forward to working with you.

Best regards,
{organization_name or 'Vendor Assessment Platform'}
        """
        
        return EmailService.send_email(
            recipient_email=vendor_email,
            subject=default_subject,
            body_html=default_body_html,
            body_text=default_body_text,
            recipient_name=vendor_name,
            email_type='vendor_questionnaire',
            template_name='vendor_questionnaire',
            context=context,
            async_send=True  # Will fall back to sync if Redis unavailable
        )
    
    @staticmethod
    def send_deadline_reminder(
        vendor_email: str,
        vendor_name: str,
        questionnaire_title: str,
        access_token: str,
        deadline: str,
        days_remaining: int,
        questionnaire_url: Optional[str] = None
    ) -> EmailLog:
        """Send deadline reminder email to POC."""
        if not questionnaire_url:
            base_url = settings.EMAIL_BASE_URL
            questionnaire_url = f"{base_url}/api/questionnaires/vendor/{access_token}/"
        
        context = {
            'vendor_name': vendor_name,
            'questionnaire_title': questionnaire_title,
            'access_token': access_token,
            'questionnaire_url': questionnaire_url,
            'deadline': deadline,
            'days_remaining': days_remaining,
        }
        
        # Default subject and body if template doesn't exist
        default_subject = f"Reminder: Questionnaire Deadline Approaching - {days_remaining} Day{'s' if days_remaining > 1 else ''} Remaining"
        default_body_html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #1e3a8a; border-bottom: 3px solid #00C8FF; padding-bottom: 10px;">
                    Questionnaire Deadline Reminder
                </h2>
                <p>Dear {vendor_name},</p>
                <p>This is a friendly reminder that you have <strong style="color: #dc2626;">{days_remaining} day{'s' if days_remaining > 1 else ''} remaining</strong> to complete the vendor assessment questionnaire: <strong>{questionnaire_title}</strong></p>
                <div style="background-color: #f0f9ff; border-left: 4px solid #00C8FF; padding: 15px; margin: 20px 0;">
                    <p style="margin: 0;"><strong>Deadline:</strong> {deadline}</p>
                    <p style="margin: 5px 0 0 0;"><strong>Days Remaining:</strong> {days_remaining}</p>
                </div>
                <p>Please click the link below to access and complete the questionnaire:</p>
                <p style="text-align: center; margin: 30px 0;">
                    <a href="{questionnaire_url}" style="background: linear-gradient(135deg, #00C8FF 0%, #0066FF 100%); color: white; padding: 12px 30px; text-decoration: none; border-radius: 8px; display: inline-block; font-weight: bold; box-shadow: 0 4px 15px rgba(0, 200, 255, 0.3);">
                        Complete Questionnaire
                    </a>
                </p>
                <p style="color: #dc2626; font-weight: bold;">⚠️ Please complete the questionnaire before the deadline to avoid any delays.</p>
                <p>If you have any questions or need assistance, please contact us.</p>
                <p>Best regards,<br><strong>Vendor Assessment Platform</strong></p>
            </div>
        </body>
        </html>
        """
        default_body_text = f"""
        Questionnaire Deadline Reminder
        
        Dear {vendor_name},
        
        This is a friendly reminder that you have {days_remaining} day{'s' if days_remaining > 1 else ''} remaining to complete the vendor assessment questionnaire: {questionnaire_title}
        
        Deadline: {deadline}
        Days Remaining: {days_remaining}
        
        Please access the questionnaire using this link:
        {questionnaire_url}
        
        ⚠️ Please complete the questionnaire before the deadline to avoid any delays.
        
        If you have any questions or need assistance, please contact us.
        
        Best regards,
        Vendor Assessment Platform
        """
        
        return EmailService.send_email(
            recipient_email=vendor_email,
            subject=default_subject,
            body_html=default_body_html,
            body_text=default_body_text,
            recipient_name=vendor_name,
            email_type='deadline_reminder',
            template_name='deadline_reminder',
            context=context
        )
    
    @staticmethod
    def send_assessment_reminder(
        vendor_email: str,
        vendor_name: str,
        questionnaire_title: str,
        days_remaining: int
    ) -> EmailLog:
        """Send assessment reminder email."""
        context = {
            'vendor_name': vendor_name,
            'questionnaire_title': questionnaire_title,
            'days_remaining': days_remaining,
        }
        
        default_subject = f"Assessment Reminder: {questionnaire_title}"
        default_body_html = f"<p>Dear {vendor_name},</p><p>This is a reminder that you have {days_remaining} days remaining to complete the questionnaire: {questionnaire_title}</p>"
        default_body_text = f"Dear {vendor_name},\n\nThis is a reminder that you have {days_remaining} days remaining to complete the questionnaire: {questionnaire_title}"
        
        return EmailService.send_email(
            recipient_email=vendor_email,
            subject=default_subject,
            body_html=default_body_html,
            body_text=default_body_text,
            recipient_name=vendor_name,
            email_type='assessment_reminder',
            template_name='assessment_reminder',
            context=context,
            async_send=True
        )
    
    @staticmethod
    def send_approval_notification(
        vendor_email: str,
        vendor_name: str,
        assessment_title: str,
        approved: bool = True,
        notes: Optional[str] = None
    ) -> EmailLog:
        """Send approval/rejection notification email."""
        email_type = 'approval_notification' if approved else 'rejection_notification'
        template_name = 'approval_notification' if approved else 'rejection_notification'
        
        context = {
            'vendor_name': vendor_name,
            'assessment_title': assessment_title,
            'approved': approved,
            'notes': notes or '',
        }
        
        default_subject = f"Assessment {'Approved' if approved else 'Rejected'}: {assessment_title}"
        default_body_html = f"<p>Dear {vendor_name},</p><p>Your assessment '{assessment_title}' has been {'approved' if approved else 'rejected'}.</p>"
        if notes:
            default_body_html += f"<p>Notes: {notes}</p>"
        default_body_text = f"Dear {vendor_name},\n\nYour assessment '{assessment_title}' has been {'approved' if approved else 'rejected'}."
        if notes:
            default_body_text += f"\n\nNotes: {notes}"
        
        return EmailService.send_email(
            recipient_email=vendor_email,
            subject=default_subject,
            body_html=default_body_html,
            body_text=default_body_text,
            recipient_name=vendor_name,
            email_type=email_type,
            template_name=template_name,
            context=context,
            async_send=True
        )
    
    @staticmethod
    def send_platform_notification(
        recipient_email: str,
        recipient_name: str,
        subject: str,
        message: str
    ) -> EmailLog:
        """Send platform-wide notification email."""
        context = {
            'recipient_name': recipient_name,
            'message': message,
        }
        
        return EmailService.send_email(
            recipient_email=recipient_email,
            recipient_name=recipient_name,
            subject=subject,
            body_html=f"<p>{message}</p>",
            body_text=message,
            email_type='platform_notification',
            async_send=True
        )
    
    @staticmethod
    def send_scan_completion_notification(
        vendor_email: str,
        vendor_name: str,
        scan_type: str,
        risk_score: float,
        findings_count: int
    ) -> EmailLog:
        """Send security scan completion notification."""
        context = {
            'vendor_name': vendor_name,
            'scan_type': scan_type,
            'risk_score': risk_score,
            'findings_count': findings_count,
        }
        
        default_subject = f"Security Scan Completed: {scan_type}"
        default_body_html = f"<p>Dear {vendor_name},</p><p>Your {scan_type} security scan has been completed.</p><p>Risk Score: {risk_score}%</p><p>Findings: {findings_count}</p>"
        default_body_text = f"Dear {vendor_name},\n\nYour {scan_type} security scan has been completed.\n\nRisk Score: {risk_score}%\nFindings: {findings_count}"
        
        return EmailService.send_email(
            recipient_email=vendor_email,
            subject=default_subject,
            body_html=default_body_html,
            body_text=default_body_text,
            recipient_name=vendor_name,
            email_type='scan_completion',
            template_name='scan_completion',
            context=context,
            async_send=True
        )

