"""
Views for assessments app.
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from core.permissions import IsOrganizationAdmin
from .models import Assessment
from .serializers import AssessmentSerializer
from .services.assessment_service import AssessmentService


class AssessmentViewSet(viewsets.ModelViewSet):
    """ViewSet for Assessment management."""
    queryset = Assessment.objects.all()
    serializer_class = AssessmentSerializer
    permission_classes = [IsAuthenticated, IsOrganizationAdmin]
    
    def get_queryset(self):
        """Filter by organization if not super admin."""
        queryset = super().get_queryset()
        if self.request.user.role != 'super_admin':
            queryset = queryset.filter(vendor__organization=self.request.user.organization)
        return queryset
    
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """Approve an assessment."""
        assessment = self.get_object()
        notes = request.data.get('notes', '')
        with_controls = request.data.get('with_controls', False)
        
        try:
            updated_assessment = AssessmentService.approve_assessment(
                assessment.id,
                request.user,
                notes,
                with_controls
            )
            serializer = self.get_serializer(updated_assessment)
            return Response(serializer.data)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        """Reject an assessment."""
        assessment = self.get_object()
        notes = request.data.get('notes', '')
        
        if not notes:
            return Response(
                {'error': 'Rejection notes are required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            updated_assessment = AssessmentService.reject_assessment(
                assessment.id,
                request.user,
                notes
            )
            serializer = self.get_serializer(updated_assessment)
            return Response(serializer.data)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def calculate_scores(self, request, pk=None):
        """Calculate assessment scores."""
        assessment = self.get_object()
        try:
            scores = AssessmentService.calculate_scores(assessment.id)
            return Response(scores)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

