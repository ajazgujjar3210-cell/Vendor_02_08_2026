"""
Password reset views.
"""
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from django.contrib.auth import password_validation

from .models import User
from .services.user_service import UserService
from core.utils.exceptions import NotFoundError, ValidationError


class PasswordResetRequestView(APIView):
    """Request password reset via email."""
    permission_classes = [AllowAny]
    
    def post(self, request):
        """Request password reset."""
        email = request.data.get('email', '').strip()
        
        if not email:
            return Response(
                {'error': 'Email is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Request password reset (always return success for security)
        user = UserService.request_password_reset(email)
        
        # Always return success message to prevent email enumeration
        return Response({
            'success': True,
            'message': 'If an account exists with this email, a password reset link has been sent.'
        }, status=status.HTTP_200_OK)


class PasswordResetConfirmView(APIView):
    """Confirm password reset with token."""
    permission_classes = [AllowAny]
    
    def get(self, request):
        """Validate password reset token."""
        token = request.query_params.get('token')
        
        if not token:
            return Response(
                {'valid': False, 'error': 'Token is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            user = User.objects.get(password_reset_token=token)
            if user.is_password_reset_token_valid():
                return Response({
                    'valid': True,
                    'email': user.email
                })
            else:
                return Response({
                    'valid': False,
                    'error': 'This password reset link has expired.'
                }, status=status.HTTP_400_BAD_REQUEST)
        except User.DoesNotExist:
            return Response({
                'valid': False,
                'error': 'Invalid password reset token.'
            }, status=status.HTTP_400_BAD_REQUEST)
    
    def post(self, request):
        """Reset password with token."""
        token = request.data.get('token')
        password = request.data.get('password')
        password_confirm = request.data.get('password_confirm')
        reset_mfa = request.data.get('reset_mfa', False)
        
        if not token:
            return Response(
                {'error': 'Token is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not password:
            return Response(
                {'error': 'Password is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if password != password_confirm:
            return Response(
                {'error': 'Passwords do not match.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            result = UserService.reset_password(token, password, reset_mfa=reset_mfa)
            user = result['user']
            mfa_qr_code = result.get('mfa_qr_code')
            
            response_data = {
                'success': True,
                'message': 'Password has been reset successfully.'
            }
            
            # If MFA reset was requested, include QR code
            if reset_mfa and mfa_qr_code:
                response_data['mfa_qr_code'] = mfa_qr_code
                response_data['reset_mfa'] = True
            
            return Response(response_data)
        except NotFoundError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_404_NOT_FOUND
            )
        except ValidationError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class PasswordResetMFAConfirmView(APIView):
    """Confirm MFA setup after password reset."""
    permission_classes = [AllowAny]
    
    def post(self, request):
        """Confirm MFA setup with verification code."""
        token = request.data.get('token')
        code = request.data.get('code')
        
        if not token:
            return Response(
                {'error': 'Token is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not code:
            return Response(
                {'error': 'MFA verification code is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            user = UserService.confirm_mfa_after_password_reset(token, code)
            return Response({
                'success': True,
                'message': 'MFA has been set up successfully. You can now log in.'
            })
        except NotFoundError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_404_NOT_FOUND
            )
        except ValidationError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

