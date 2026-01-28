"""
Views for question_templates app.
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination

from core.permissions import IsOrganizationAdmin, IsOrganizationAdminOrReadOnly, IsSimpleUserOrAbove
from .models import QuestionTemplate, SetupQuestion
from .serializers import (
    QuestionTemplateSerializer, QuestionTemplateCreateSerializer,
    SetupQuestionSerializer
)
from .services.template_service import TemplateService
from .services.setup_question_service import SetupQuestionService


class SetupQuestionPagination(PageNumberPagination):
    """Custom pagination for SetupQuestion - 100 items per page."""
    page_size = 100
    page_size_query_param = 'page_size'
    max_page_size = 5000


class QuestionTemplateViewSet(viewsets.ModelViewSet):
    """ViewSet for QuestionTemplate management."""
    queryset = QuestionTemplate.objects.all()
    serializer_class = QuestionTemplateSerializer
    permission_classes = [IsAuthenticated, IsSimpleUserOrAbove]
    
    def get_serializer_class(self):
        if self.action == 'create':
            return QuestionTemplateCreateSerializer
        return QuestionTemplateSerializer
    
    def get_queryset(self):
        """Filter by organization and scope."""
        queryset = super().get_queryset()
        
        # Include global templates
        global_templates = queryset.filter(scope='global')
        
        # Include organization templates
        if self.request.user.role == 'super_admin':
            org_templates = queryset.filter(scope='organization')
        else:
            org_templates = queryset.filter(
                scope='organization',
                organization=self.request.user.organization
            )
        
        return (global_templates | org_templates).distinct()
    
    def create(self, request, *args, **kwargs):
        """Create a new question template."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        try:
            organization = None
            if request.user.role != 'super_admin':
                organization = request.user.organization
            
            template = TemplateService.create_template(
                serializer.validated_data,
                organization
            )
            response_serializer = QuestionTemplateSerializer(template)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class SetupQuestionViewSet(viewsets.ModelViewSet):
    """ViewSet for SetupQuestion management."""
    queryset = SetupQuestion.objects.all()
    serializer_class = SetupQuestionSerializer
    permission_classes = [IsAuthenticated, IsSimpleUserOrAbove]
    pagination_class = SetupQuestionPagination
    
    def get_queryset(self):
        """Filter by organization and apply search/filters."""
        queryset = super().get_queryset()
        
        # Filter by organization
        if self.request.user.role != 'super_admin':
            queryset = queryset.filter(organization=self.request.user.organization)
        
        # Search by question text
        search = self.request.query_params.get('search', None)
        if search:
            queryset = queryset.filter(question_text__icontains=search)
        
        # Filter by category
        category = self.request.query_params.get('category', None)
        if category:
            queryset = queryset.filter(category=category)
        
        # Filter by domain
        domain = self.request.query_params.get('domain', None)
        if domain:
            queryset = queryset.filter(domain=domain)
        
        # Filter by control
        control = self.request.query_params.get('control', None)
        if control:
            queryset = queryset.filter(control=control)
        
        # Filter by framework
        framework = self.request.query_params.get('framework', None)
        if framework:
            queryset = queryset.filter(framework=framework)
        
        return queryset.order_by('order', 'id')
    
    def perform_create(self, serializer):
        """Set organization on create."""
        organization = None
        if self.request.user.role != 'super_admin':
            organization = self.request.user.organization
        serializer.save(organization=organization)
    
    @action(detail=False, methods=['get'])
    def filters(self, request):
        """Get distinct values for filters."""
        queryset = self.get_queryset()
        
        categories = queryset.exclude(category='').values_list('category', flat=True).distinct().order_by('category')
        domains = queryset.exclude(domain='').values_list('domain', flat=True).distinct().order_by('domain')
        controls = queryset.exclude(control='').values_list('control', flat=True).distinct().order_by('control')
        frameworks = queryset.exclude(framework='').values_list('framework', flat=True).distinct().order_by('framework')
        
        return Response({
            'categories': list(categories),
            'domains': list(domains),
            'controls': list(controls),
            'frameworks': list(frameworks)
        })
    
    @action(detail=False, methods=['post'])
    def export(self, request):
        """Export questions to Excel."""
        queryset = self.get_queryset()
        
        # Apply filters from request if provided
        question_ids = request.data.get('question_ids', None)
        if question_ids:
            queryset = queryset.filter(id__in=question_ids)
        
        filename = request.data.get('filename', 'setup_questions.xlsx')
        return SetupQuestionService.export_to_excel(queryset, filename)
    
    @action(detail=False, methods=['post'])
    def import_questions(self, request):
        """Import questions from Excel."""
        if 'file' not in request.FILES:
            return Response(
                {'error': 'No file provided.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        file = request.FILES['file']
        
        organization = None
        if request.user.role != 'super_admin':
            organization = request.user.organization
        
        try:
            created_count, updated_count, errors = SetupQuestionService.import_from_excel(
                file, organization
            )
            
            return Response({
                'message': f'Import completed. Created: {created_count}, Updated: {updated_count}',
                'created': created_count,
                'updated': updated_count,
                'errors': errors
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=False, methods=['post'])
    def create_template(self, request):
        """Create template from selected questions or filtered questions."""
        template_data = request.data.get('template_data', {})
        question_ids = request.data.get('question_ids', None)
        filters = request.data.get('filters', {})
        
        if not template_data.get('name'):
            return Response(
                {'error': 'Template name is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # If question_ids are provided, use them directly
        if question_ids:
            # Validate that all question IDs exist and belong to user's organization
            queryset = self.get_queryset()
            valid_question_ids = list(queryset.filter(id__in=question_ids).values_list('id', flat=True))
            
            if not valid_question_ids:
                return Response(
                    {'error': 'No valid questions selected.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            question_ids = valid_question_ids
        else:
            # Otherwise, use filters to get all matching questions
            queryset = self.get_queryset()
            
            # Apply filters from request
            search = filters.get('search', '')
            if search:
                queryset = queryset.filter(question_text__icontains=search)
            
            domain = filters.get('domain', '')
            if domain:
                queryset = queryset.filter(domain=domain)
            
            control = filters.get('control', '')
            if control:
                queryset = queryset.filter(control=control)
            
            framework = filters.get('framework', '')
            if framework:
                queryset = queryset.filter(framework=framework)
            
            # Get all question IDs from filtered queryset (without pagination)
            question_ids = list(queryset.values_list('id', flat=True))
            
            if not question_ids:
                return Response(
                    {'error': 'No questions match the selected filters.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        organization = None
        if request.user.role != 'super_admin':
            organization = request.user.organization
        
        try:
            template = SetupQuestionService.create_template_from_questions(
                question_ids, template_data, organization
            )
            
            from .serializers import QuestionTemplateSerializer
            serializer = QuestionTemplateSerializer(template)
            return Response({
                'template': serializer.data,
                'questions_count': len(question_ids)
            }, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

