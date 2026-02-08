"""
Views for assessments app.
"""
from django.db import IntegrityError
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from core.permissions import IsOrganizationAdmin, IsSimpleUserOrAbove
from .models import Assessment, Project
from .serializers import AssessmentSerializer, ProjectCreateSerializer
from .services.assessment_service import AssessmentService
from vendors.models import Vendor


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

    @action(detail=True, methods=['post'])
    def schedule_reassessment(self, request, pk=None):
        """Set next reassessment date for an approved assessment."""
        from datetime import datetime
        assessment = self.get_object()
        next_date_str = request.data.get('next_reassessment_date')
        if not next_date_str:
            return Response(
                {'error': 'next_reassessment_date is required (YYYY-MM-DD).'},
                status=status.HTTP_400_BAD_REQUEST
            )
        try:
            next_date = datetime.strptime(next_date_str, '%Y-%m-%d').date()
        except ValueError:
            return Response(
                {'error': 'next_reassessment_date must be YYYY-MM-DD.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        interval_months = request.data.get('reassessment_interval_months')
        if interval_months is not None:
            try:
                interval_months = int(interval_months)
                if interval_months < 0:
                    interval_months = None
            except (TypeError, ValueError):
                interval_months = None
        try:
            updated = AssessmentService.schedule_reassessment(
                assessment.id, next_date, interval_months
            )
            serializer = self.get_serializer(updated)
            return Response(serializer.data)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class ProjectCreateView(APIView):
    """Create a new Project for the current org; optionally link to a vendor."""
    permission_classes = [IsAuthenticated, IsSimpleUserOrAbove]

    def post(self, request):
        serializer = ProjectCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        name = (serializer.validated_data.get('name') or '').strip()
        description = (serializer.validated_data.get('description') or '').strip()
        vendor_id = serializer.validated_data.get('vendor_id')

        if not name:
            return Response(
                {'error': 'Project name is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        org = None
        if request.user.role != 'super_admin':
            if not request.user.organization:
                return Response(
                    {'error': 'User must be associated with an organization.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            org = request.user.organization
        else:
            org_id = request.data.get('organization_id')
            if org_id:
                from organizations.models import Organization
                try:
                    org = Organization.objects.get(pk=org_id)
                except Organization.DoesNotExist:
                    return Response(
                        {'error': 'Organization not found.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            else:
                return Response(
                    {'error': 'Organization is required for super_admin.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

        try:
            project = Project.objects.create(
                organization=org,
                name=name,
                description=description
            )
        except IntegrityError:
            return Response(
                {'error': 'Project with this name already exists.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if vendor_id and org:
            try:
                vendor = Vendor.objects.get(pk=vendor_id, organization=org)
                vendor.projects_m2m.add(project)
            except Vendor.DoesNotExist:
                pass

        return Response(
            {'id': project.id, 'name': project.name},
            status=status.HTTP_201_CREATED
        )

