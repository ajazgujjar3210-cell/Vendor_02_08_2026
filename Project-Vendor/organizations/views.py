"""
Views for organizations app.
"""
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
    
    def create(self, request, *args, **kwargs):
        """Create a new organization."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        try:
            organization = OrganizationService.create_organization(serializer.validated_data)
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
            response_serializer = self.get_serializer(organization)
            return Response(response_serializer.data)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

    def destroy(self, request, *args, **kwargs):
        """Delete an organization."""
        instance = self.get_object()
        
        try:
            OrganizationService.delete_organization(instance.id)
            return Response(
                {'success': True, 'message': 'Organization deleted successfully.'},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

