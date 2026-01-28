"""
Views for notifications app.
"""
from rest_framework import generics, permissions
from rest_framework.permissions import IsAuthenticated
from core.permissions import IsOrganizationAdmin

from .models import EmailTemplate, EmailLog
from .serializers import EmailTemplateSerializer, EmailLogSerializer


class EmailTemplateListCreateView(generics.ListCreateAPIView):
    """List and create email templates."""
    queryset = EmailTemplate.objects.all()
    serializer_class = EmailTemplateSerializer
    permission_classes = [IsAuthenticated, IsOrganizationAdmin]


class EmailTemplateDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete email template."""
    queryset = EmailTemplate.objects.all()
    serializer_class = EmailTemplateSerializer
    permission_classes = [IsAuthenticated, IsOrganizationAdmin]


class EmailLogListView(generics.ListAPIView):
    """List email logs."""
    queryset = EmailLog.objects.all()
    serializer_class = EmailLogSerializer
    permission_classes = [IsAuthenticated, IsOrganizationAdmin]
    
    def get_queryset(self):
        """Filter by organization if not super admin."""
        queryset = super().get_queryset()
        if self.request.user.role != 'super_admin':
            # Filter by organization context if available
            if hasattr(self.request, 'organization') and self.request.organization:
                # This would need to be implemented based on how emails are linked to organizations
                pass
        return queryset

