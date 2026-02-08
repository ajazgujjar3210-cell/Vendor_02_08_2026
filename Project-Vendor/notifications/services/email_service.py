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
        organization_name: Optional[str] = None,
        contact_email: Optional[str] = None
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
            'contact_email': contact_email,
        }
        
        contact_email_display = contact_email or None
        contact_line_html = (
            f'If you have any questions or need assistance, please contact us at '
            f'<a href="mailto:{contact_email}" style="color: #1d4ed8; text-decoration: none;">{contact_email}</a> and we will be glad to help.'
            if contact_email_display
            else 'If you have any questions or need assistance, please contact your assessment team and we will be glad to help.'
        )
        contact_line_text = (
            f"If you have questions or need assistance, contact us at {contact_email_display}."
            if contact_email_display
            else "If you have questions or need assistance, contact your assessment team."
        )
        
        # Default subject and body if template doesn't exist
        default_subject = f"Vendor Assessment Questionnaire: {questionnaire_title}"
        default_body_html = f"""
        <html>
        <body style="margin: 0; padding: 0; background-color: #f4f6f8; font-family: 'Segoe UI', Arial, sans-serif; color: #243042;">
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color: #f4f6f8; padding: 24px 0;">
                <tr>
                    <td align="center">
                        <table role="presentation" width="640" cellspacing="0" cellpadding="0" style="background-color: #ffffff; border: 1px solid #e5e7eb; border-radius: 12px; box-shadow: 0 6px 24px rgba(15, 23, 42, 0.08); overflow: hidden;">
                            <tr>
                                <td style="padding: 20px 28px; background: linear-gradient(90deg, #0f172a 0%, #1d4ed8 100%); color: #ffffff;">
                                    <div style="font-size: 20px; font-weight: 700;">Vendor Assessment Questionnaire</div>
                                    <div style="margin-top: 6px; font-size: 13px; color: #e0e7ff;">Invitation to complete: {questionnaire_title}</div>
                                </td>
                            </tr>
                            <tr>
                                <td style="padding: 28px;">
                                    <p style="font-size: 16px; margin: 0 0 12px;">Dear {vendor_name},</p>
                                    <p style="margin: 0 0 12px;">{organization_text} would like to conduct a focused security and compliance review with your team. Your participation is a key part of our vendor risk management program.</p>
                                    <p style="margin: 0 0 16px;">Please review and complete the questionnaire at your earliest convenience. The details are below for quick reference.</p>

                                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin: 18px 0 22px; border: 1px solid #e2e8f0; border-radius: 10px; background-color: #f8fafc;">
                                        <tr>
                                            <td style="padding: 12px 16px; font-size: 14px; font-weight: 600; color: #0f172a; width: 34%;">Questionnaire</td>
                                            <td style="padding: 12px 16px; font-size: 14px; color: #0f172a;">{questionnaire_title}</td>
                                        </tr>
                                        <tr>
                                            <td style="padding: 12px 16px; font-size: 14px; font-weight: 600; color: #0f172a;">Deadline</td>
                                            <td style="padding: 12px 16px; font-size: 14px; color: #0f172a;">{deadline or 'Not specified'}</td>
                                        </tr>
                                        <tr>
                                            <td style="padding: 12px 16px; font-size: 14px; font-weight: 600; color: #0f172a;">Access link</td>
                                            <td style="padding: 12px 16px; font-size: 14px;">
                                                <a href="{questionnaire_url}" style="color: #1d4ed8; text-decoration: none;">{questionnaire_url}</a>
                                            </td>
                                        </tr>
                                    </table>

                                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                                        <tr>
                                            <td align="center" style="padding: 6px 0 22px;">
                                                <a href="{questionnaire_url}" style="display: inline-block; background-color: #1d4ed8; color: #ffffff; padding: 14px 32px; font-weight: 700; font-size: 15px; text-decoration: none; border-radius: 8px; letter-spacing: 0.2px;">Access Questionnaire</a>
                                            </td>
                                        </tr>
                                    </table>

                                    <p style="margin: 0 0 12px; font-weight: 600; color: #0f172a;">What to expect</p>
                                    <ul style="margin: 0 0 18px 18px; padding: 0; color: #4b5563; line-height: 1.6;">
                                        <li>Content focuses on security controls, compliance posture, and supporting evidence.</li>
                                        <li>You can pause and return to the questionnaire at any time using the same link.</li>
                                        <li>If needed, you may forward this invitation to the appropriate colleague to complete.</li>
                                    </ul>

                                    <p style="margin: 0 0 12px;">{contact_line_html}</p>
                                    <p style="margin: 0;">Thank you for your collaboration.</p>
                                    <p style="margin: 18px 0 0; font-weight: 600;">Best regards,<br>{organization_name or 'Vendor Assessment Platform'}</p>
                                </td>
                            </tr>
                        </table>
                    </td>
                </tr>
            </table>
        </body>
        </html>
        """
        default_body_text = f"""
Vendor Assessment Questionnaire

Dear {vendor_name},

{organization_text_plain} would like to conduct a focused security and compliance review with your team as part of our vendor risk management program.

Questionnaire: {questionnaire_title}
Deadline: {deadline or 'Not specified'}
Access link: {questionnaire_url}

What to expect:
- Questions on security controls, compliance posture, and supporting evidence.
- You can pause and return anytime using the same link.
- Feel free to forward this invitation to the colleague best suited to respond.

{contact_line_text}

Thank you for your collaboration.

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
        questionnaire_url: Optional[str] = None,
        contact_email: Optional[str] = None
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
            'contact_email': contact_email,
        }
        
        # Build contact line with email if provided
        contact_email_display = contact_email or None
        contact_line_html = (
            f'If you have any questions or need assistance, please contact us at '
            f'<a href="mailto:{contact_email}" style="color: #1d4ed8; text-decoration: none;">{contact_email}</a> and we will be glad to help.'
            if contact_email_display
            else 'If you have any questions or need assistance, please contact us.'
        )
        contact_line_text = (
            f"If you have any questions or need assistance, please contact us at {contact_email_display} and we will be glad to help."
            if contact_email_display
            else "If you have any questions or need assistance, please contact us."
        )
        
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
                <p>This is a reminder that you have <strong style="color: #dc2626;">{days_remaining} day{'s' if days_remaining > 1 else ''} remaining</strong> to complete the assessment : <strong>{questionnaire_title}</strong></p>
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
                <p>{contact_line_html}</p>
                <p>Best regards,<br><strong>Vendor Assessment Platform</strong></p>
            </div>
        </body>
        </html>
        """
        default_body_text = f"""
        Questionnaire Deadline Reminder
        
        Dear {vendor_name},
        
        This is a reminder that you have {days_remaining} day{'s' if days_remaining > 1 else ''} remaining to complete the assessment : {questionnaire_title}
        
        Deadline: {deadline}
        Days Remaining: {days_remaining}
        
        Please access the questionnaire using this link:
        {questionnaire_url}
        
        ⚠️ Please complete the questionnaire before the deadline to avoid any delays.
        
        {contact_line_text}
        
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
        notes: Optional[str] = None,
        project_name: Optional[str] = None
    ) -> EmailLog:
        """Send approval/rejection notification email. Include project name when provided."""
        email_type = 'approval_notification' if approved else 'rejection_notification'
        template_name = 'approval_notification' if approved else 'rejection_notification'
        
        project_display = (project_name or '').strip()
        status_text = 'Approved' if approved else 'Rejected'
        status_color = '#10b981' if approved else '#ef4444'  # Green for approved, red for rejected
        status_bg_color = '#d1fae5' if approved else '#fee2e2'  # Light green/red background
        status_icon = '✓' if approved else '✗'
        
        context = {
            'vendor_name': vendor_name,
            'assessment_title': assessment_title,
            'approved': approved,
            'notes': notes or '',
            'project_name': project_display,
        }
        
        default_subject = f"Assessment {status_text}: {assessment_title}"
        if project_display:
            default_subject += f" (Project: {project_display})"
        
        # Professional HTML email template
        default_body_html = f"""
        <html>
        <body style="margin: 0; padding: 0; background-color: #f4f6f8; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; color: #243042; -webkit-font-smoothing: antialiased; -moz-osx-font-smoothing: grayscale;">
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color: #f4f6f8; padding: 24px 0;">
                <tr>
                    <td align="center">
                        <table role="presentation" width="640" cellspacing="0" cellpadding="0" style="background-color: #ffffff; border: 1px solid #e5e7eb; border-radius: 12px; box-shadow: 0 6px 24px rgba(15, 23, 42, 0.08); overflow: hidden;">
                            <!-- Header -->
                            <tr>
                                <td style="padding: 28px 32px; background: linear-gradient(135deg, #0f172a 0%, #1d4ed8 100%); color: #ffffff;">
                                    <div style="font-size: 24px; font-weight: 700; letter-spacing: -0.5px; margin-bottom: 8px;">Assessment {status_text}</div>
                                    <div style="font-size: 14px; color: #e0e7ff; opacity: 0.95;">Vendor Assessment Platform</div>
                                </td>
                            </tr>
                            
                            <!-- Status Badge -->
                            <tr>
                                <td style="padding: 0 32px; padding-top: 24px;">
                                    <div style="display: inline-block; background-color: {status_bg_color}; color: {status_color}; padding: 12px 20px; border-radius: 8px; font-weight: 600; font-size: 15px; margin-bottom: 8px;">
                                        <span style="font-size: 18px; margin-right: 8px; vertical-align: middle;">{status_icon}</span>
                                        <span style="vertical-align: middle;">Assessment {status_text}</span>
                                    </div>
                                </td>
                            </tr>
                            
                            <!-- Main Content -->
                            <tr>
                                <td style="padding: 24px 32px 32px;">
                                    <p style="font-size: 16px; line-height: 1.6; margin: 0 0 20px; color: #0f172a;">Dear {vendor_name},</p>
                                    
                                    <p style="font-size: 15px; line-height: 1.7; margin: 0 0 24px; color: #475569;">
                                        We are pleased to inform you that your assessment has been <strong style="color: {status_color};">{status_text.lower()}</strong> following our review process. Your participation and cooperation throughout this assessment are greatly appreciated.
                                    </p>
                                    
                                    <!-- Assessment Details Card -->
                                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin: 0 0 24px; border: 1px solid #e2e8f0; border-radius: 10px; background-color: #f8fafc; overflow: hidden;">
                                        <tr>
                                            <td style="padding: 20px;">
                                                <div style="font-size: 13px; font-weight: 600; color: #64748b; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 16px;">Assessment Details</div>
                                                
                                                <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                                                    <tr>
                                                        <td style="padding: 10px 0; border-bottom: 1px solid #e2e8f0;">
                                                            <div style="font-size: 13px; font-weight: 600; color: #64748b; margin-bottom: 4px;">Assessment Title</div>
                                                            <div style="font-size: 15px; color: #0f172a; font-weight: 500;">{assessment_title}</div>
                                                        </td>
                                                    </tr>
                                                    {f'''
                                                    <tr>
                                                        <td style="padding: 10px 0; border-bottom: 1px solid #e2e8f0;">
                                                            <div style="font-size: 13px; font-weight: 600; color: #64748b; margin-bottom: 4px;">Project</div>
                                                            <div style="font-size: 15px; color: #0f172a; font-weight: 500;">{project_display}</div>
                                                        </td>
                                                    </tr>
                                                    ''' if project_display else ''}
                                                    <tr>
                                                        <td style="padding: 10px 0;">
                                                            <div style="font-size: 13px; font-weight: 600; color: #64748b; margin-bottom: 4px;">Status</div>
                                                            <div style="font-size: 15px; color: {status_color}; font-weight: 600;">{status_text}</div>
                                                        </td>
                                                    </tr>
                                                </table>
                                            </td>
                                        </tr>
                                    </table>
                                    
                                    {f'''
                                    <!-- Notes Section -->
                                    <div style="background-color: #fef3c7; border-left: 4px solid #f59e0b; padding: 16px 20px; border-radius: 8px; margin: 0 0 24px;">
                                        <div style="font-size: 13px; font-weight: 600; color: #92400e; margin-bottom: 8px; text-transform: uppercase; letter-spacing: 0.5px;">Additional Notes</div>
                                        <div style="font-size: 14px; line-height: 1.6; color: #78350f;">{notes}</div>
                                    </div>
                                    ''' if notes else ''}
                                    
                                    <!-- Next Steps Section -->
                                    <div style="background-color: #eff6ff; border-left: 4px solid #3b82f6; padding: 16px 20px; border-radius: 8px; margin: 0 0 24px;">
                                        <div style="font-size: 13px; font-weight: 600; color: #1e40af; margin-bottom: 8px; text-transform: uppercase; letter-spacing: 0.5px;">Next Steps</div>
                                        <div style="font-size: 14px; line-height: 1.6; color: #1e3a8a;">
                                            {'Your assessment has been successfully approved. You may proceed with the next steps as outlined in your agreement. If you have any questions or require further clarification, please do not hesitate to contact our team.' if approved else 'If you have questions about this decision or would like to discuss next steps, please contact our assessment team. We are here to assist you throughout this process.'}
                                        </div>
                                    </div>
                                    
                                    <!-- Closing -->
                                    <p style="font-size: 15px; line-height: 1.7; margin: 0 0 12px; color: #475569;">
                                        Thank you for your cooperation and commitment to maintaining high standards of security and compliance.
                                    </p>
                                    
                                    <p style="margin: 24px 0 0; font-size: 15px; line-height: 1.6;">
                                        <span style="font-weight: 600; color: #0f172a;">Best regards,</span><br>
                                        <span style="color: #64748b;">Vendor Assessment Platform</span>
                                    </p>
                                </td>
                            </tr>
                            
                            <!-- Footer -->
                            <tr>
                                <td style="padding: 24px 32px; background-color: #f8fafc; border-top: 1px solid #e2e8f0;">
                                    <div style="font-size: 12px; color: #94a3b8; line-height: 1.6; text-align: center;">
                                        <p style="margin: 0 0 8px;">This is an automated notification from the Vendor Assessment Platform.</p>
                                        <p style="margin: 0;">Please do not reply to this email. For inquiries, contact your assessment coordinator.</p>
                                    </div>
                                </td>
                            </tr>
                        </table>
                    </td>
                </tr>
            </table>
        </body>
        </html>
        """
        
        # Professional plain text version
        default_body_text = f"""
Assessment {status_text} - Vendor Assessment Platform

Dear {vendor_name},

We are pleased to inform you that your assessment has been {status_text.lower()} following our review process. Your participation and cooperation throughout this assessment are greatly appreciated.

ASSESSMENT DETAILS
─────────────────────────────────────────────────────────
Assessment Title: {assessment_title}
{f'Project: {project_display}' if project_display else ''}
Status: {status_text}

{f'ADDITIONAL NOTES\n─────────────────────────────────────────────────────────\n{notes}\n' if notes else ''}
NEXT STEPS
─────────────────────────────────────────────────────────
{'Your assessment has been successfully approved. You may proceed with the next steps as outlined in your agreement. If you have any questions or require further clarification, please do not hesitate to contact our team.' if approved else 'If you have questions about this decision or would like to discuss next steps, please contact our assessment team. We are here to assist you throughout this process.'}

Thank you for your cooperation and commitment to maintaining high standards of security and compliance.

Best regards,
Vendor Assessment Platform

─────────────────────────────────────────────────────────
This is an automated notification from the Vendor Assessment Platform.
Please do not reply to this email. For inquiries, contact your assessment coordinator.
        """
        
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
    
    @staticmethod
    def send_scan_results_email(
        vendor_email: str,
        vendor_name: str,
        scan_type: str,
        target_url: str,
        risk_score: float,
        findings: list,
        scan_date: str,
        organization_name: Optional[str] = None,
        contact_email: Optional[str] = None,
        discovered_assets: Optional[list] = None
    ) -> EmailLog:
        """
        Send professional enterprise-level email with scan/discovery results to vendor.
        
        Args:
            vendor_email: Vendor contact email
            vendor_name: Vendor company name
            scan_type: Type of scan (quick, standard, asset_discovery)
            target_url: Target URL that was scanned
            risk_score: Risk score percentage
            findings: List of findings with severity, title, description, etc.
            scan_date: Date when scan was completed
            organization_name: Name of the organization conducting the scan
            contact_email: Contact email for questions
            
        Returns:
            EmailLog instance
        """
        # Calculate findings by severity
        critical_findings = [f for f in findings if f.get('severity') == 'critical']
        high_findings = [f for f in findings if f.get('severity') == 'high']
        medium_findings = [f for f in findings if f.get('severity') == 'medium']
        low_findings = [f for f in findings if f.get('severity') == 'low']
        info_findings = [f for f in findings if f.get('severity') == 'info']
        
        critical_count = len(critical_findings)
        high_count = len(high_findings)
        medium_count = len(medium_findings)
        low_count = len(low_findings)
        info_count = len(info_findings)
        total_findings = len(findings)
        
        # Determine scan type display name
        scan_type_display = {
            'quick': 'Quick Security Scan',
            'standard': 'Standard Security Scan',
            'deep': 'Deep Security Scan',
            'asset_discovery': 'Asset Discovery Assessment'
        }.get(scan_type, scan_type.replace('_', ' ').title())
        
        # Risk score color coding
        if risk_score >= 70:
            risk_color = '#dc2626'  # Red
            risk_level = 'High'
        elif risk_score >= 40:
            risk_color = '#ea580c'  # Orange
            risk_level = 'Medium'
        elif risk_score >= 20:
            risk_color = '#f59e0b'  # Amber
            risk_level = 'Low-Medium'
        else:
            risk_color = '#10b981'  # Green
            risk_level = 'Low'
        
        # Check if this is an asset discovery scan
        is_asset_discovery = scan_type == 'asset_discovery'
        discovered_assets_list = discovered_assets or []
        assets_count = len(discovered_assets_list)
        
        # Build findings summary HTML
        findings_summary_html = ""
        if is_asset_discovery:
            # For asset discovery, show assets discovered instead of findings
            findings_summary_html = f"""
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin: 20px 0; border: 1px solid #e2e8f0; border-radius: 10px; background-color: #f8fafc; overflow: hidden;">
                <tr>
                    <td style="padding: 20px;">
                        <div style="font-size: 14px; font-weight: 600; color: #0f172a; margin-bottom: 16px; text-transform: uppercase; letter-spacing: 0.5px;">Discovery Summary</div>
                        <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                            <tr>
                                <td style="padding: 12px 0;">
                                    <span style="display: inline-block; width: 12px; height: 12px; background-color: #3b82f6; border-radius: 50%; margin-right: 8px; vertical-align: middle;"></span>
                                    <span style="font-size: 16px; color: #0f172a; font-weight: 600;">Assets Discovered:</span>
                                    <span style="font-size: 16px; color: #0f172a; margin-left: 8px; font-weight: 700;">{assets_count}</span>
                                </td>
                            </tr>
                        </table>
                    </td>
                </tr>
            </table>
            """
        elif total_findings > 0:
            findings_summary_html = f"""
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin: 20px 0; border: 1px solid #e2e8f0; border-radius: 10px; background-color: #f8fafc; overflow: hidden;">
                <tr>
                    <td style="padding: 20px;">
                        <div style="font-size: 14px; font-weight: 600; color: #0f172a; margin-bottom: 16px; text-transform: uppercase; letter-spacing: 0.5px;">Findings Summary</div>
                        <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                            <tr>
                                <td style="padding: 8px 0; border-bottom: 1px solid #e2e8f0;">
                                    <span style="display: inline-block; width: 12px; height: 12px; background-color: #dc2626; border-radius: 50%; margin-right: 8px; vertical-align: middle;"></span>
                                    <span style="font-size: 14px; color: #0f172a; font-weight: 600;">Critical:</span>
                                    <span style="font-size: 14px; color: #0f172a; margin-left: 8px;">{critical_count}</span>
                                </td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0; border-bottom: 1px solid #e2e8f0;">
                                    <span style="display: inline-block; width: 12px; height: 12px; background-color: #ea580c; border-radius: 50%; margin-right: 8px; vertical-align: middle;"></span>
                                    <span style="font-size: 14px; color: #0f172a; font-weight: 600;">High:</span>
                                    <span style="font-size: 14px; color: #0f172a; margin-left: 8px;">{high_count}</span>
                                </td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0; border-bottom: 1px solid #e2e8f0;">
                                    <span style="display: inline-block; width: 12px; height: 12px; background-color: #f59e0b; border-radius: 50%; margin-right: 8px; vertical-align: middle;"></span>
                                    <span style="font-size: 14px; color: #0f172a; font-weight: 600;">Medium:</span>
                                    <span style="font-size: 14px; color: #0f172a; margin-left: 8px;">{medium_count}</span>
                                </td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0; border-bottom: 1px solid #e2e8f0;">
                                    <span style="display: inline-block; width: 12px; height: 12px; background-color: #3b82f6; border-radius: 50%; margin-right: 8px; vertical-align: middle;"></span>
                                    <span style="font-size: 14px; color: #0f172a; font-weight: 600;">Low:</span>
                                    <span style="font-size: 14px; color: #0f172a; margin-left: 8px;">{low_count}</span>
                                </td>
                            </tr>
                            <tr>
                                <td style="padding: 8px 0;">
                                    <span style="display: inline-block; width: 12px; height: 12px; background-color: #6b7280; border-radius: 50%; margin-right: 8px; vertical-align: middle;"></span>
                                    <span style="font-size: 14px; color: #0f172a; font-weight: 600;">Info:</span>
                                    <span style="font-size: 14px; color: #0f172a; margin-left: 8px;">{info_count}</span>
                                </td>
                            </tr>
                        </table>
                    </td>
                </tr>
            </table>
            """
        
        # Build discovered assets HTML (for asset discovery scans)
        discovered_assets_html = ""
        if is_asset_discovery and assets_count > 0:
            # Show ALL discovered assets
            discovered_assets_html = """
            <div style="margin: 24px 0;">
                <div style="font-size: 15px; font-weight: 600; color: #0f172a; margin-bottom: 16px;">Discovered Assets</div>
                <div style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 16px; max-height: 600px; overflow-y: auto;">
            """
            
            for idx, asset in enumerate(discovered_assets_list, 1):
                asset_display = str(asset).strip()
                # Alternate background colors for better readability
                bg_color = '#ffffff' if idx % 2 == 1 else '#f8fafc'
                discovered_assets_html += f"""
                    <div style="padding: 8px 12px; margin-bottom: 2px; background-color: {bg_color}; border-left: 3px solid #3b82f6; border-radius: 4px; font-family: 'Courier New', monospace; font-size: 13px; color: #0f172a;">
                        {idx}. {asset_display}
                    </div>
                """
            
            discovered_assets_html += """
                </div>
            </div>
            """
        
        # Build detailed findings HTML (show top findings by severity)
        detailed_findings_html = ""
        if not is_asset_discovery and total_findings > 0:
            # Show up to 10 most critical findings
            findings_to_show = (critical_findings[:5] + high_findings[:3] + medium_findings[:2])[:10]
            
            if findings_to_show:
                detailed_findings_html = """
                <div style="margin: 24px 0;">
                    <div style="font-size: 15px; font-weight: 600; color: #0f172a; margin-bottom: 16px;">Key Findings</div>
                """
                
                for idx, finding in enumerate(findings_to_show, 1):
                    severity = finding.get('severity', 'info')
                    title = finding.get('title', 'Untitled Finding')
                    description = finding.get('description', 'No description available.')
                    # Truncate description if too long
                    if len(description) > 300:
                        description = description[:300] + "..."
                    
                    severity_colors = {
                        'critical': {'bg': '#fee2e2', 'border': '#dc2626', 'text': '#991b1b'},
                        'high': {'bg': '#ffedd5', 'border': '#ea580c', 'text': '#9a3412'},
                        'medium': {'bg': '#fef3c7', 'border': '#f59e0b', 'text': '#92400e'},
                        'low': {'bg': '#dbeafe', 'border': '#3b82f6', 'text': '#1e40af'},
                        'info': {'bg': '#f3f4f6', 'border': '#6b7280', 'text': '#374151'}
                    }
                    sev_style = severity_colors.get(severity, severity_colors['info'])
                    
                    detailed_findings_html += f"""
                    <div style="background-color: {sev_style['bg']}; border-left: 4px solid {sev_style['border']}; padding: 16px; margin-bottom: 12px; border-radius: 6px;">
                        <div style="display: flex; align-items: center; margin-bottom: 8px;">
                            <span style="background-color: {sev_style['border']}; color: #ffffff; padding: 4px 10px; border-radius: 4px; font-size: 11px; font-weight: 600; text-transform: uppercase; margin-right: 10px;">{severity}</span>
                            <span style="font-size: 14px; font-weight: 600; color: #0f172a;">{idx}. {title}</span>
                        </div>
                        <div style="font-size: 13px; color: #475569; line-height: 1.6; margin-top: 8px;">{description}</div>
                    </div>
                    """
                
                detailed_findings_html += "</div>"
        
        # Contact information
        contact_email_display = contact_email or None
        contact_line_html = (
            f'If you have any questions or need clarification regarding these findings, please contact us at '
            f'<a href="mailto:{contact_email}" style="color: #1d4ed8; text-decoration: none; font-weight: 600;">{contact_email}</a>.'
            if contact_email_display
            else 'If you have any questions or need clarification regarding these findings, please contact your assessment team.'
        )
        contact_line_text = (
            f"If you have any questions or need clarification regarding these findings, please contact us at {contact_email_display}."
            if contact_email_display
            else "If you have any questions or need clarification regarding these findings, please contact your assessment team."
        )
        
        organization_display = organization_name or 'Vendor Assessment Platform'
        
        context = {
            'vendor_name': vendor_name,
            'scan_type': scan_type_display,
            'target_url': target_url,
            'risk_score': risk_score,
            'risk_level': risk_level,
            'total_findings': total_findings,
            'critical_count': critical_count,
            'high_count': high_count,
            'medium_count': medium_count,
            'low_count': low_count,
            'info_count': info_count,
            'scan_date': scan_date,
            'organization_name': organization_display,
            'contact_email': contact_email_display,
        }
        
        default_subject = f"Security Assessment Results: {scan_type_display} - {vendor_name}"
        
        # Professional HTML email template
        default_body_html = f"""
        <html>
        <body style="margin: 0; padding: 0; background-color: #f4f6f8; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; color: #243042; -webkit-font-smoothing: antialiased; -moz-osx-font-smoothing: grayscale;">
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color: #f4f6f8; padding: 24px 0;">
                <tr>
                    <td align="center">
                        <table role="presentation" width="640" cellspacing="0" cellpadding="0" style="background-color: #ffffff; border: 1px solid #e5e7eb; border-radius: 12px; box-shadow: 0 6px 24px rgba(15, 23, 42, 0.08); overflow: hidden;">
                            <!-- Header -->
                            <tr>
                                <td style="padding: 28px 32px; background: linear-gradient(135deg, #0f172a 0%, #1d4ed8 100%); color: #ffffff;">
                                    <div style="font-size: 24px; font-weight: 700; letter-spacing: -0.5px; margin-bottom: 8px;">Security Assessment Results</div>
                                    <div style="font-size: 14px; color: #e0e7ff; opacity: 0.95;">{organization_display}</div>
                                </td>
                            </tr>
                            
                            <!-- Main Content -->
                            <tr>
                                <td style="padding: 32px;">
                                    <p style="font-size: 16px; line-height: 1.6; margin: 0 0 20px; color: #0f172a;">Dear {vendor_name},</p>
                                    
                                    <p style="font-size: 15px; line-height: 1.7; margin: 0 0 24px; color: #475569;">
                                        We have completed a {scan_type_display.lower()} of your infrastructure. This email contains a summary of the assessment results and key findings identified during the evaluation.
                                    </p>
                                    
                                    <!-- Assessment Overview Card -->
                                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin: 0 0 24px; border: 1px solid #e2e8f0; border-radius: 10px; background-color: #f8fafc; overflow: hidden;">
                                        <tr>
                                            <td style="padding: 20px;">
                                                <div style="font-size: 13px; font-weight: 600; color: #64748b; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 16px;">Assessment Overview</div>
                                                
                                                <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                                                    <tr>
                                                        <td style="padding: 10px 0; border-bottom: 1px solid #e2e8f0;">
                                                            <div style="font-size: 13px; font-weight: 600; color: #64748b; margin-bottom: 4px;">Assessment Type</div>
                                                            <div style="font-size: 15px; color: #0f172a; font-weight: 500;">{scan_type_display}</div>
                                                        </td>
                                                    </tr>
                                                    <tr>
                                                        <td style="padding: 10px 0; border-bottom: 1px solid #e2e8f0;">
                                                            <div style="font-size: 13px; font-weight: 600; color: #64748b; margin-bottom: 4px;">Target</div>
                                                            <div style="font-size: 15px; color: #0f172a; font-weight: 500;">{target_url or 'N/A'}</div>
                                                        </td>
                                                    </tr>
                                                    <tr>
                                                        <td style="padding: 10px 0; {'border-bottom: 1px solid #e2e8f0;' if not is_asset_discovery else ''}">
                                                            <div style="font-size: 13px; font-weight: 600; color: #64748b; margin-bottom: 4px;">Completion Date</div>
                                                            <div style="font-size: 15px; color: #0f172a; font-weight: 500;">{scan_date}</div>
                                                        </td>
                                                    </tr>
                                                    {f'''<tr>
                                                        <td style="padding: 10px 0;">
                                                            <div style="font-size: 13px; font-weight: 600; color: #64748b; margin-bottom: 4px;">Overall Risk Score</div>
                                                            <div style="display: flex; align-items: center; gap: 12px;">
                                                                <div style="font-size: 20px; color: {risk_color}; font-weight: 700;">{risk_score}%</div>
                                                                <div style="background-color: {risk_color}15; color: {risk_color}; padding: 4px 12px; border-radius: 4px; font-size: 12px; font-weight: 600;">{risk_level} Risk</div>
                                                            </div>
                                                        </td>
                                                    </tr>''' if not is_asset_discovery else ''}
                                                </table>
                                            </td>
                                        </tr>
                                    </table>
                                    
                                    {findings_summary_html}
                                    
                                    {discovered_assets_html}
                                    
                                    {detailed_findings_html}
                                    
                                    <!-- Next Steps Section -->
                                    <div style="background-color: #eff6ff; border-left: 4px solid #3b82f6; padding: 16px 20px; border-radius: 8px; margin: 24px 0;">
                                        <div style="font-size: 13px; font-weight: 600; color: #1e40af; margin-bottom: 8px; text-transform: uppercase; letter-spacing: 0.5px;">Recommended Next Steps</div>
                                        <div style="font-size: 14px; line-height: 1.6; color: #1e3a8a;">
                                            <ul style="margin: 0; padding-left: 20px; color: #1e3a8a;">
                                                {'<li style="margin-bottom: 6px;">Review the discovered assets and verify their ownership and purpose</li><li style="margin-bottom: 6px;">Ensure all discovered assets are properly managed and secured</li><li style="margin-bottom: 6px;">Update your asset inventory with the newly discovered assets</li><li>Schedule regular asset discovery assessments to maintain an up-to-date inventory</li>' if is_asset_discovery else '<li style="margin-bottom: 6px;">Review the findings and prioritize remediation based on severity</li><li style="margin-bottom: 6px;">Address critical and high-severity findings as a priority</li><li style="margin-bottom: 6px;">Implement recommended remediation steps for each finding</li><li>Schedule a follow-up assessment to verify remediation efforts</li>'}
                                            </ul>
                                        </div>
                                    </div>
                                    
                                    <!-- Closing -->
                                    <p style="font-size: 15px; line-height: 1.7; margin: 24px 0 12px; color: #475569;">
                                        {contact_line_html}
                                    </p>
                                    
                                    <p style="font-size: 15px; line-height: 1.7; margin: 0 0 12px; color: #475569;">
                                        We appreciate your cooperation in this security assessment process and look forward to working with you to address any identified concerns.
                                    </p>
                                    
                                    <p style="margin: 24px 0 0; font-size: 15px; line-height: 1.6;">
                                        <span style="font-weight: 600; color: #0f172a;">Best regards,</span><br>
                                        <span style="color: #64748b;">{organization_display}</span>
                                    </p>
                                </td>
                            </tr>
                            
                            <!-- Footer -->
                            <tr>
                                <td style="padding: 24px 32px; background-color: #f8fafc; border-top: 1px solid #e2e8f0;">
                                    <div style="font-size: 12px; color: #94a3b8; line-height: 1.6; text-align: center;">
                                        <p style="margin: 0 0 8px;">This is an automated notification from the Vendor Assessment Platform.</p>
                                        <p style="margin: 0;">Please do not reply to this email. For inquiries, contact your assessment coordinator.</p>
                                    </div>
                                </td>
                            </tr>
                        </table>
                    </td>
                </tr>
            </table>
        </body>
        </html>
        """
        
        # Professional plain text version
        default_body_text = f"""
Security Assessment Results - {organization_display}

Dear {vendor_name},

We have completed a {scan_type_display.lower()} of your infrastructure. This email contains a summary of the assessment results and key findings identified during the evaluation.

ASSESSMENT OVERVIEW
─────────────────────────────────────────────────────────
Assessment Type: {scan_type_display}
Target: {target_url or 'N/A'}
Completion Date: {scan_date}
{f'Overall Risk Score: {risk_score}% ({risk_level} Risk)' if not is_asset_discovery else ''}

"""
        
        if is_asset_discovery:
            default_body_text += f"""
DISCOVERY SUMMARY
─────────────────────────────────────────────────────────
Assets Discovered: {assets_count}

DISCOVERED ASSETS
─────────────────────────────────────────────────────────
"""
            # Add ALL discovered assets to text version
            for idx, asset in enumerate(discovered_assets_list, 1):
                asset_display = str(asset).strip()
                default_body_text += f"{idx}. {asset_display}\n"
        else:
            default_body_text += f"""
FINDINGS SUMMARY
─────────────────────────────────────────────────────────
Critical: {critical_count}
High: {high_count}
Medium: {medium_count}
Low: {low_count}
Info: {info_count}
Total Findings: {total_findings}

KEY FINDINGS
─────────────────────────────────────────────────────────
"""
            # Add top findings to text version
            if total_findings > 0:
                findings_to_show = (critical_findings[:5] + high_findings[:3] + medium_findings[:2])[:10]
                for idx, finding in enumerate(findings_to_show, 1):
                    severity = finding.get('severity', 'info').upper()
                    title = finding.get('title', 'Untitled Finding')
                    description = finding.get('description', 'No description available.')
                    if len(description) > 200:
                        description = description[:200] + "..."
                    default_body_text += f"\n{idx}. [{severity}] {title}\n   {description}\n"
        
        default_body_text += f"""
RECOMMENDED NEXT STEPS
─────────────────────────────────────────────────────────
{f"- Review the discovered assets and verify their ownership and purpose\n- Ensure all discovered assets are properly managed and secured\n- Update your asset inventory with the newly discovered assets\n- Schedule regular asset discovery assessments to maintain an up-to-date inventory" if is_asset_discovery else "- Review the findings and prioritize remediation based on severity\n- Address critical and high-severity findings as a priority\n- Implement recommended remediation steps for each finding\n- Schedule a follow-up assessment to verify remediation efforts"}

{contact_line_text}

We appreciate your cooperation in this security assessment process and look forward to working with you to address any identified concerns.

Best regards,
{organization_display}

─────────────────────────────────────────────────────────
This is an automated notification from the Vendor Assessment Platform.
Please do not reply to this email. For inquiries, contact your assessment coordinator.
        """
        
        return EmailService.send_email(
            recipient_email=vendor_email,
            subject=default_subject,
            body_html=default_body_html,
            body_text=default_body_text,
            recipient_name=vendor_name,
            email_type='scan_results',
            template_name='scan_results',
            context=context,
            async_send=True
        )

