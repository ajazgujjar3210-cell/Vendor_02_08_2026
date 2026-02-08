"""
Views for organizations app.
"""
from django.db.models import Count
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from core.permissions import IsSuperAdmin
from .models import Organization
from .serializers import OrganizationSerializer
from .services.organization_service import OrganizationService


class OrganizationViewSet(viewsets.ModelViewSet):
    """ViewSet for Organization management."""
    queryset = Organization.objects.all()
    serializer_class = OrganizationSerializer
    permission_classes = [IsAuthenticated, IsSuperAdmin]
    
    def get_queryset(self):
        """Optimize queryset with annotations to avoid N+1 queries for counts."""
        return Organization.objects.annotate(
            user_count=Count('users', distinct=True),
            vendor_count=Count('vendors', distinct=True)
        ).all()
    
    def create(self, request, *args, **kwargs):
        """Create a new organization."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        try:
            organization = OrganizationService.create_organization(serializer.validated_data)
            
            # Log organization creation
            try:
                from audit_logs.services.audit_service import AuditService
                AuditService.log_action(
                    action_type='organization_create',
                    user=request.user,
                    request=request,
                    obj=organization,
                    description=f"{request.user.get_full_name()} created organization: {organization.name}"
                )
            except Exception:
                pass  # Don't break organization creation if logging fails
            
            response_serializer = self.get_serializer(organization)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def update(self, request, *args, **kwargs):
        """Update an organization."""
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        
        try:
            organization = OrganizationService.update_organization(
                instance.id,
                serializer.validated_data
            )
            
            # Log organization update
            try:
                from audit_logs.services.audit_service import AuditService
                AuditService.log_action(
                    action_type='organization_update',
                    user=request.user,
                    request=request,
                    obj=organization,
                    description=f"{request.user.get_full_name()} updated organization: {organization.name}"
                )
            except Exception:
                pass  # Don't break organization update if logging fails
            
            response_serializer = self.get_serializer(organization)
            return Response(response_serializer.data)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

    def destroy(self, request, *args, **kwargs):
        """Organization deletion is not allowed. Organizations can only be deactivated."""
        return Response(
            {'error': 'Organization deletion is not allowed. Please deactivate the organization instead.'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED
        )

