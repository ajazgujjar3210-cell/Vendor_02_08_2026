"""
URL routing for users app.
"""
from django.urls import path
from .views import (
    LoginView, RefreshTokenView, CurrentUserView, UserListView, UserDetailView,
    MFAStatusView, MFAStartSetupView, MFAConfirmSetupView,
    MFASetupSignupView, MFAConfirmSignupView,
    PasswordChangeView, SignUpView, UserInvitationView, ResendInvitationView
)
from .views_password_reset import PasswordResetRequestView, PasswordResetConfirmView, PasswordResetMFAConfirmView

urlpatterns = [
    path('login/', LoginView.as_view(), name='login'),
    path('login/refresh/', RefreshTokenView.as_view(), name='token-refresh'),
    path('signup/', SignUpView.as_view(), name='signup'),
    path('invitation/', UserInvitationView.as_view(), name='user-invitation'),
    path('users/me/', CurrentUserView.as_view(), name='current-user'),
    path('users/', UserListView.as_view(), name='user-list'),
    path('users/<int:pk>/', UserDetailView.as_view(), name='user-detail'),
    path('users/<int:pk>/resend-invitation/', ResendInvitationView.as_view(), name='resend-invitation'),
    path('mfa/status/', MFAStatusView.as_view(), name='mfa-status'),
    path('mfa/setup/start/', MFAStartSetupView.as_view(), name='mfa-setup-start'),
    path('mfa/setup/confirm/', MFAConfirmSetupView.as_view(), name='mfa-setup-confirm'),
    path('mfa/setup-signup/', MFASetupSignupView.as_view(), name='mfa-setup-signup'),
    path('mfa/confirm-signup/', MFAConfirmSignupView.as_view(), name='mfa-confirm-signup'),
    path('password/change/', PasswordChangeView.as_view(), name='password-change'),
    path('password/reset/request/', PasswordResetRequestView.as_view(), name='password-reset-request'),
    path('password/reset/confirm/', PasswordResetConfirmView.as_view(), name='password-reset-confirm'),
    path('reset-password/mfa-confirm/', PasswordResetMFAConfirmView.as_view(), name='password-reset-mfa-confirm'),
]

