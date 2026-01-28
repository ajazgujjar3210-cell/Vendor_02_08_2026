"""
Views for questionnaires app.
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.views import APIView
from rest_framework.exceptions import NotFound
from rest_framework.authentication import SessionAuthentication
from rest_framework_simplejwt.authentication import JWTAuthentication

from core.permissions import IsSimpleUserOrAbove
from core.utils.exceptions import NotFoundError
from .models import Questionnaire, QuestionnaireResponseFile
from .serializers import QuestionnaireSerializer, QuestionnaireCreateSerializer
from .services.questionnaire_service import QuestionnaireService
from django.http import FileResponse, Http404
from django.conf import settings
import os


class QuestionnaireViewSet(viewsets.ModelViewSet):
    """ViewSet for Questionnaire management."""
    queryset = Questionnaire.objects.all()
    serializer_class = QuestionnaireSerializer
    permission_classes = [IsAuthenticated, IsSimpleUserOrAbove]
    
    def get_serializer_class(self):
        if self.action == 'create':
            return QuestionnaireCreateSerializer
        return QuestionnaireSerializer
    
    def get_queryset(self):
        """Filter by organization if not super admin, and exclude archived items."""
        queryset = super().get_queryset()
        
        # Exclude archived items from normal views (archived items have vendor=NULL)
        queryset = queryset.exclude(is_archived=True).exclude(vendor__isnull=True)
        
        if self.request.user.role != 'super_admin':
            # For non-archived items, filter by vendor organization
            queryset = queryset.filter(vendor__organization=self.request.user.organization)
        
        # OPTIMIZED: Add select_related and prefetch_related to avoid N+1 queries
        queryset = queryset.select_related('vendor', 'vendor__organization').prefetch_related(
            'questions', 'questions__question', 'responses', 'responses__question', 'responses__files'
        )
        
        return queryset
    
    def create(self, request, *args, **kwargs):
        """Create a new questionnaire."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        try:
            questionnaire = QuestionnaireService.create_questionnaire(serializer.validated_data)
            response_serializer = QuestionnaireSerializer(questionnaire)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def send(self, request, pk=None):
        """Send questionnaire to vendor."""
        questionnaire = self.get_object()
        try:
            updated_questionnaire = QuestionnaireService.send_questionnaire(questionnaire.id)
            return Response({
                'success': True,
                'message': 'Questionnaire sent successfully',
                'vendor_name': updated_questionnaire.vendor.company_name,
                'access_token': updated_questionnaire.access_token
            })
        except Exception as e:
            return Response(
                {
                    'success': False,
                    'error': str(e),
                    'vendor_name': questionnaire.vendor.company_name if hasattr(questionnaire, 'vendor') else 'Unknown'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

    @action(detail=True, methods=['post'])
    def decline_consent(self, request, pk=None):
        """Decline security scan consent for a questionnaire."""
        questionnaire = self.get_object()
        try:
            updated_questionnaire = QuestionnaireService.decline_consent(questionnaire.id)
            return Response({
                'success': True,
                'message': 'Consent declined successfully',
                'status': updated_questionnaire.status
            })
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['get'])
    def download_report(self, request, pk=None):
        """Download PDF report for a completed questionnaire."""
        from django.http import HttpResponse
        from .services.report_service import QuestionnaireReportService
        
        questionnaire = self.get_object()
        
        # Get vendor name from vendor or archived vendor info
        vendor_name = 'Unknown'
        if questionnaire.vendor:
            vendor_name = questionnaire.vendor.company_name
        elif questionnaire.archived_vendor_info:
            vendor_name = questionnaire.archived_vendor_info.get('company_name', 'Unknown')
        
        try:
            # Check if questionnaire is declined
            if questionnaire.status == 'declined':
                pdf_buffer = QuestionnaireReportService.generate_declined_consent_report(questionnaire.id)
                filename = f"declined_consent_report_{vendor_name}_{questionnaire.id}_{questionnaire.updated_at.strftime('%Y%m%d') if questionnaire.updated_at else 'report'}.pdf"
            # Check if questionnaire is completed (100%)
            elif questionnaire.status == 'completed' and questionnaire.completion_percentage >= 100:
                pdf_buffer = QuestionnaireReportService.generate_pdf_report(questionnaire.id)
                filename = f"questionnaire_report_{vendor_name}_{questionnaire.id}_{questionnaire.completed_at.strftime('%Y%m%d') if questionnaire.completed_at else 'report'}.pdf"
            else:
                return Response(
                    {'error': 'Report can only be downloaded for completed questionnaires (100% completion) or declined questionnaires.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Create HTTP response with PDF
            response = HttpResponse(pdf_buffer.read(), content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            
            return response
        except ValueError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            import logging
            logger = logging.getLogger('questionnaires')
            logger.error(f"Error generating questionnaire report: {str(e)}", exc_info=True)
            return Response(
                {'error': 'Failed to generate report. Please try again.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class VendorQuestionnaireView(viewsets.ReadOnlyModelViewSet):
    """Public view for vendors to access questionnaires."""
    queryset = Questionnaire.objects.all()
    serializer_class = QuestionnaireSerializer
    permission_classes = [AllowAny]
    authentication_classes = []  # No authentication required
    lookup_field = 'access_token'
    lookup_url_kwarg = 'token'
    
    def get_object(self):
        """Get questionnaire by access token."""
        token = self.kwargs.get('token')
        if not token:
            from rest_framework.exceptions import NotFound
            raise NotFound('Access token is required.')
        return QuestionnaireService.get_questionnaire_by_token(token)


class VendorQuestionnaireDetailView(APIView):
    """Public API view for vendors to access questionnaires by token."""
    permission_classes = [AllowAny]
    authentication_classes = []
    
    def get(self, request, token):
        """Retrieve questionnaire by access token."""
        try:
            questionnaire = QuestionnaireService.get_questionnaire_by_token(token)
            serializer = QuestionnaireSerializer(questionnaire, context={'request': request})
            return Response(serializer.data)
        except NotFoundError as e:
            raise NotFound(str(e))
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class VendorMarkOpenedView(APIView):
    """Public view for vendors to mark questionnaire as opened."""
    permission_classes = [AllowAny]
    authentication_classes = []
    
    def post(self, request, token):
        """Mark questionnaire as opened (change status from 'sent' to 'in_progress')."""
        try:
            questionnaire = QuestionnaireService.mark_as_opened(token)
            return Response({
                'success': True,
                'message': 'Questionnaire marked as opened',
                'status': questionnaire.status
            })
        except NotFoundError as e:
            raise NotFound(str(e))
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class VendorQuestionnaireTemplateView(APIView):
    """Public view to serve HTML template for vendor questionnaire."""
    permission_classes = [AllowAny]
    authentication_classes = []
    
    def get(self, request, token):
        """Serve the questionnaire HTML template."""
        from django.shortcuts import render
        try:
            questionnaire = QuestionnaireService.get_questionnaire_by_token(token)
            return render(request, 'vendor/questionnaire.html', {
                'questionnaire': questionnaire,
                'token': token
            })
        except NotFoundError:
            from django.http import HttpResponseNotFound
            return HttpResponseNotFound('Questionnaire not found or invalid access token.')


class VendorResponseView(APIView):
    """Public view for vendors to submit questionnaire responses."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []  # Disable throttling for vendor responses
    throttle_scope = None
    
    def post(self, request, questionnaire_id, question_id):
        """Submit a response to a question."""
        try:
            # Extract files from request
            files = []
            if request.FILES:
                # Get all files with 'files' key (multiple files)
                if 'files' in request.FILES:
                    files_list = request.FILES.getlist('files')
                    files.extend(files_list)
                # Also check for single file uploads
                for key in request.FILES:
                    if key.startswith('file_'):
                        files.append(request.FILES[key])
            
            response = QuestionnaireService.submit_response(
                questionnaire_id=questionnaire_id,
                question_id=question_id,
                data=request.data,
                files=files
            )
            
            from .serializers import QuestionnaireResponseSerializer
            serializer = QuestionnaireResponseSerializer(response, context={'request': request})
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        except NotFoundError as e:
            raise NotFound(str(e))
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class VendorDeclineConsentView(APIView):
    """Public view for vendors to decline security scan consent."""
    permission_classes = [AllowAny]
    authentication_classes = []
    
    def post(self, request, token):
        """Decline security scan consent for a questionnaire."""
        try:
            questionnaire = QuestionnaireService.get_questionnaire_by_token(token)
            updated_questionnaire = QuestionnaireService.decline_consent(questionnaire.id)
            return Response({
                'success': True,
                'message': 'Consent declined successfully',
                'status': updated_questionnaire.status
            })
        except NotFoundError as e:
            raise NotFound(str(e))
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class ResponseFileDownloadView(APIView):
    """View for downloading questionnaire response files."""
    permission_classes = [AllowAny]  # Allow both authenticated and unauthenticated
    authentication_classes = [JWTAuthentication, SessionAuthentication]  # Support both JWT and session auth
    
    def get(self, request, questionnaire_id, response_id, file_id, token=None):
        """
        Download a file attached to a questionnaire response.
        
        For vendors: Use token parameter (public access)
        For admins: Use authentication (must be logged in)
        """
        try:
            # Get the file
            try:
                response_file = QuestionnaireResponseFile.objects.select_related(
                    'response', 'response__questionnaire'
                ).get(id=file_id, response_id=response_id)
            except QuestionnaireResponseFile.DoesNotExist:
                raise Http404('File not found.')
            
            questionnaire = response_file.response.questionnaire
            
            # Check permissions
            if token:
                # Vendor access via token
                if questionnaire.access_token != token:
                    raise Http404('Invalid access token.')
            else:
                # Admin access - must be authenticated
                # DRF should have authenticated the user if JWT token was provided
                # Check if user is authenticated (either via JWT or session)
                if not request.user or not request.user.is_authenticated:
                    return Response(
                        {'error': 'Authentication required. Please ensure you are logged in.'},
                        status=status.HTTP_401_UNAUTHORIZED
                    )
                
                # Check if user has permission (super admin or organization admin)
                if not (request.user.is_superuser or 
                       (request.user.organization and 
                        response_file.response.questionnaire.vendor and
                        response_file.response.questionnaire.vendor.organization == request.user.organization)):
                    return Response(
                        {'error': 'You do not have permission to access this file.'},
                        status=status.HTTP_403_FORBIDDEN
                    )
            
            # Check if file exists
            if not response_file.file or not os.path.exists(response_file.file.path):
                raise Http404('File not found on server.')
            
            # Serve file with proper headers
            file_response = FileResponse(
                response_file.file.open('rb'),
                content_type=response_file.mime_type or 'application/octet-stream'
            )
            file_response['Content-Disposition'] = f'attachment; filename="{response_file.original_filename}"'
            file_response['Content-Length'] = response_file.file_size
            
            return file_response
            
        except Http404:
            raise
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

