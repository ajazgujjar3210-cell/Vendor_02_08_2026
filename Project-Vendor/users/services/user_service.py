"""
User service for business logic.
"""
from typing import Dict, Any, Optional
from django.db import transaction
from django.contrib.auth import authenticate
from django.contrib.auth import password_validation
from django.utils import timezone
from datetime import timedelta
from django_otp import devices_for_user
from django_otp.plugins.otp_totp.models import TOTPDevice
from django_otp.util import random_hex
import pyotp
import qrcode
import io
import base64
import binascii
from base64 import b32decode

from users.models import User
from organizations.models import Organization
from core.utils.exceptions import ValidationError, NotFoundError


class UserService:
    """Service for user management."""
    
    @staticmethod
    @transaction.atomic
    def create_user(data: Dict[str, Any]) -> User:
        """
        Create a new user.
        
        Args:
            data: User data dictionary
            
        Returns:
            Created User instance
        """
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password')
        
        if not username:
            raise ValidationError('Username is required.')
        if not email:
            raise ValidationError('Email is required.')
        if not password:
            raise ValidationError('Password is required.')
        
        if User.objects.filter(username=username).exists():
            raise ValidationError(f'User with username "{username}" already exists.')
        
        organization_id = data.get('organization_id')
        organization = None
        if organization_id:
            try:
                organization = Organization.objects.get(id=organization_id)
            except Organization.DoesNotExist:
                raise NotFoundError(f'Organization with id {organization_id} not found.')
        
        # Check email uniqueness: per organization if organization is set, globally if organization is None
        if organization:
            # Email must be unique within the organization
            if User.objects.filter(email=email, organization=organization).exists():
                raise ValidationError(f'User with email "{email}" already exists in this organization.')
        else:
            # For users without organization, email must be globally unique
            if User.objects.filter(email=email, organization__isnull=True).exists():
                raise ValidationError(f'User with email "{email}" already exists.')
        
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=data.get('first_name', ''),
            last_name=data.get('last_name', ''),
            role=data.get('role', 'simple_user'),
            organization=organization,
            is_active=data.get('is_active', True)
        )
        
        return user
    
    @staticmethod
    def authenticate_user(username: str, password: str) -> Optional[User]:
        """
        Authenticate a user.
        
        Args:
            username: Username
            password: Password
            
        Returns:
            User instance if authenticated, None otherwise
        """
        user = authenticate(username=username, password=password)
        return user
    
    @staticmethod
    def start_mfa_setup(user: User) -> Dict[str, str]:
        """
        Start MFA setup for a user.
        
        Args:
            user: User instance
            
        Returns:
            Dictionary with QR code and secret
        """
        # Generate secret in base32 format (for pyotp QR code generation)
        secret_base32 = pyotp.random_base32()
        
        # Convert base32 to hex for django-otp TOTPDevice (which expects hex)
        # Use Python's base64.b32decode to decode base32 to bytes, then encode to hex
        secret_bytes = b32decode(secret_base32)
        secret_hex = binascii.hexlify(secret_bytes).decode('ascii')
        
        # Create TOTP device
        device, created = TOTPDevice.objects.get_or_create(
            user=user,
            defaults={'name': 'default'}
        )
        device.key = secret_hex
        device.save()
        
        # Generate QR code using base32 secret (pyotp works with base32)
        totp_uri = pyotp.totp.TOTP(secret_base32).provisioning_uri(
            name=user.email,
            issuer_name='Vendor Assessment Platform'
        )
        
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(totp_uri)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        qr_code_base64 = base64.b64encode(buffer.getvalue()).decode()
        
        return {
            'qr_code': f'data:image/png;base64,{qr_code_base64}',
            'secret': secret_base32
        }
    
    @staticmethod
    def confirm_mfa_setup(user: User, code: str) -> bool:
        """
        Confirm MFA setup with verification code.
        
        Args:
            user: User instance
            code: TOTP code
            
        Returns:
            True if code is valid
        """
        device = TOTPDevice.objects.filter(user=user).first()
        if not device:
            raise ValidationError('MFA device not found. Please start MFA setup first.')
        
        if device.verify_token(code):
            user.mfa_enabled = True
            user.mfa_secret = device.key
            user.save()
            return True
        
        return False
    
    @staticmethod
    def verify_mfa_code(user: User, code: str) -> bool:
        """
        Verify MFA code for login.
        
        Args:
            user: User instance
            code: TOTP code
            
        Returns:
            True if code is valid
        """
        device = TOTPDevice.objects.filter(user=user).first()
        if not device:
            return False
        
        return device.verify_token(code)
    
    @staticmethod
    def is_mfa_required(user: User) -> bool:
        """
        Check if MFA is required for a user based on their role and system settings.
        
        Args:
            user: User instance
            
        Returns:
            True if MFA is required (organization_admin or simple_user) and MFA is enabled, False otherwise
        """
        from django.conf import settings
        
        # Check if MFA is enabled system-wide
        if not getattr(settings, 'MFA_ENABLED', True):
            return False
        
        # Check if user role requires MFA
        return user.role in ['organization_admin', 'simple_user']
    
    @staticmethod
    @transaction.atomic
    def create_user_with_invitation(data: Dict[str, Any]) -> User:
        """
        Create a new user with invitation (no password required initially).
        
        Args:
            data: User data dictionary (email, role, organization_id, first_name, last_name)
            
        Returns:
            Created User instance with invitation token
        """
        email = data.get('email', '').strip()
        role = data.get('role', 'simple_user')
        organization_id = data.get('organization_id')
        
        if not email:
            raise ValidationError('Email is required.')
        
        if '@' not in email:
            raise ValidationError('Invalid email format.')
        
        # Get organization - required for invitation-based user creation
        organization = None
        if organization_id:
            try:
                organization = Organization.objects.get(id=organization_id)
            except Organization.DoesNotExist:
                raise NotFoundError(f'Organization with id {organization_id} not found.')
        else:
            raise ValidationError('Organization is required for user creation.')
        
        # Check if user already exists in THIS organization only
        if User.objects.filter(email=email, organization=organization).exists():
            raise ValidationError(f'User with email "{email}" already exists in this organization.')
        
        # Extract username from email (part before @)
        username = email.split('@')[0]
        
        # Truncate username if too long (max 150 chars, leave room for counter)
        if len(username) > 140:
            username = username[:140]
        
        # Ensure username is unique globally (username is still globally unique)
        base_username = username
        counter = 1
        while User.objects.filter(username=username).exists():
            # Ensure we don't exceed max_length (150)
            counter_str = str(counter)
            max_base_len = 150 - len(counter_str) - 1  # -1 for potential separator
            if len(base_username) > max_base_len:
                base_username = base_username[:max_base_len]
            username = f"{base_username}{counter}"
            counter += 1
            # Safety check to prevent infinite loop
            if counter > 10000:
                raise ValidationError('Unable to generate unique username. Please try a different email.')
        
        # Validate role
        if role not in ['simple_user', 'view_only']:
            raise ValidationError('Role must be either "simple_user" or "view_only".')
        
        # Create user (inactive until invitation is accepted)
        user = User.objects.create_user(
            username=username,
            email=email,
            password=None,  # No password initially
            first_name=data.get('first_name', ''),
            last_name=data.get('last_name', ''),
            role=role,
            organization=organization,
            is_active=False  # Inactive until password is set
        )
        
        # Generate invitation token
        user.generate_invitation_token()
        user.invitation_sent_at = timezone.now()
        user.invitation_expires_at = timezone.now() + timedelta(days=7)
        user.save()
        
        return user
    
    @staticmethod
    def send_user_invitation_email(user: User):
        """
        Send invitation email to user.
        
        Args:
            user: User instance with invitation token
        """
        from django.conf import settings
        from notifications.services.email_service import EmailService
        
        if not user.invitation_token:
            raise ValidationError('User does not have an invitation token.')
        
        # Get base URL for invitation link from settings
        base_url = settings.EMAIL_BASE_URL
        invitation_url = f"{base_url}/signup/?token={user.invitation_token}"
        
        organization_name = user.organization.name if user.organization else 'the organization'
        role_display = 'Simple User' if user.role == 'simple_user' else 'View-Only User'
        
        context = {
            'user_name': user.get_full_name() or user.username,
            'email': user.email,
            'username': user.username,
            'organization_name': organization_name,
            'role': role_display,
            'invitation_url': invitation_url,
            'expiration_date': user.invitation_expires_at.strftime('%B %d, %Y') if user.invitation_expires_at else '7 days',
        }
        
        subject = f"Invitation to join {organization_name}"
        body_html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #1e3a8a;">User Account Invitation</h2>
                <p>Dear {context['user_name']},</p>
                <p>You have been invited to join <strong>{organization_name}</strong> as a <strong>{role_display}</strong>.</p>
                <p>Your username will be: <strong>{user.username}</strong></p>
                <p>To complete your account setup, please click the link below to set your password:</p>
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{invitation_url}" 
                       style="background-color: #2563eb; color: white; padding: 12px 24px; 
                              text-decoration: none; border-radius: 5px; display: inline-block;">
                        Accept Invitation & Set Password
                    </a>
                </div>
                <p style="color: #666; font-size: 14px;">
                    This invitation link will expire on {context['expiration_date']}.
                </p>
                <p style="color: #666; font-size: 14px;">
                    If you did not expect this invitation, please ignore this email.
                </p>
                <hr style="border: none; border-top: 1px solid #eee; margin: 20px 0;">
                <p style="color: #999; font-size: 12px;">
                    If the button doesn't work, copy and paste this link into your browser:<br>
                    <a href="{invitation_url}" style="color: #2563eb;">{invitation_url}</a>
                </p>
            </div>
        </body>
        </html>
        """
        
        body_text = f"""
        User Account Invitation
        
        Dear {context['user_name']},
        
        You have been invited to join {organization_name} as a {role_display}.
        
        Your username will be: {user.username}
        
        To complete your account setup, please visit the following link to set your password:
        
        {invitation_url}
        
        This invitation link will expire on {context['expiration_date']}.
        
        If you did not expect this invitation, please ignore this email.
        """
        
        EmailService.send_email(
            recipient_email=user.email,
            recipient_name=context['user_name'],
            subject=subject,
            body_html=body_html,
            body_text=body_text,
            email_type='user_invitation',
            context=context,
            async_send=True
        )
    
    @staticmethod
    @transaction.atomic
    def resend_invitation(user_id: int) -> User:
        """
        Resend invitation email to user.
        
        Args:
            user_id: User ID
            
        Returns:
            User instance with updated invitation
        """
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            raise NotFoundError(f'User with id {user_id} not found.')
        
        if not user.invitation_token:
            # Generate new token if none exists
            user.generate_invitation_token()
        
        # Update invitation dates
        user.invitation_sent_at = timezone.now()
        user.invitation_expires_at = timezone.now() + timedelta(days=7)
        user.save()
        
        # Send invitation email
        UserService.send_user_invitation_email(user)
        
        return user
    
    @staticmethod
    @transaction.atomic
    def accept_invitation(token: str, password: str) -> User:
        """
        Accept invitation and set password.
        If user has pending_email, this completes the email change process.
        
        Args:
            token: Invitation token
            password: User's chosen password
            
        Returns:
            User instance with activated account (or ready for MFA if required)
        """
        try:
            user = User.objects.get(invitation_token=token)
        except User.DoesNotExist:
            raise NotFoundError('Invalid or expired invitation token.')
        
        # Validate invitation (can be used multiple times until expiration)
        if not user.is_invitation_valid():
            if user.invitation_expires_at and timezone.now() > user.invitation_expires_at:
                raise ValidationError('This invitation has expired.')
            raise ValidationError('Invalid invitation.')
        
        # Check if this is an email change (user has pending_email)
        is_email_change = bool(user.pending_email)
        
        if is_email_change:
            # Complete email change: update email from pending_email
            # Check if pending_email already exists in the organization
            if User.objects.filter(email=user.pending_email, organization=user.organization).exclude(id=user.id).exists():
                raise ValidationError(f'A user with email "{user.pending_email}" already exists in this organization.')
            
            # Update email from pending_email
            user.email = user.pending_email
            user.pending_email = None  # Clear pending email
        
        # Validate password before setting
        password_validation.validate_password(password, user=user)
        # Set password (don't set invitation_accepted_at yet - will be set after MFA completion)
        user.set_password(password)
        
        # For email changes, always require MFA setup (even if they had MFA before, reset it for security)
        if is_email_change:
            # Reset MFA for email change (they need to set it up again)
            user.mfa_enabled = False
            user.mfa_secret = ''
            # Delete existing TOTP devices
            TOTPDevice.objects.filter(user=user).delete()
            user.is_active = False  # Will be activated after MFA setup
        else:
            # Only activate account if MFA is not required, or if MFA is already set up
            # For org_admin and simple_user, account will be activated after MFA setup
            if not UserService.is_mfa_required(user) or user.mfa_enabled:
                user.is_active = True
            else:
                # Keep account inactive until MFA is set up
                user.is_active = False
        
        user.save()
        
        return user
    
    @staticmethod
    def start_mfa_setup_with_token(token: str) -> Dict[str, str]:
        """
        Start MFA setup for a user using invitation token.
        
        Args:
            token: Invitation token
            
        Returns:
            Dictionary with QR code and secret
        """
        try:
            user = User.objects.get(invitation_token=token)
        except User.DoesNotExist:
            raise NotFoundError('Invalid or expired invitation token.')
        
        # Validate invitation (can be used multiple times until expiration)
        if not user.is_invitation_valid():
            if user.invitation_expires_at and timezone.now() > user.invitation_expires_at:
                raise ValidationError('This invitation has expired.')
            raise ValidationError('Invalid invitation.')
        
        # Check if password is set (invitation must be accepted first)
        if not user.has_usable_password():
            raise ValidationError('Password must be set before MFA setup.')
        
        # Start MFA setup
        return UserService.start_mfa_setup(user)
    
    @staticmethod
    @transaction.atomic
    def confirm_mfa_setup_with_token(token: str, code: str) -> User:
        """
        Confirm MFA setup with verification code and activate account.
        If user has pending_email, ensure it's been processed (should be done in accept_invitation).
        
        Args:
            token: Invitation token
            code: TOTP verification code
            
        Returns:
            User instance with activated account
        """
        try:
            user = User.objects.get(invitation_token=token)
        except User.DoesNotExist:
            raise NotFoundError('Invalid or expired invitation token.')
        
        # Validate invitation (can be used multiple times until expiration)
        if not user.is_invitation_valid():
            if user.invitation_expires_at and timezone.now() > user.invitation_expires_at:
                raise ValidationError('This invitation has expired.')
            raise ValidationError('Invalid invitation.')
        
        # Check if password is set
        if not user.has_usable_password():
            raise ValidationError('Password must be set before MFA setup.')
        
        # If user still has pending_email, something went wrong (should have been processed in accept_invitation)
        # But handle it gracefully - complete the email change now
        if user.pending_email:
            # Check if pending_email already exists in the organization
            if User.objects.filter(email=user.pending_email, organization=user.organization).exclude(id=user.id).exists():
                raise ValidationError(f'A user with email "{user.pending_email}" already exists in this organization.')
            user.email = user.pending_email
            user.pending_email = None
        
        # Confirm MFA setup
        if not UserService.confirm_mfa_setup(user, code):
            raise ValidationError('Invalid verification code.')
        
        # Activate account and mark invitation as accepted now that MFA is set up
        user.is_active = True
        user.invitation_accepted_at = timezone.now()
        user.save()
        
        return user

    @staticmethod
    @transaction.atomic
    def request_password_reset(email: str):
        """
        Request password reset for a user.
        
        Args:
            email: User's email address
            
        Returns:
            User instance if found, None otherwise
        """
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return None
        
        # Generate password reset token
        user.generate_password_reset_token()
        user.password_reset_token_expires_at = timezone.now() + timedelta(hours=24)
        user.save()
        
        # Send password reset email
        UserService.send_password_reset_email(user)
        
        return user
    
    @staticmethod
    def send_password_reset_email(user: User):
        """
        Send password reset email to user.
        
        Args:
            user: User instance with password reset token
        """
        from django.conf import settings
        from notifications.services.email_service import EmailService
        
        if not user.password_reset_token:
            raise ValidationError('User does not have a password reset token.')
        
        # Get base URL for reset link from settings
        base_url = getattr(settings, 'EMAIL_BASE_URL', 'http://localhost:8000')
        reset_url = f"{base_url}/reset-password/?token={user.password_reset_token}"
        
        context = {
            'user_name': user.get_full_name() or user.username,
            'email': user.email,
            'reset_url': reset_url,
            'expiration_hours': 24,
        }
        
        subject = "Password Reset Request - CXOC Vendor Assessment"
        body_html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #1e3a8a;">Password Reset Request</h2>
                <p>Dear {context['user_name']},</p>
                <p>We received a request to reset your password for your CXOC Vendor Assessment account.</p>
                <p>Click the button below to reset your password:</p>
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{reset_url}" 
                       style="background-color: #2563eb; color: white; padding: 12px 24px; 
                              text-decoration: none; border-radius: 5px; display: inline-block;">
                        Reset Password
                    </a>
                </div>
                <p style="color: #666; font-size: 14px;">
                    This link will expire in {context['expiration_hours']} hours.
                </p>
                <p style="color: #666; font-size: 14px;">
                    If you did not request a password reset, please ignore this email. Your password will remain unchanged.
                </p>
                <hr style="border: none; border-top: 1px solid #eee; margin: 20px 0;">
                <p style="color: #999; font-size: 12px;">
                    If the button doesn't work, copy and paste this link into your browser:<br>
                    <a href="{reset_url}" style="color: #2563eb;">{reset_url}</a>
                </p>
            </div>
        </body>
        </html>
        """
        
        body_text = f"""
        Password Reset Request
        
        Dear {context['user_name']},
        
        We received a request to reset your password for your CXOC Vendor Assessment account.
        
        To reset your password, please visit the following link:
        
        {reset_url}
        
        This link will expire in {context['expiration_hours']} hours.
        
        If you did not request a password reset, please ignore this email. Your password will remain unchanged.
        """
        
        EmailService.send_email(
            recipient_email=user.email,
            recipient_name=context['user_name'],
            subject=subject,
            body_html=body_html,
            body_text=body_text,
            email_type='password_reset',
            context=context,
            async_send=True
        )
    
    @staticmethod
    @transaction.atomic
    def reset_password(token: str, password: str, reset_mfa: bool = False) -> Dict[str, Any]:
        """
        Reset password using token.
        
        Args:
            token: Password reset token
            password: New password
            reset_mfa: If True, remove old MFA and prepare for new MFA setup
            
        Returns:
            Dictionary with user instance and optional MFA QR code data
        """
        try:
            user = User.objects.get(password_reset_token=token)
        except User.DoesNotExist:
            raise NotFoundError('Invalid or expired password reset token.')
        
        # Validate token
        if not user.is_password_reset_token_valid():
            raise ValidationError('This password reset link has expired. Please request a new one.')
        
        # Validate password
        password_validation.validate_password(password, user=user)
        
        # Set new password
        user.set_password(password)
        
        # If reset_mfa is True, remove old MFA
        mfa_qr_code = None
        if reset_mfa:
            # Delete existing TOTP devices
            TOTPDevice.objects.filter(user=user).delete()
            
            # Clear MFA fields
            user.mfa_enabled = False
            user.mfa_secret = ''
            user.save()
            
            # Start new MFA setup
            mfa_data = UserService.start_mfa_setup(user)
            mfa_qr_code = mfa_data.get('qr_code')
            
            # Keep token for MFA confirmation (will be cleared after MFA is confirmed)
        else:
            # Clear reset token only if MFA is not being reset
            user.password_reset_token = None
            user.password_reset_token_expires_at = None
            user.save()
        
        result = {
            'user': user,
            'mfa_qr_code': mfa_qr_code
        }
        
        return result
    
    @staticmethod
    @transaction.atomic
    def confirm_mfa_after_password_reset(token: str, code: str) -> User:
        """
        Confirm MFA setup after password reset.
        
        Args:
            token: Password reset token (still valid until MFA is confirmed)
            code: TOTP verification code
            
        Returns:
            User instance with MFA enabled
        """
        try:
            user = User.objects.get(password_reset_token=token)
        except User.DoesNotExist:
            raise NotFoundError('Invalid or expired password reset token.')
        
        # Validate token
        if not user.is_password_reset_token_valid():
            raise ValidationError('This password reset link has expired. Please request a new one.')
        
        # Confirm MFA setup
        if not UserService.confirm_mfa_setup(user, code):
            raise ValidationError('Invalid verification code.')
        
        # Clear reset token after MFA is confirmed
        user.password_reset_token = None
        user.password_reset_token_expires_at = None
        user.save()
        
        return user
    
    @staticmethod
    @transaction.atomic
    def initiate_email_change(user: User, new_email: str) -> User:
        """
        Initiate email change for an organization admin.
        This generates an invitation token and sends an email to the new address.
        The user must accept the invitation to complete the email change.
        All user data, permissions, and organization data remain unchanged.
        
        Args:
            user: User instance (must be organization_admin)
            new_email: New email address
            
        Returns:
            User instance with invitation token set and pending_email stored
        """
        if user.role != 'organization_admin':
            raise ValidationError('Email change invitation is only available for organization admins.')
        
        # Validate new email format
        if '@' not in new_email:
            raise ValidationError('Invalid email format.')
        
        new_email = new_email.strip().lower()
        
        # Check if new email already exists in the same organization
        if User.objects.filter(email=new_email, organization=user.organization).exclude(id=user.id).exists():
            raise ValidationError(f'A user with email "{new_email}" already exists in this organization.')
        
        # Don't do anything if email is the same
        if user.email.lower() == new_email:
            return user
        
        # Store the new email in pending_email field
        user.pending_email = new_email
        
        # Generate new invitation token
        user.generate_invitation_token()
        user.invitation_sent_at = timezone.now()
        user.invitation_expires_at = timezone.now() + timedelta(days=7)
        
        # Clear previous invitation acceptance (if any) since this is a new invitation
        user.invitation_accepted_at = None
        
        # Temporarily deactivate account until email change is completed
        # This ensures they can't log in with old email while change is pending
        user.is_active = False
        
        # Save the user with invitation token and pending email
        user.save()
        
        # Send invitation email to new address
        UserService.send_email_change_invitation(user, new_email)
        
        return user
    
    @staticmethod
    def send_email_change_invitation(user: User, new_email: str):
        """
        Send email change invitation to the new email address.
        
        Args:
            user: User instance
            new_email: New email address to send invitation to
        """
        from django.conf import settings
        from notifications.services.email_service import EmailService
        
        if not user.invitation_token:
            raise ValidationError('User does not have an invitation token.')
        
        # Get base URL for invitation link from settings
        base_url = settings.EMAIL_BASE_URL
        invitation_url = f"{base_url}/signup/?token={user.invitation_token}"
        
        organization_name = user.organization.name if user.organization else 'the organization'
        old_email = user.email
        
        context = {
            'user_name': user.get_full_name() or user.username,
            'old_email': old_email,
            'new_email': new_email,
            'username': user.username,
            'organization_name': organization_name,
            'invitation_url': invitation_url,
            'expiration_date': user.invitation_expires_at.strftime('%B %d, %Y at %I:%M %p') if user.invitation_expires_at else '7 days',
        }
        
        subject = f"Email Change Request - {organization_name}"
        body_html = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #1e3a8a;">Email Change Request</h2>
                <p>Dear {context['user_name']},</p>
                <p>Your email address for <strong>{organization_name}</strong> has been changed from <strong>{old_email}</strong> to <strong>{new_email}</strong>.</p>
                <p>To complete the email change and regain access to your account, please click the link below to verify your new email address and set up your account:</p>
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{invitation_url}" 
                       style="background-color: #2563eb; color: white; padding: 12px 24px; 
                              text-decoration: none; border-radius: 5px; display: inline-block;">
                        Verify Email & Complete Setup
                    </a>
                </div>
                <p style="color: #666; font-size: 14px;">
                    <strong>Important:</strong> This invitation link will expire on {context['expiration_date']}.
                </p>
                <p style="color: #666; font-size: 14px;">
                    After clicking the link, you will need to:
                </p>
                <ul style="color: #666; font-size: 14px;">
                    <li>Set a new password (or keep your existing one)</li>
                    <li>Set up Multi-Factor Authentication (MFA)</li>
                </ul>
                <p style="color: #666; font-size: 14px;">
                    All your existing data, permissions, and access will remain unchanged.
                </p>
                <p style="color: #666; font-size: 14px;">
                    If you did not request this email change, please contact your system administrator immediately.
                </p>
                <hr style="border: none; border-top: 1px solid #eee; margin: 20px 0;">
                <p style="color: #999; font-size: 12px;">
                    If the button doesn't work, copy and paste this link into your browser:<br>
                    <a href="{invitation_url}" style="color: #2563eb;">{invitation_url}</a>
                </p>
            </div>
        </body>
        </html>
        """
        
        body_text = f"""
        Email Change Request
        
        Dear {context['user_name']},
        
        Your email address for {organization_name} has been changed from {old_email} to {new_email}.
        
        To complete the email change and regain access to your account, please visit the following link:
        
        {invitation_url}
        
        Important: This invitation link will expire on {context['expiration_date']}.
        
        After clicking the link, you will need to:
        - Set a new password (or keep your existing one)
        - Set up Multi-Factor Authentication (MFA)
        
        All your existing data, permissions, and access will remain unchanged.
        
        If you did not request this email change, please contact your system administrator immediately.
        """
        
        EmailService.send_email(
            recipient_email=new_email,
            recipient_name=context['user_name'],
            subject=subject,
            body_html=body_html,
            body_text=body_text,
            email_type='email_change_invitation',
            context=context,
            async_send=True
        )

