"""
Views for users app - authentication endpoints.
"""
import logging
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import login
from django.contrib.auth import password_validation
from django.utils import timezone
from django.db import models
from datetime import timedelta

from core.permissions import IsSuperAdmin, IsOrganizationAdmin
from core.utils.exceptions import NotFoundError
from organizations.models import Organization
from .models import User
from .serializers import (
    UserSerializer, UserCreateSerializer, LoginSerializer,
    MFASetupSerializer, PasswordChangeSerializer, SignUpSerializer,
    UserInvitationSerializer, UserInvitationAcceptSerializer, UserListSerializer,
    MFASetupSignupSerializer, MFAConfirmSignupSerializer
)
from .services.user_service import UserService


class LoginRateThrottle(AnonRateThrottle):
    """Custom throttle for login endpoint - allows more attempts."""
    rate = '20/minute'  # Allow 20 login attempts per minute (more permissive than default)


class LoginView(APIView):
    """Login endpoint with JWT token generation."""
    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]
    
    def post(self, request):
        """Authenticate user and return JWT tokens."""
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        username = serializer.validated_data['username']
        password = serializer.validated_data['password']
        mfa_code = serializer.validated_data.get('code', '')
        
        # Authenticate user
        user = UserService.authenticate_user(username, password)
        if not user:
            # Log failed login attempt
            try:
                from audit_logs.services.audit_service import AuditService
                AuditService.log_action(
                    action_type='login_failed',
                    user=None,
                    request=request,
                    obj=username,
                    description=f"Failed login attempt for username: {username}"
                )
            except Exception:
                pass  # Don't break login if logging fails
            
            return Response(
                {'error': 'Invalid credentials.'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        if not user.is_active:
            return Response(
                {'error': 'User account is disabled.'},
                status=status.HTTP_401_UNAUTHORIZED
            )
        
        # Check if MFA is required but not set up
        if UserService.is_mfa_required(user) and not user.mfa_enabled:
            return Response(
                {'error': 'MFA setup is required. Please complete MFA setup before logging in.'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Check MFA if enabled
        if user.mfa_enabled:
            if not mfa_code:
                return Response(
                    {'error': 'MFA code required.', 'mfa_required': True},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if not UserService.verify_mfa_code(user, mfa_code):
                return Response(
                    {'error': 'Invalid MFA code.'},
                    status=status.HTTP_401_UNAUTHORIZED
                )
        
        # Update last_login timestamp
        from django.utils import timezone
        user.last_login = timezone.now()
        user.save(update_fields=['last_login'])
        
        # Log successful login
        try:
            from audit_logs.services.audit_service import AuditService
            AuditService.log_action(
                action_type='login',
                user=user,
                request=request,
                description=f"{user.get_full_name()} logged in successfully"
            )
        except Exception:
            pass  # Don't break login if logging fails
        
        # Generate JWT tokens
        refresh = RefreshToken.for_user(user)
        
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': UserSerializer(user).data
        })


class RefreshTokenView(APIView):
    """Refresh JWT token endpoint."""
    permission_classes = [AllowAny]
    
    def post(self, request):
        """Refresh access token."""
        refresh_token = request.data.get('refresh')
        if not refresh_token:
            return Response(
                {'error': 'Refresh token required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            refresh = RefreshToken(refresh_token)
            return Response({
                'access': str(refresh.access_token)
            })
        except Exception as e:
            return Response(
                {'error': 'Invalid refresh token.'},
                status=status.HTTP_401_UNAUTHORIZED
            )


class CurrentUserView(APIView):
    """Get current authenticated user info."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Return current user information with caching."""
        from django.core.cache import cache
        from core.cache_utils import get_or_set_cache
        
        # Cache user info for 60 seconds to reduce database queries
        cache_key = f"current_user:{request.user.id}"
        
        def get_user_data():
            serializer = UserSerializer(request.user)
            return serializer.data
        
        # Get from cache or calculate (60 second timeout)
        user_data = get_or_set_cache(cache_key, get_user_data, timeout=60)
        return Response(user_data)


class UserListView(generics.ListCreateAPIView):
    """List and create users."""
    queryset = User.objects.all()
    serializer_class = UserListSerializer
    permission_classes = [IsAuthenticated, IsOrganizationAdmin]
    
    def get_serializer_class(self):
        if self.request.method == 'POST':
            # Check if this is an invitation-based creation
            if 'email' in self.request.data and 'password' not in self.request.data:
                return UserInvitationSerializer
            return UserCreateSerializer
        return UserListSerializer
    
    def get_queryset(self):
        """Filter by organization if not super admin."""
        queryset = super().get_queryset()
        if self.request.user.role != 'super_admin':
            queryset = queryset.filter(organization=self.request.user.organization)
        
        # Search filter
        search = self.request.query_params.get('search', None)
        if search:
            queryset = queryset.filter(
                models.Q(username__icontains=search) |
                models.Q(email__icontains=search) |
                models.Q(first_name__icontains=search) |
                models.Q(last_name__icontains=search)
            )
        
        # Role filter
        role = self.request.query_params.get('role', None)
        if role:
            queryset = queryset.filter(role=role)
        
        # Status filter
        status_filter = self.request.query_params.get('status', None)
        if status_filter:
            if status_filter == 'active':
                queryset = queryset.filter(is_active=True)
            elif status_filter == 'inactive':
                queryset = queryset.filter(is_active=False)
            elif status_filter == 'pending':
                queryset = queryset.filter(
                    invitation_token__isnull=False,
                    invitation_accepted_at__isnull=True
                )
        
        return queryset.select_related('organization')
    
    def create(self, request, *args, **kwargs):
        """Create user with invitation if no password provided."""
        try:
            serializer = self.get_serializer(data=request.data)
            
            # Pass organization context to serializer for email validation
            if 'password' not in request.data:
                # Ensure organization admin has an organization
                if request.user.organization:
                    serializer.context['organization'] = request.user.organization
            
            serializer.is_valid(raise_exception=True)
            
            # Check if this is invitation-based creation
            if 'password' not in request.data:
                # Invitation-based creation
                user_data = serializer.validated_data.copy()
                
                # Ensure organization admin has an organization
                if not request.user.organization:
                    return Response(
                        {'error': 'Your account is not associated with an organization. Please contact support.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                user_data['organization_id'] = request.user.organization.id
                
                try:
                    user = UserService.create_user_with_invitation(user_data)
                    
                    # Log user creation/invitation
                    try:
                        from audit_logs.services.audit_service import AuditService
                        AuditService.log_action(
                            action_type='user_invite',
                            user=request.user,
                            request=request,
                            obj=user,
                            description=f"{request.user.get_full_name()} invited user: {user.email}"
                        )
                    except Exception:
                        pass  # Don't break user creation if logging fails
                    
                    # Try to send invitation email, but don't fail user creation if email fails
                    try:
                        UserService.send_user_invitation_email(user)
                    except Exception as email_error:
                        # Log the error but don't fail the user creation
                        logger = logging.getLogger(__name__)
                        logger.error(f'Failed to send invitation email to {user.email}: {str(email_error)}')
                        # User is still created successfully, just email failed
                    
                    response_serializer = UserListSerializer(user)
                    return Response(response_serializer.data, status=status.HTTP_201_CREATED)
                except Exception as e:
                    logger = logging.getLogger(__name__)
                    logger.error(f'Error creating user: {str(e)}', exc_info=True)
                    # Format error message properly - ensure consistent error format
                    error_msg = str(e)
                    
                    # Handle ValidationError from core.utils.exceptions
                    if hasattr(e, 'detail'):
                        if isinstance(e.detail, dict):
                            # If detail is a dict, extract the first error message
                            error_msg = list(e.detail.values())[0][0] if isinstance(list(e.detail.values())[0], list) else list(e.detail.values())[0]
                        else:
                            error_msg = str(e.detail)
                    elif hasattr(e, 'message_dict'):
                        # Handle Django form validation errors
                        error_msg = '; '.join([f'{k}: {v[0] if isinstance(v, list) else v}' for k, v in e.message_dict.items()])
                    
                    # Ensure error message is always returned in consistent format
                    return Response(
                        {'error': error_msg},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            else:
                # Regular user creation with password
                response = super().create(request, *args, **kwargs)
                
                # Log user creation if successful
                if response.status_code == status.HTTP_201_CREATED:
                    try:
                        from audit_logs.services.audit_service import AuditService
                        user_data = response.data
                        # Get the created user
                        if 'id' in user_data:
                            try:
                                created_user = User.objects.get(id=user_data['id'])
                                AuditService.log_action(
                                    action_type='user_create',
                                    user=request.user,
                                    request=request,
                                    obj=created_user,
                                    description=f"{request.user.get_full_name()} created user: {created_user.username}"
                                )
                            except User.DoesNotExist:
                                pass
                    except Exception:
                        pass  # Don't break user creation if logging fails
                
                return response
        except DRFValidationError as e:
            # Handle DRF validation errors (from serializer.is_valid)
            logger = logging.getLogger(__name__)
            logger.error(f'Validation error in user creation: {e.detail}', exc_info=True)
            
            # Format DRF validation errors consistently
            if isinstance(e.detail, dict):
                # Extract error messages from field-level errors
                error_messages = []
                for field, errors in e.detail.items():
                    if isinstance(errors, list):
                        error_messages.extend(errors)
                    else:
                        error_messages.append(str(errors))
                error_msg = '; '.join(error_messages) if error_messages else str(e.detail)
            else:
                error_msg = str(e.detail)
            
            return Response(
                {'error': error_msg},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            # Catch any other exceptions
            logger = logging.getLogger(__name__)
            logger.error(f'Unexpected error in user creation: {str(e)}', exc_info=True)
            error_msg = str(e)
            if hasattr(e, 'detail'):
                error_msg = str(e.detail)
            return Response(
                {'error': error_msg},
                status=status.HTTP_400_BAD_REQUEST
            )


class UserDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete user."""
    queryset = User.objects.all()
    serializer_class = UserListSerializer
    permission_classes = [IsAuthenticated, IsOrganizationAdmin]
    
    def get_queryset(self):
        """Filter by organization if not super admin."""
        queryset = super().get_queryset()
        if self.request.user.role != 'super_admin':
            queryset = queryset.filter(organization=self.request.user.organization)
        return queryset.select_related('organization')
    
    def update(self, request, *args, **kwargs):
        """Update user details."""
        instance = self.get_object()
        
        # Super admin can only edit organization admins
        if request.user.role == 'super_admin':
            if instance.role != 'organization_admin':
                return Response(
                    {'error': 'Super admin can only edit organization admins.'},
                    status=status.HTTP_403_FORBIDDEN
                )
        else:
            # Ensure Organization Admin can only edit users in their organization
            if instance.organization != request.user.organization:
                return Response(
                    {'error': 'You do not have permission to edit this user.'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Prevent Organization Admin from changing their own role
            if instance.id == request.user.id:
                new_role = request.data.get('role')
                if new_role and new_role != 'organization_admin':
                    return Response(
                        {'error': 'You cannot change your own role. Organization admins must remain as organization admin.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
        
        # Handle email change for organization admin (super admin only)
        new_email = request.data.get('email', None)
        email_changed = False
        if new_email and request.user.role == 'super_admin' and instance.role == 'organization_admin':
            new_email = new_email.strip().lower()
            old_email = instance.email.lower() if instance.email else ''
            if new_email != old_email:
                # Email is being changed - initiate email change flow
                from users.services.user_service import UserService
                try:
                    UserService.initiate_email_change(instance, new_email)
                    email_changed = True
                except Exception as e:
                    return Response(
                        {'error': str(e)},
                        status=status.HTTP_400_BAD_REQUEST
                    )
        
        # Handle password update for super admin (no old password required)
        password = request.data.get('password', None)
        # Create a mutable copy of request.data
        if hasattr(request.data, '_mutable'):
            update_data = request.data.copy()
            update_data._mutable = True
        else:
            update_data = dict(request.data) if isinstance(request.data, dict) else {k: v for k, v in request.data.items()}
        
        # If email was changed, remove it from update_data (it's handled separately)
        if email_changed and 'email' in update_data:
            del update_data['email']
        
        if password and request.user.role == 'super_admin':
            # Remove password from update_data so serializer doesn't try to handle it
            if 'password' in update_data:
                del update_data['password']
            # Validate password
            from django.contrib.auth import password_validation
            try:
                password_validation.validate_password(password, user=instance)
                instance.set_password(password)
                instance.save()
            except Exception as e:
                return Response(
                    {'error': f'Password validation failed: {str(e)}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        elif 'password' in update_data:
            # Remove password from update_data if not being set by super admin
            del update_data['password']
        
        # Update other fields (first_name, last_name, etc.) even if email was changed
        # Only skip if update_data is empty (nothing else to update)
        if update_data:
            serializer = self.get_serializer(instance, data=update_data, partial=True)
            # Pass request context to serializer for validation
            serializer.context['request'] = request
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)
        
        # Reload instance to get updated data
        instance.refresh_from_db()
        response_serializer = self.get_serializer(instance)
        
        # If email was changed, add a message
        if email_changed:
            response_data = response_serializer.data
            response_data['message'] = 'Email change invitation has been sent to the new email address. The user must accept the invitation to complete the email change. Other fields (name, etc.) have been updated.'
            return Response(response_data)
        
        return Response(response_serializer.data)
    
    def destroy(self, request, *args, **kwargs):
        """Delete user."""
        instance = self.get_object()
        
        # Ensure Organization Admin can only delete users in their organization
        if request.user.role != 'super_admin':
            if instance.organization != request.user.organization:
                return Response(
                    {'error': 'You do not have permission to delete this user.'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Prevent Organization Admin from deleting themselves
            if instance.id == request.user.id:
                return Response(
                    {'error': 'You cannot delete your own account. Please contact a super admin if you need to delete your account.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MFAStatusView(APIView):
    """Get MFA status for current user."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Return MFA status."""
        return Response({
            'enabled': request.user.mfa_enabled,
            'required': False
        })


class MFAStartSetupView(APIView):
    """Start MFA setup."""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        """Start MFA setup and return QR code."""
        try:
            result = UserService.start_mfa_setup(request.user)
            return Response(result)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class MFAConfirmSetupView(APIView):
    """Confirm MFA setup."""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        """Confirm MFA setup with verification code."""
        serializer = MFASetupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        try:
            success = UserService.confirm_mfa_setup(
                request.user,
                serializer.validated_data['code']
            )
            if success:
                return Response({
                    'success': True,
                    'message': 'MFA enabled successfully'
                })
            else:
                return Response(
                    {'error': 'Invalid verification code.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class MFASetupSignupView(APIView):
    """Start MFA setup during signup (unauthenticated)."""
    permission_classes = [AllowAny]
    
    def post(self, request):
        """Start MFA setup and return QR code using invitation token."""
        serializer = MFASetupSignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        token = serializer.validated_data['token']
        
        try:
            result = UserService.start_mfa_setup_with_token(token)
            return Response(result)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class MFAConfirmSignupView(APIView):
    """Confirm MFA setup during signup and activate account."""
    permission_classes = [AllowAny]
    
    def post(self, request):
        """Confirm MFA setup with verification code and activate account."""
        serializer = MFAConfirmSignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        token = serializer.validated_data['token']
        code = serializer.validated_data['code']
        
        try:
            user = UserService.confirm_mfa_setup_with_token(token, code)
            return Response({
                'success': True,
                'message': 'MFA enabled successfully. Your account is now active.',
                'username': user.username
            })
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class PasswordChangeView(APIView):
    """Change password endpoint."""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        """Change user password."""
        try:
            serializer = PasswordChangeSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            
            user = request.user
            old_password = serializer.validated_data['old_password']
            new_password = serializer.validated_data['new_password']
            
            # Check if old password is correct
            if not user.check_password(old_password):
                return Response(
                    {'error': 'Invalid current password. Please enter your current password correctly.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Additional check: ensure old and new passwords are different
            if old_password == new_password:
                return Response(
                    {'error': 'New password must be different from your current password.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Set new password (validation already done in serializer)
            user.set_password(new_password)
            user.save()
            
            return Response({'success': True, 'message': 'Password changed successfully.'})
        except DRFValidationError as e:
            # Handle serializer validation errors (strong password requirements, etc.)
            error_messages = []
            if hasattr(e, 'detail'):
                if isinstance(e.detail, dict):
                    for field, messages in e.detail.items():
                        if isinstance(messages, list):
                            error_messages.extend([str(msg) for msg in messages])
                        else:
                            error_messages.append(str(messages))
                elif isinstance(e.detail, list):
                    error_messages = [str(msg) for msg in e.detail]
                else:
                    error_messages = [str(e.detail)]
            else:
                error_messages = [str(e)]
            
            return Response(
                {'error': ' '.join(error_messages) if error_messages else 'Password validation failed.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {'error': f'An error occurred while changing password: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class SignUpView(APIView):
    """Sign-up endpoint for organization invitation."""
    permission_classes = [AllowAny]
    
    def get(self, request):
        """Get invitation details for sign-up page."""
        token = request.GET.get('token')
        if not token:
            return Response(
                {'error': 'Invitation token is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # First check if it's a user invitation token (for email changes or user invitations)
        try:
            user = User.objects.get(invitation_token=token)
            
            if not user.is_invitation_valid():
                if user.invitation_expires_at and timezone.now() > user.invitation_expires_at:
                    return Response(
                        {'error': 'This invitation has expired.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                return Response(
                    {'error': 'Invalid invitation.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Check if this is an email change
            is_email_change = bool(user.pending_email)
            
            # Get role display name
            role_display = dict(User.ROLE_CHOICES).get(user.role, user.role)
            response_data = {
                'email': user.pending_email if is_email_change else user.email,
                'username': user.username,
                'organization_name': user.organization.name if user.organization else None,
                'role': role_display,
                'token': token,
                'invitation_type': 'user',
                'is_email_change': is_email_change
            }
            
            if is_email_change:
                response_data['old_email'] = user.email
                response_data['new_email'] = user.pending_email
            
            return Response(response_data)
        except User.DoesNotExist:
            # If not a user token, check if it's an organization invitation token
            try:
                organization = Organization.objects.get(invitation_token=token)
                
                if organization.invitation_accepted_at:
                    return Response(
                        {'error': 'This invitation has already been used.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                if not organization.invitation_email:
                    return Response(
                        {'error': 'Invalid invitation.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                # Check if invitation has expired
                if organization.invitation_expires_at and timezone.now() > organization.invitation_expires_at:
                    return Response(
                        {'error': 'This invitation has expired.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                # Extract username from email
                username = organization.invitation_email.split('@')[0] if '@' in organization.invitation_email else organization.invitation_email
                
                return Response({
                    'organization_name': organization.name,
                    'email': organization.invitation_email,
                    'username': username,
                    'token': token,
                    'invitation_type': 'organization'
                })
            except Organization.DoesNotExist:
                return Response(
                    {'error': 'Invalid or expired invitation token.'},
                    status=status.HTTP_404_NOT_FOUND
                )
    
    def post(self, request):
        """Complete sign-up with password."""
        serializer = SignUpSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        token = serializer.validated_data['token']
        password = serializer.validated_data['password']
        
        # First check if it's a user invitation token (for email changes or user invitations)
        try:
            # Check if user exists with this token before accepting
            user_before = User.objects.get(invitation_token=token)
            is_email_change = bool(user_before.pending_email)
            
            user = UserService.accept_invitation(token, password)
            # Check if MFA is required
            mfa_required = UserService.is_mfa_required(user) and not user.mfa_enabled
            
            if is_email_change:
                message = 'Email change completed and password set successfully. MFA setup is required to activate your account.'
                mfa_required = True  # Always require MFA for email changes
            else:
                message = 'Password set successfully.' + (' MFA setup is required.' if mfa_required else ' You can now log in.')
            
            response_data = {
                'success': True,
                'message': message,
                'username': user.username,
                'email': user.email
            }
            if mfa_required:
                response_data['mfa_required'] = True
                response_data['token'] = user.invitation_token
            if is_email_change:
                response_data['email_changed'] = True
                response_data['message'] = 'Email change completed successfully. Please set up MFA to activate your account.'
            
            return Response(response_data, status=status.HTTP_201_CREATED)
        except User.DoesNotExist:
            # If not a user token, try organization invitation
            pass
        except Exception as e:
            # If it's a validation error from accept_invitation, return it
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Try organization invitation
        try:
            from django.utils import timezone
            
            organization = Organization.objects.get(invitation_token=token)
            
            if organization.invitation_accepted_at:
                return Response(
                    {'error': 'This invitation has already been used.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if not organization.invitation_email:
                return Response(
                    {'error': 'Invalid invitation.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Check if invitation has expired
            if organization.invitation_expires_at and timezone.now() > organization.invitation_expires_at:
                return Response(
                    {'error': 'This invitation has expired.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Check if user already exists
            existing_user = User.objects.filter(email=organization.invitation_email).first()
            
            if existing_user:
                # If user exists but has no organization (organization was deleted), update the user
                if existing_user.organization is None:
                    # Validate password before setting
                    password_validation.validate_password(password, user=existing_user)
                    # Update existing user with new organization
                    existing_user.organization = organization
                    existing_user.role = 'organization_admin'
                    existing_user.set_password(password)
                    existing_user.is_active = False  # Will be activated after MFA setup
                    existing_user.save()
                    user = existing_user
                    username = existing_user.username
                else:
                    # User exists and has an organization
                    return Response(
                        {'error': 'A user with this email already exists.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            else:
                # Extract username from email
                username = organization.invitation_email.split('@')[0] if '@' in organization.invitation_email else organization.invitation_email
                
                # Ensure username is unique
                base_username = username
                counter = 1
                while User.objects.filter(username=username).exists():
                    username = f"{base_username}{counter}"
                    counter += 1
                
                # Create user (organization_admin requires MFA, so account will be inactive until MFA is set up)
                user = UserService.create_user({
                    'username': username,
                    'email': organization.invitation_email,
                    'password': password,
                    'organization_id': organization.id,
                    'role': 'organization_admin',  # POC becomes organization admin
                    'is_active': False  # Will be activated after MFA setup
                })
            
            # Generate invitation token for MFA setup flow
            user.generate_invitation_token()
            user.invitation_sent_at = timezone.now()
            user.invitation_expires_at = timezone.now() + timedelta(days=7)
            user.save()
            
            # Mark organization invitation as accepted
            organization.invitation_accepted_at = timezone.now()
            organization.save()
            
            # Return response indicating MFA setup is required
            return Response({
                'success': True,
                'message': 'Password set successfully. MFA setup is required.',
                'username': username,
                'mfa_required': True,
                'token': user.invitation_token  # Return token for MFA setup
            }, status=status.HTTP_201_CREATED)
            
        except Organization.DoesNotExist:
            return Response(
                {'error': 'Invalid or expired invitation token.'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class UserInvitationView(APIView):
    """Handle user invitation acceptance."""
    permission_classes = [AllowAny]
    
    def get(self, request):
        """Get invitation details for sign-up page."""
        token = request.GET.get('token')
        if not token:
            return Response(
                {'error': 'Invitation token is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            user = User.objects.get(invitation_token=token)
            
            if not user.is_invitation_valid():
                if user.invitation_expires_at and timezone.now() > user.invitation_expires_at:
                    return Response(
                        {'error': 'This invitation has expired.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                return Response(
                    {'error': 'Invalid invitation.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Check if this is an email change
            is_email_change = bool(user.pending_email)
            
            # Get role display name
            role_display = dict(User.ROLE_CHOICES).get(user.role, user.role)
            response_data = {
                'email': user.pending_email if is_email_change else user.email,
                'username': user.username,
                'organization_name': user.organization.name if user.organization else None,
                'role': role_display,
                'token': token,
                'invitation_type': 'user',
                'is_email_change': is_email_change
            }
            
            if is_email_change:
                response_data['old_email'] = user.email
                response_data['new_email'] = user.pending_email
            
            return Response(response_data)
        except User.DoesNotExist:
            # Check if it's an organization invitation token
            try:
                organization = Organization.objects.get(invitation_token=token)
                
                # Check if invitation has expired
                if organization.invitation_expires_at and timezone.now() > organization.invitation_expires_at:
                    return Response(
                        {'error': 'This invitation has expired.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                if organization.invitation_email:
                    username = organization.invitation_email.split('@')[0] if '@' in organization.invitation_email else organization.invitation_email
                    return Response({
                        'organization_name': organization.name,
                        'email': organization.invitation_email,
                        'username': username,
                        'token': token,
                        'invitation_type': 'organization'
                    })
            except Organization.DoesNotExist:
                pass
            
            return Response(
                {'error': 'Invalid or expired invitation token.'},
                status=status.HTTP_404_NOT_FOUND
            )
    
    def post(self, request):
        """Accept invitation and set password."""
        serializer = UserInvitationAcceptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        token = serializer.validated_data['token']
        password = serializer.validated_data['password']
        
        try:
            # Check if it's a user invitation
            try:
                # Check if this is an email change before accepting
                try:
                    user_before = User.objects.get(invitation_token=token)
                    is_email_change = bool(user_before.pending_email)
                except User.DoesNotExist:
                    is_email_change = False
                
                user = UserService.accept_invitation(token, password)
                
                # Check if MFA is required
                mfa_required = UserService.is_mfa_required(user) and not user.mfa_enabled
                
                if is_email_change:
                    message = 'Email change completed and password set successfully. MFA setup is required to activate your account.'
                    mfa_required = True  # Always require MFA for email changes
                else:
                    message = 'Password set successfully.' + (' MFA setup is required.' if mfa_required else ' You can now log in.')
                
                response_data = {
                    'success': True,
                    'message': message,
                    'username': user.username,
                    'email': user.email
                }
                if mfa_required:
                    response_data['mfa_required'] = True
                    response_data['token'] = user.invitation_token
                if is_email_change:
                    response_data['email_changed'] = True
                    response_data['message'] = 'Email change completed successfully. Please set up MFA to activate your account.'
                
                return Response(response_data, status=status.HTTP_201_CREATED)
            except NotFoundError:
                # Try organization invitation
                organization = Organization.objects.get(invitation_token=token)
                
                if organization.invitation_accepted_at:
                    return Response(
                        {'error': 'This invitation has already been used.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                if not organization.invitation_email:
                    return Response(
                        {'error': 'Invalid invitation.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                # Check if invitation has expired
                if organization.invitation_expires_at and timezone.now() > organization.invitation_expires_at:
                    return Response(
                        {'error': 'This invitation has expired.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                # Check if user already exists
                existing_user = User.objects.filter(email=organization.invitation_email).first()
                
                if existing_user:
                    # If user exists but has no organization (organization was deleted), update the user
                    if existing_user.organization is None:
                        # Validate password before setting
                        password_validation.validate_password(password, user=existing_user)
                        # Update existing user with new organization
                        existing_user.organization = organization
                        existing_user.role = 'organization_admin'
                        existing_user.set_password(password)
                        existing_user.is_active = False  # Will be activated after MFA setup
                        existing_user.save()
                        user = existing_user
                        username = existing_user.username
                    else:
                        # User exists and has an organization
                        return Response(
                            {'error': 'A user with this email already exists.'},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                else:
                    # Extract username from email
                    username = organization.invitation_email.split('@')[0] if '@' in organization.invitation_email else organization.invitation_email
                    
                    # Ensure username is unique
                    base_username = username
                    counter = 1
                    while User.objects.filter(username=username).exists():
                        username = f"{base_username}{counter}"
                        counter += 1
                    
                    # Create user (organization_admin requires MFA, so account will be inactive until MFA is set up)
                    user = UserService.create_user({
                        'username': username,
                        'email': organization.invitation_email,
                        'password': password,
                        'organization_id': organization.id,
                        'role': 'organization_admin',
                        'is_active': False  # Will be activated after MFA setup
                    })
                
                # Generate invitation token for MFA setup flow
                user.generate_invitation_token()
                user.invitation_sent_at = timezone.now()
                user.invitation_expires_at = timezone.now() + timedelta(days=7)
                user.save()
                
                # Mark invitation as accepted
                organization.invitation_accepted_at = timezone.now()
                organization.save()
                
                # Return response indicating MFA setup is required
                return Response({
                    'success': True,
                    'message': 'Password set successfully. MFA setup is required.',
                    'username': username,
                    'mfa_required': True,
                    'token': user.invitation_token  # Return token for MFA setup
                }, status=status.HTTP_201_CREATED)
                
        except Organization.DoesNotExist:
            return Response(
                {'error': 'Invalid or expired invitation token.'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class ResendInvitationView(APIView):
    """Resend invitation email to user."""
    permission_classes = [IsAuthenticated, IsOrganizationAdmin]
    
    def post(self, request, pk):
        """Resend invitation email."""
        try:
            user = User.objects.get(id=pk)
            
            # Ensure Organization Admin can only resend invitations for users in their organization
            if request.user.role != 'super_admin':
                if user.organization != request.user.organization:
                    return Response(
                        {'error': 'You do not have permission to resend invitation for this user.'},
                        status=status.HTTP_403_FORBIDDEN
                    )
            
            # Resend invitation
            UserService.resend_invitation(user.id)
            
            return Response({
                'success': True,
                'message': 'Invitation email sent successfully.'
            })
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found.'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

