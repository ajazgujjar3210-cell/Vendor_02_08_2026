"""
Organization service for business logic.
"""
from typing import Dict, Any, Optional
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
        
        if Organization.objects.filter(name=name).exists():
            raise ValidationError(f'Organization with name "{name}" already exists.')
        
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
            if name and name != organization.name:
                if Organization.objects.filter(name=name).exclude(id=organization_id).exists():
                    raise ValidationError(f'Organization with name "{name}" already exists.')
                organization.name = name
        
        if 'description' in data:
            organization.description = data.get('description', '')
        
        if 'invitation_email' in data:
            poc_email = data.get('invitation_email', '').strip()
            organization.invitation_email = poc_email if poc_email else None
        
        if 'is_active' in data:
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
        Delete an organization.
        
        Args:
            organization_id: Organization ID
            
        Returns:
            True if deleted successfully
        """
        try:
            organization = Organization.objects.get(id=organization_id)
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
        
        context = {
            'organization_name': organization.name,
            'poc_email': poc_email,
            'username': username,
            'invitation_url': invitation_url,
        }
        
        subject = f"Organization Invitation: {organization.name}"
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
                <p>If you have any questions, please contact us.</p>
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
        
        If you have any questions, please contact us.
        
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

