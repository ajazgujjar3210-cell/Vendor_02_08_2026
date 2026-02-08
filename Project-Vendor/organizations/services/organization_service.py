"""
Organization service for business logic.
"""
from typing import Dict, Any, Optional
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from django.conf import settings

from organizations.models import Organization
from core.utils.exceptions import ValidationError, NotFoundError
from notifications.services.email_service import EmailService


class OrganizationService:
    """Service for organization management."""
    
    @staticmethod
    @transaction.atomic
    def create_organization(data: Dict[str, Any]) -> Organization:
        """
        Create a new organization and send invitation email to POC.
        
        Args:
            data: Organization data dictionary
            
        Returns:
            Created Organization instance
        """
        name = data.get('name', '').strip()
        poc_email = data.get('invitation_email', '').strip()
        
        if not name:
            raise ValidationError('Organization name is required.')
        
        # Check for existing organization with same name (case-insensitive)
        name_exists = Organization.objects.filter(name__iexact=name).exists()
        
        # Check for existing organization with same email (if email provided, case-insensitive)
        email_exists = False
        if poc_email:
            email_exists = Organization.objects.filter(invitation_email__iexact=poc_email).exists()
        
        # Build comprehensive error message
        errors = []
        if name_exists:
            errors.append(f'An organization with the name "{name}" already exists. Please choose a different name.')
        if email_exists:
            errors.append(f'An organization with the email "{poc_email}" already exists. Please use a different email address.')
        
        if errors:
            error_message = ' '.join(errors)
            if len(errors) > 1:
                error_message = ' '.join(errors) + ' Please change the name, email, or both.'
            raise ValidationError(error_message)
        
        organization = Organization.objects.create(
            name=name,
            description=data.get('description', ''),
            is_active=data.get('is_active', True),
            invitation_email=poc_email if poc_email else None
        )
        
        # Generate invitation token and send email if POC email provided
        if poc_email:
            organization.generate_invitation_token()
            organization.invitation_sent_at = timezone.now()
            
            # Set expiration time (default 8 hours if not provided)
            expiration_hours = data.get('invitation_expiration_hours', 8)
            # Ensure it's an integer
            try:
                expiration_hours = int(expiration_hours) if expiration_hours else 8
            except (ValueError, TypeError):
                expiration_hours = 8
            organization.invitation_expires_at = timezone.now() + timedelta(hours=expiration_hours)
            
            organization.save()
            
            # Send invitation email
            OrganizationService.send_invitation_email(organization, poc_email)
        
        return organization
    
    @staticmethod
    @transaction.atomic
    def update_organization(organization_id: int, data: Dict[str, Any]) -> Organization:
        """
        Update an organization.
        
        Args:
            organization_id: Organization ID
            data: Updated data dictionary
            
        Returns:
            Updated Organization instance
        """
        try:
            organization = Organization.objects.get(id=organization_id)
        except Organization.DoesNotExist:
            raise NotFoundError(f'Organization with id {organization_id} not found.')
        
        if 'name' in data:
            name = data['name'].strip()
            if name and name.lower() != organization.name.lower():
                if Organization.objects.filter(name__iexact=name).exclude(id=organization_id).exists():
                    raise ValidationError(f'An organization with the name "{name}" already exists. Please choose a different name.')
                organization.name = name
        
        if 'description' in data:
            organization.description = data.get('description', '')
        
        if 'invitation_email' in data:
            poc_email = data.get('invitation_email', '').strip()
            old_email = organization.invitation_email
            
            # Check for email uniqueness if email is being changed (case-insensitive)
            if poc_email and poc_email.lower() != (old_email or '').lower():
                if Organization.objects.filter(invitation_email__iexact=poc_email).exclude(id=organization_id).exists():
                    raise ValidationError(f'An organization with the email "{poc_email}" already exists. Please use a different email address.')
            
            organization.invitation_email = poc_email if poc_email else None
            # If invitation email is being updated, regenerate token and expiration
            if poc_email and poc_email != old_email:
                organization.generate_invitation_token()
                organization.invitation_sent_at = timezone.now()
                # Set expiration time (default 8 hours if not provided)
                expiration_hours = data.get('invitation_expiration_hours', 8)
                # Ensure it's an integer
                try:
                    expiration_hours = int(expiration_hours) if expiration_hours else 8
                except (ValueError, TypeError):
                    expiration_hours = 8
                organization.invitation_expires_at = timezone.now() + timedelta(hours=expiration_hours)
        
        # Allow updating expiration hours separately (when invitation token exists)
        if 'invitation_expiration_hours' in data and organization.invitation_token:
            expiration_hours = data.get('invitation_expiration_hours')
            # Ensure it's an integer
            try:
                expiration_hours = int(expiration_hours) if expiration_hours else None
            except (ValueError, TypeError):
                expiration_hours = None
            if expiration_hours and expiration_hours > 0:
                # Update expiration based on current time or invitation_sent_at
                base_time = organization.invitation_sent_at if organization.invitation_sent_at else timezone.now()
                organization.invitation_expires_at = base_time + timedelta(hours=expiration_hours)
        
        if 'is_active' in data:
            # If organization is being deactivated (transitioning from active to inactive),
            # deactivate all its users
            if organization.is_active and not data['is_active']:
                from users.models import User
                User.objects.filter(organization=organization).update(is_active=False)
            # If organization is being reactivated (transitioning from inactive to active),
            # reactivate all its users
            elif not organization.is_active and data['is_active']:
                from users.models import User
                User.objects.filter(organization=organization).update(is_active=True)
            organization.is_active = data['is_active']
        
        organization.save()
        return organization
    
    @staticmethod
    def get_organization(organization_id: int) -> Organization:
        """
        Get organization by ID.
        
        Args:
            organization_id: Organization ID
            
        Returns:
            Organization instance
        """
        try:
            return Organization.objects.get(id=organization_id)
        except Organization.DoesNotExist:
            raise NotFoundError(f'Organization with id {organization_id} not found.')
    
    @staticmethod
    def list_organizations(active_only: bool = False) -> list:
        """
        List all organizations.
        
        Args:
            active_only: Filter only active organizations
            
        Returns:
            List of Organization instances
        """
        queryset = Organization.objects.all()
        if active_only:
            queryset = queryset.filter(is_active=True)
        return list(queryset)
    
    @staticmethod
    @transaction.atomic
    def delete_organization(organization_id: int) -> bool:
        """
        Delete an organization and all its users.
        
        Args:
            organization_id: Organization ID
            
        Returns:
            True if deleted successfully
        """
        try:
            organization = Organization.objects.get(id=organization_id)
            
            # Delete all users belonging to this organization
            from users.models import User
            User.objects.filter(organization=organization).delete()
            
            # Delete the organization
            organization.delete()
            return True
        except Organization.DoesNotExist:
            raise NotFoundError(f'Organization with id {organization_id} not found.')
    
    @staticmethod
    def send_invitation_email(organization: Organization, poc_email: str):
        """
        Send invitation email to POC.
        
        Args:
            organization: Organization instance
            poc_email: Point of Contact email address
        """
        # Get base URL for invitation link from settings
        base_url = settings.EMAIL_BASE_URL
        invitation_url = f"{base_url}/signup/?token={organization.invitation_token}"
        
        # Extract username from email (part before @)
        username = poc_email.split('@')[0] if '@' in poc_email else poc_email
        
        # Format expiration date for email
        expiration_date = None
        if organization.invitation_expires_at:
            expiration_date = organization.invitation_expires_at.strftime('%B %d, %Y at %I:%M %p')
        
        context = {
            'organization_name': organization.name,
            'poc_email': poc_email,
            'username': username,
            'invitation_url': invitation_url,
            'expiration_date': expiration_date,
        }
        
        subject = f"Organization Invitation: {organization.name}"
        
        # Build expiration message
        expiration_message_html = ""
        expiration_message_text = ""
        if expiration_date:
            expiration_message_html = f'<p><strong>Important:</strong> This invitation link will expire on {expiration_date}.</p>'
            expiration_message_text = f'Important: This invitation link will expire on {expiration_date}.'
        
        body_html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #1e3a8a;">Organization Invitation</h2>
                <p>Dear {poc_email},</p>
                <p>You have been invited to join <strong>{organization.name}</strong> on the Vendor Assessment Platform.</p>
                <p>Please click the link below to complete your registration and set up your account:</p>
                <p style="text-align: center; margin: 30px 0;">
                    <a href="{invitation_url}" 
                       style="background-color: #1e3a8a; color: white; padding: 12px 30px; text-decoration: none; border-radius: 5px; display: inline-block; font-weight: bold;">
                        Complete Registration
                    </a>
                </p>
                <p>Or copy and paste this link into your browser:</p>
                <p style="background-color: #f3f4f6; padding: 10px; border-radius: 5px; word-break: break-all;">
                    {invitation_url}
                </p>
                <p><strong>Note:</strong> Your username will be automatically set as: <code>{username}</code></p>
                <p>You will need to set a password that meets the following requirements:</p>
                <ul>
                    <li>Minimum 8 characters</li>
                    <li>At least one special character</li>
                    <li>At least one capital letter</li>
                </ul>
                {expiration_message_html}
                <p>If you have any questions, please contact us at <a href="mailto:support@cixocean.com">support@cixocean.com</a>.</p>
                <p>Best regards,<br>Vendor Assessment Platform</p>
            </div>
        </body>
        </html>
        """
        body_text = f"""
        Organization Invitation
        
        Dear {poc_email},
        
        You have been invited to join {organization.name} on the Vendor Assessment Platform.
        
        Please use the following link to complete your registration:
        {invitation_url}
        
        Note: Your username will be automatically set as: {username}
        
        You will need to set a password that meets the following requirements:
        - Minimum 8 characters
        - At least one special character
        - At least one capital letter
        
        {expiration_message_text}
        
        If you have any questions, please contact us at support@cixocean.com.
        
        Best regards,
        Vendor Assessment Platform
        """
        
        EmailService.send_email(
            recipient_email=poc_email,
            subject=subject,
            body_html=body_html,
            body_text=body_text,
            recipient_name=poc_email,
            email_type='organization_invitation',
            context=context,
            async_send=True
        )

