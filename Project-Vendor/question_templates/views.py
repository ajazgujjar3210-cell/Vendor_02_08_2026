"""
Views for question_templates app.
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from io import BytesIO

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
        
        # Include drafts if requested
        include_drafts = self.request.query_params.get('include_drafts', 'false').lower() == 'true'
        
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
        
        result = (global_templates | org_templates).distinct()
        
        # Filter out drafts unless explicitly requested
        if not include_drafts:
            result = result.exclude(status='draft')
        
        return result
    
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
            
            # Log template creation
            try:
                from audit_logs.services.audit_service import AuditService
                AuditService.log_action(
                    action_type='template_create',
                    user=request.user,
                    request=request,
                    obj=template,
                    description=f"{request.user.get_full_name()} created template: {template.name}"
                )
            except Exception:
                pass  # Don't break template creation if logging fails
            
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
        else:
            organization_id = self.request.query_params.get('organization_id')
            if organization_id:
                try:
                    from organizations.models import Organization
                    organization = Organization.objects.get(id=organization_id)
                    queryset = queryset.filter(organization=organization)
                except (ValueError, Organization.DoesNotExist):
                    queryset = queryset.none()
        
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
        
        # Filter by IDs (for template creation)
        id__in = self.request.query_params.get('id__in', None)
        if id__in:
            try:
                # Parse comma-separated IDs
                ids = [int(id_str.strip()) for id_str in id__in.split(',') if id_str.strip()]
                if ids:
                    queryset = queryset.filter(id__in=ids)
            except (ValueError, AttributeError):
                pass  # Ignore invalid id__in parameter
        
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
    
    @action(detail=False, methods=['post', 'get'])
    def export(self, request):
        """Export questions to Excel."""
        queryset = self.get_queryset()
        
        # For super admin, allow filtering by organization_id
        if request.user.role == 'super_admin':
            organization_id = None
            if request.method == 'POST':
                organization_id = request.data.get('organization_id')
            else:
                organization_id = request.query_params.get('organization_id')
            
            if organization_id:
                from organizations.models import Organization
                try:
                    organization = Organization.objects.get(id=organization_id)
                    queryset = queryset.filter(organization=organization)
                except Organization.DoesNotExist:
                    pass
        
        # Apply filters from request if provided
        question_ids = None
        if request.method == 'POST':
            question_ids = request.data.get('question_ids', None)
            filename = request.data.get('filename', 'setup_questions.xlsx')
        else:
            filename = request.query_params.get('filename', 'setup_questions.xlsx')
        
        if question_ids:
            queryset = queryset.filter(id__in=question_ids)
        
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
        if request.user.role == 'super_admin':
            # For super admin, allow specifying organization_id
            organization_id = request.data.get('organization_id')
            if organization_id:
                from organizations.models import Organization
                try:
                    organization = Organization.objects.get(id=organization_id)
                except Organization.DoesNotExist:
                    return Response(
                        {'error': f'Organization with id {organization_id} not found.'},
                        status=status.HTTP_404_NOT_FOUND
                    )
        else:
            # For non-super-admin users, use their organization
            organization = request.user.organization
        
        # Check if user wants to force create (always create new, don't update existing)
        force_create = request.data.get('force_create', False)
        if isinstance(force_create, str):
            force_create = force_create.lower() in ('true', '1', 'yes')
        
        try:
            created_count, updated_count, errors = SetupQuestionService.import_from_excel(
                file, organization, force_create=force_create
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
    def import_all(self, request):
        """Import the provided question file into every organization (super admin only)."""
        if request.user.role != 'super_admin':
            return Response(
                {'error': 'Only super admins can import for all organizations.'},
                status=status.HTTP_403_FORBIDDEN
            )

        if 'file' not in request.FILES:
            return Response(
                {'error': 'No file provided.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        force_create = request.data.get('force_create', False)
        if isinstance(force_create, str):
            force_create = force_create.lower() in ('true', '1', 'yes')

        uploaded_file = request.FILES['file']
        file_bytes = uploaded_file.read()

        from organizations.models import Organization
        organizations = Organization.objects.all()

        total_created = 0
        total_updated = 0
        results = []
        errors = []

        for org in organizations:
            try:
                created, updated, org_errors = SetupQuestionService.import_from_excel(
                    BytesIO(file_bytes),
                    org,
                    force_create=force_create
                )
                total_created += created
                total_updated += updated
                results.append({
                    'organization_id': org.id,
                    'created': created,
                    'updated': updated,
                    'errors': org_errors
                })
                if org_errors:
                    errors.extend([f"Org {org.id} ({org.name}): {err}" for err in org_errors])
            except Exception as e:
                error_message = f"Org {org.id} ({org.name}): {str(e)}"
                errors.append(error_message)
                results.append({
                    'organization_id': org.id,
                    'error': str(e)
                })

        return Response({
            'message': 'Import completed for all organizations.',
            'total_created': total_created,
            'total_updated': total_updated,
            'details': results,
            'errors': errors
        }, status=status.HTTP_200_OK)
    
    @action(detail=False, methods=['post'])
    def create_template(self, request):
        """Create template from selected questions or filtered questions."""
        template_data = request.data.get('template_data', {})
        question_ids = request.data.get('question_ids', None)
        filters = request.data.get('filters', {})
        save_as_draft = request.data.get('save_as_draft', False)
        
        # For drafts, name is optional
        if not save_as_draft and not template_data.get('name'):
            return Response(
                {'error': 'Template name is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Set status to draft if save_as_draft is True
        if save_as_draft:
            template_data['status'] = 'draft'
            # Use default name if not provided
            if not template_data.get('name'):
                template_data['name'] = f'Draft Template - {request.user.username}'
        else:
            template_data['status'] = 'published'
        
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
        
        # Get question_data with weightages if provided
        question_data = request.data.get('question_data', None)
        question_weightages = {}
        if question_data:
            # Create a dict mapping question_id to weightage
            for q_data in question_data:
                question_weightages[q_data.get('id')] = q_data.get('weightage', 1.0)
        
        try:
            # Check if updating existing draft
            draft_id = request.data.get('draft_id', None)
            template = None
            
            if draft_id and save_as_draft:
                # Update existing draft
                try:
                    template = QuestionTemplate.objects.get(
                        id=draft_id,
                        status='draft',
                        organization=organization
                    )
                    # Update template fields
                    template.name = template_data.get('name', template.name)
                    template.description = template_data.get('description', template.description)
                    template.category = template_data.get('category', template.category)
                    template.framework = template_data.get('framework', template.framework)
                    template.save()
                    
                    # Delete old questions and recreate
                    template.questions.all().delete()
                except QuestionTemplate.DoesNotExist:
                    pass  # Create new draft if not found
            
            if not template:
                # Create new template (draft or published)
                template = SetupQuestionService.create_template_from_questions(
                    question_ids, template_data, organization, question_weightages
                )
            else:
                # Add questions to existing draft
                questions = SetupQuestion.objects.filter(id__in=question_ids)
                question_map = {q.id: q for q in questions}
                ordered_questions = [question_map[qid] for qid in question_ids if qid in question_map]
                
                from question_templates.models import Question
                for idx, setup_question in enumerate(ordered_questions):
                    weightage = 1.0
                    if question_weightages and setup_question.id in question_weightages:
                        weightage = float(question_weightages[setup_question.id])
                    elif setup_question.weightage:
                        weightage = float(setup_question.weightage)
                    
                    Question.objects.create(
                        template=template,
                        question_text=setup_question.question_text,
                        question_type=setup_question.question_type,
                        category=setup_question.category,
                        domain=setup_question.domain,
                        control=setup_question.control,
                        order=idx,
                        is_required=setup_question.is_required,
                        weightage=weightage
                    )
            
            from .serializers import QuestionTemplateSerializer
            serializer = QuestionTemplateSerializer(template)
            return Response({
                'template': serializer.data,
                'questions_count': len(question_ids),
                'is_draft': template.status == 'draft'
            }, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=False, methods=['get'])
    def get_draft(self, request):
        """Get the latest draft template for the current user."""
        organization = None
        if request.user.role != 'super_admin':
            organization = request.user.organization
        
        try:
            draft = QuestionTemplate.objects.filter(
                status='draft',
                organization=organization
            ).order_by('-updated_at').first()
            
            if draft:
                from .serializers import QuestionTemplateSerializer
                serializer = QuestionTemplateSerializer(draft)
                return Response(serializer.data, status=status.HTTP_200_OK)
            else:
                return Response({'draft': None}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def publish_draft(self, request, pk=None):
        """Publish a draft template."""
        try:
            template = self.get_object()
            if template.status != 'draft':
                return Response(
                    {'error': 'Template is not a draft.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            template.status = 'published'
            template.save()
            
            from .serializers import QuestionTemplateSerializer
            serializer = QuestionTemplateSerializer(template)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

