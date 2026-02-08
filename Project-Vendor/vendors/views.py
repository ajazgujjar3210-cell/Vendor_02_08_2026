"""
Views for vendors app.
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from django.utils import timezone
from django.db.models import Q

from core.permissions import IsViewOnlyReadOnly, IsSimpleUserOrAbove, IsOrganizationAdmin
from .models import Vendor, VendorPOC, VendorFieldSettings
from .serializers import (
    VendorSerializer, VendorCreateSerializer, VendorPOCSerializer,
    VendorFieldSettingsSerializer
)
from .services.vendor_service import VendorService, POCService


class VendorViewSet(viewsets.ModelViewSet):
    """ViewSet for Vendor management."""
    queryset = Vendor.objects.all()
    serializer_class = VendorSerializer
    permission_classes = [IsAuthenticated]
    
    def get_permissions(self):
        """Allow simple users to create/update, but only admins to delete."""
        if self.action == 'destroy':
            # Only organization admins can delete vendors
            return [IsAuthenticated(), IsOrganizationAdmin()]
        else:
            # All authenticated users (simple users and above) can create, read, update
            return [IsAuthenticated(), IsSimpleUserOrAbove()]
    
    def get_serializer_class(self):
        if self.action == 'create':
            return VendorCreateSerializer
        return VendorSerializer
    
    def get_queryset(self):
        """Filter by organization if not super admin."""
        queryset = super().get_queryset()
        if self.request.user.role != 'super_admin':
            queryset = queryset.filter(organization=self.request.user.organization)
        
        # OPTIMIZED: Add select_related and prefetch_related to avoid N+1 queries
        queryset = queryset.select_related('organization', 'created_by').prefetch_related('pocs', 'projects_m2m')
        
        # Search filter
        search = self.request.query_params.get('search', None)
        if search:
            queryset = queryset.filter(company_name__icontains=search)
        
        # Status filter (vendor.status or assessment approval_status for approved/rejected)
        status_filter = self.request.query_params.get('status', None)
        if status_filter:
            if status_filter == 'approved':
                queryset = queryset.filter(
                    assessments__approval_status__in=['approved', 'approved_with_controls']
                ).distinct()
            elif status_filter == 'rejected':
                queryset = queryset.filter(assessments__approval_status='rejected').distinct()
            else:
                queryset = queryset.filter(status=status_filter)
        
        # Risk level filter
        risk_level = self.request.query_params.get('risk_level', None)
        if risk_level:
            queryset = queryset.filter(risk_level=risk_level)
        
        return queryset
    
    def get_serializer_context(self):
        """Add organization to serializer context for dynamic validation."""
        context = super().get_serializer_context()
        if self.request.user and self.request.user.organization:
            context['organization'] = self.request.user.organization
        return context
    
    def create(self, request, *args, **kwargs):
        """Create a new vendor."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        try:
            vendor = VendorService.create_vendor(serializer.validated_data, request.user)
            
            # Log vendor creation
            try:
                from audit_logs.services.audit_service import AuditService
                AuditService.log_action(
                    action_type='vendor_create',
                    user=request.user,
                    request=request,
                    obj=vendor,
                    description=f"{request.user.get_full_name()} created vendor: {vendor.company_name}"
                )
            except Exception:
                pass  # Don't break vendor creation if logging fails
            
            response_serializer = VendorSerializer(vendor)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        except Exception as e:
            error_message = str(e)
            # Check for unique constraint violation
            if 'unique' in error_message.lower() and 'cyber_risk_vendor_id' in error_message.lower():
                error_message = 'A vendor with this ID already exists. Please try again.'
            return Response(
                {'error': error_message},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def update(self, request, *args, **kwargs):
        """Update a vendor."""
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        
        # Capture old values for change tracking
        old_values = {
            'company_name': instance.company_name,
            'status': instance.status,
            'risk_level': instance.risk_level,
        }
        
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        
        try:
            vendor = VendorService.update_vendor(instance.id, serializer.validated_data)
            
            # Capture new values
            vendor.refresh_from_db()
            new_values = {
                'company_name': vendor.company_name,
                'status': vendor.status,
                'risk_level': vendor.risk_level,
            }
            
            # Determine what changed
            changed_fields = [
                field for field in old_values.keys()
                if old_values[field] != new_values[field]
            ]
            
            # Log vendor update
            try:
                from audit_logs.services.audit_service import AuditService
                changes = {
                    'old': old_values,
                    'new': new_values,
                    'changed_fields': changed_fields
                } if changed_fields else {}
                
                AuditService.log_action(
                    action_type='vendor_update',
                    user=request.user,
                    request=request,
                    obj=vendor,
                    changes=changes,
                    description=f"{request.user.get_full_name()} updated vendor: {vendor.company_name}"
                )
            except Exception:
                pass  # Don't break vendor update if logging fails
            
            response_serializer = VendorSerializer(vendor)
            return Response(response_serializer.data)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def calculate_risk(self, request, pk=None):
        """Calculate vendor risk score."""
        vendor = self.get_object()
        try:
            result = VendorService.calculate_vendor_risk(vendor)
            return Response(result)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['get'])
    def discovered_assets(self, request, pk=None):
        """
        Get aggregated discovered assets from all completed asset_discovery scans for this vendor.
        
        Returns:
            List of unique discovered assets (domains/subdomains)
        """
        vendor = self.get_object()
        
        # Query all completed asset_discovery scans for this vendor
        from security_scans.models import SecurityScan
        
        asset_discovery_scans = SecurityScan.objects.filter(
            vendor=vendor,
            scan_type='asset_discovery',
            status='completed'
        ).exclude(
            scan_metadata__isnull=True
        )
        
        # Aggregate discovered assets from all scans
        all_assets = set()
        for scan in asset_discovery_scans:
            discovered_assets = scan.scan_metadata.get('discovered_assets', [])
            if isinstance(discovered_assets, list):
                all_assets.update(discovered_assets)
        
        # Return sorted unique list
        return Response({
            'vendor_id': vendor.id,
            'vendor_name': vendor.company_name,
            'discovered_assets': sorted(list(all_assets)),
            'asset_count': len(all_assets),
            'scan_count': asset_discovery_scans.count()
        })
    
    def destroy(self, request, *args, **kwargs):
        """Delete a vendor and archive related security scans and questionnaires."""
        vendor = self.get_object()
        
        # Prepare vendor info snapshot for archiving
        vendor_info = {
            'company_name': vendor.company_name,
            'cyber_risk_vendor_id': vendor.cyber_risk_vendor_id,
            'domain_name': vendor.domain_name,
            'company_website': vendor.company_website,
            'contact_person_name': vendor.contact_person_name,
            'contact_person_email': vendor.contact_person_email,
            'project_name': vendor.project_name,
            'projects': vendor.projects if vendor.projects else [],
            'organization_id': vendor.organization.id if vendor.organization else None,
            'organization_name': vendor.organization.name if vendor.organization else None,
        }
        
        # Archive all related security scans BEFORE vendor deletion
        # Set vendor to None to prevent CASCADE delete, then archive
        from security_scans.models import SecurityScan
        
        # Get all scans and update them
        SecurityScan.objects.filter(vendor=vendor).update(
            vendor=None,  # Set to None first to prevent CASCADE delete
            is_archived=True,
            archived_vendor_info=vendor_info,
            archived_at=timezone.now()
        )
        
        # Archive all related questionnaires BEFORE vendor deletion
        from questionnaires.models import Questionnaire
        
        # Get all questionnaires and update them
        Questionnaire.objects.filter(vendor=vendor).update(
            vendor=None,  # Set to None first to prevent CASCADE delete
            is_archived=True,
            archived_vendor_info=vendor_info,
            archived_at=timezone.now()
        )
        
        # Log vendor deletion before deleting
        try:
            from audit_logs.services.audit_service import AuditService
            AuditService.log_action(
                action_type='vendor_delete',
                user=request.user,
                request=request,
                obj=vendor,
                description=f"{request.user.get_full_name()} deleted vendor: {vendor.company_name}"
            )
        except Exception:
            pass  # Don't break vendor deletion if logging fails
        
        # Now delete the vendor (related objects won't be deleted because vendor is already None)
        return super().destroy(request, *args, **kwargs)


class VendorPOCViewSet(viewsets.ModelViewSet):
    """ViewSet for VendorPOC management."""
    queryset = VendorPOC.objects.all()
    serializer_class = VendorPOCSerializer
    permission_classes = [IsAuthenticated, IsSimpleUserOrAbove]
    
    def get_queryset(self):
        """Filter by vendor if provided."""
        import logging
        logger = logging.getLogger('vendors')
        
        queryset = super().get_queryset()
        vendor_id = self.request.query_params.get('vendor_id', None)
        logger.info(f"VendorPOCViewSet.get_queryset called - vendor_id: {vendor_id}, method: {self.request.method}, path: {self.request.path}")
        
        if vendor_id:
            queryset = queryset.filter(vendor_id=vendor_id)
            logger.info(f"Filtered POCs for vendor_id {vendor_id}, found {queryset.count()} POCs")
        else:
            logger.warning("No vendor_id provided in query params")
        
        return queryset
    
    def create(self, request, *args, **kwargs):
        """Create a new POC."""
        import logging
        logger = logging.getLogger('vendors')
        
        logger.info(f"VendorPOCViewSet.create called - data: {request.data}, path: {request.path}")
        
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        vendor_id = request.data.get('vendor_id') or serializer.validated_data.get('vendor_id')
        logger.info(f"Creating POC for vendor_id: {vendor_id}")
        
        if not vendor_id:
            logger.error("vendor_id is required but not provided")
            return Response(
                {'error': 'vendor_id is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            poc = POCService.create_poc(vendor_id, serializer.validated_data)
            logger.info(f"Successfully created POC {poc.id} for vendor {vendor_id}")
            
            # Log POC creation
            try:
                from audit_logs.services.audit_service import AuditService
                AuditService.log_action(
                    action_type='poc_create',
                    user=request.user,
                    request=request,
                    obj=poc,
                    description=f"{request.user.get_full_name()} created POC: {poc.name}"
                )
            except Exception:
                pass  # Don't break POC creation if logging fails
            
            response_serializer = VendorPOCSerializer(poc)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        except Exception as e:
            logger.error(f"Error creating POC: {str(e)}", exc_info=True)
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def update(self, request, *args, **kwargs):
        """Update a POC."""
        import logging
        logger = logging.getLogger('vendors')
        
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        logger.info(f"VendorPOCViewSet.update called - POC ID: {instance.id}, data: {request.data}, path: {request.path}")
        
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        
        try:
            poc = POCService.update_poc(instance.id, serializer.validated_data)
            logger.info(f"Successfully updated POC {poc.id}")
            
            # Log POC update
            try:
                from audit_logs.services.audit_service import AuditService
                AuditService.log_action(
                    action_type='poc_update',
                    user=request.user,
                    request=request,
                    obj=poc,
                    description=f"{request.user.get_full_name()} updated POC: {poc.name}"
                )
            except Exception:
                pass  # Don't break POC update if logging fails
            
            response_serializer = VendorPOCSerializer(poc)
            return Response(response_serializer.data)
        except Exception as e:
            logger.error(f"Error updating POC {instance.id}: {str(e)}", exc_info=True)
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    def destroy(self, request, *args, **kwargs):
        """Delete a POC."""
        import logging
        logger = logging.getLogger('vendors')
        
        instance = self.get_object()
        poc_id = instance.id
        vendor_id = instance.vendor_id
        logger.info(f"VendorPOCViewSet.destroy called - POC ID: {poc_id}, vendor_id: {vendor_id}, path: {request.path}")
        
        try:
            poc_name = instance.name  # Store name before deletion
            
            # Log POC deletion
            try:
                from audit_logs.services.audit_service import AuditService
                AuditService.log_action(
                    action_type='poc_delete',
                    user=request.user,
                    request=request,
                    obj=instance,
                    description=f"{request.user.get_full_name()} deleted POC: {poc_name}"
                )
            except Exception:
                pass  # Don't break POC deletion if logging fails
            
            instance.delete()
            logger.info(f"Successfully deleted POC {poc_id} for vendor {vendor_id}")
            return Response(status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            logger.error(f"Error deleting POC {poc_id}: {str(e)}", exc_info=True)
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class VendorFieldSettingsViewSet(viewsets.ModelViewSet):
    """ViewSet for Vendor Field Settings management."""
    serializer_class = VendorFieldSettingsSerializer
    permission_classes = [IsAuthenticated, IsOrganizationAdmin]
    
    def get_queryset(self):
        """Filter by organization if not super admin."""
        queryset = VendorFieldSettings.objects.all()
        if self.request.user.role != 'super_admin':
            queryset = queryset.filter(organization=self.request.user.organization)
        return queryset
    
    def _get_organization(self):
        """Helper method to get organization for current user."""
        if self.request.user.role == 'super_admin':
            # Super admin can specify organization_id in query params
            org_id = self.request.query_params.get('organization_id')
            if org_id:
                from organizations.models import Organization
                try:
                    return Organization.objects.get(id=org_id)
                except Organization.DoesNotExist:
                    from rest_framework.exceptions import NotFound
                    raise NotFound('Organization not found.')
            else:
                # Default to first organization
                from organizations.models import Organization
                organization = Organization.objects.first()
                if not organization:
                    from rest_framework.exceptions import ValidationError
                    raise ValidationError('No organization found.')
                return organization
        else:
            organization = self.request.user.organization
            if not organization:
                from rest_framework.exceptions import ValidationError
                raise ValidationError('User must be associated with an organization.')
            return organization
    
    def get_object(self):
        """Get or create settings for the organization."""
        organization = self._get_organization()
        
        # Get or create settings
        settings, created = VendorFieldSettings.objects.get_or_create(
            organization=organization
        )
        return settings
    
    def list(self, request, *args, **kwargs):
        """Get settings for current user's organization."""
        try:
            organization = self._get_organization()
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get or create settings
        settings, created = VendorFieldSettings.objects.get_or_create(
            organization=organization
        )
        serializer = self.get_serializer(settings)
        return Response(serializer.data)
    
    def retrieve(self, request, *args, **kwargs):
        """Get settings for current user's organization."""
        settings = self.get_object()
        serializer = self.get_serializer(settings)
        return Response(serializer.data)
    
    def update(self, request, *args, **kwargs):
        """Update settings for current user's organization."""
        try:
            organization = self._get_organization()
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get or create settings
        settings, created = VendorFieldSettings.objects.get_or_create(
            organization=organization
        )
        serializer = self.get_serializer(settings, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
    
    def partial_update(self, request, *args, **kwargs):
        """Partial update settings for current user's organization."""
        return self.update(request, *args, **kwargs)
    
    @action(detail=False, methods=['get', 'put', 'patch'], url_path='current')
    def current(self, request):
        """Get or update current user's organization settings without requiring pk."""
        try:
            organization = self._get_organization()
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get or create settings
        settings, created = VendorFieldSettings.objects.get_or_create(
            organization=organization
        )
        
        if request.method == 'GET':
            serializer = self.get_serializer(settings)
            return Response(serializer.data)
        else:
            # PUT or PATCH
            serializer = self.get_serializer(settings, data=request.data, partial=request.method == 'PATCH')
            if not serializer.is_valid():
                return Response(
                    serializer.errors,
                    status=status.HTTP_400_BAD_REQUEST
                )
            serializer.save()
            return Response(serializer.data)


class VendorFieldRequirementsView(APIView):
    """API view to get field requirements for vendor form."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Get field requirements for current user's organization."""
        organization = request.user.organization
        
        if not organization:
            return Response(
                {'error': 'User must be associated with an organization.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get or create settings
        try:
            settings = VendorFieldSettings.objects.get(organization=organization)
        except VendorFieldSettings.DoesNotExist:
            # Create default settings
            settings = VendorFieldSettings.objects.create(organization=organization)
        
        return Response({
            'field_requirements': settings.field_requirements
        })


class VendorProjectNamesView(APIView):
    """API view to get unique project names from vendors."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Get unique project names for current user's organization or specific vendor."""
        queryset = Vendor.objects.all()
        
        # Filter by organization if not super admin
        if request.user.role != 'super_admin':
            if not request.user.organization:
                return Response(
                    {'error': 'User must be associated with an organization.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            queryset = queryset.filter(organization=request.user.organization)
        
        # Filter by vendor_id if provided
        vendor_id = request.query_params.get('vendor_id', None)
        if vendor_id:
            try:
                queryset = queryset.filter(id=vendor_id)
            except ValueError:
                return Response(
                    {'error': 'Invalid vendor_id.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        # Get unique project names (strings) for backward compat
        project_names_from_field = queryset.values_list('project_name', flat=True).distinct()
        project_names_from_field = [name for name in project_names_from_field if name and name.strip()]
        project_names_from_json = set()
        vendors_with_projects = queryset.exclude(projects__isnull=True).exclude(projects=[])
        for vendor in vendors_with_projects:
            if vendor.projects and isinstance(vendor.projects, list):
                for project in vendor.projects:
                    if project and isinstance(project, str) and project.strip():
                        project_names_from_json.add(project.strip())
        all_project_names = set(project_names_from_field) | project_names_from_json
        project_names = sorted(list(all_project_names))
        
        # Get Project objects (id, name): org-wide or filtered by vendor_id
        from assessments.models import Project
        org = request.user.organization if request.user.role != 'super_admin' else None
        if org:
            projects_qs = Project.objects.filter(organization=org).order_by('name')
            if vendor_id:
                projects_qs = projects_qs.filter(vendors__id=vendor_id).distinct()
            projects_list = [{'id': p.id, 'name': p.name} for p in projects_qs]
        else:
            projects_list = []
        
        return Response({
            'project_names': project_names,
            'projects': projects_list
        })


class ArchivedDataView(APIView):
    """API view to get archived security scans and questionnaires."""
    permission_classes = [IsAuthenticated, IsOrganizationAdmin]
    
    def get(self, request):
        """Get archived security scans and questionnaires for current user's organization."""
        from security_scans.models import SecurityScan
        from security_scans.serializers import SecurityScanSerializer
        from questionnaires.models import Questionnaire
        from questionnaires.serializers import QuestionnaireSerializer
        
        # Filter by organization if not super admin
        organization = None
        if request.user.role != 'super_admin':
            if not request.user.organization:
                return Response(
                    {'error': 'User must be associated with an organization.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            organization = request.user.organization
        
        # Get archived security scans (vendor is NULL for archived items)
        archived_scans_queryset = SecurityScan.objects.filter(is_archived=True, vendor__isnull=True)
        if organization:
            # Filter by organization from archived_vendor_info JSONField
            # Use JSONField lookup: archived_vendor_info__organization_id
            # Try both int and string formats to handle different storage formats
            # Also handle None values in archived_vendor_info
            archived_scans_queryset = archived_scans_queryset.filter(
                Q(archived_vendor_info__organization_id=organization.id) |
                Q(archived_vendor_info__organization_id=str(organization.id))
            ).exclude(archived_vendor_info__isnull=True)
        
        archived_scans = archived_scans_queryset.distinct().order_by('-archived_at', '-created_at')
        archived_scans_serializer = SecurityScanSerializer(archived_scans, many=True)
        
        # Get archived questionnaires (vendor is NULL for archived items)
        archived_questionnaires_queryset = Questionnaire.objects.filter(is_archived=True, vendor__isnull=True)
        if organization:
            # Filter by organization from archived_vendor_info JSONField
            # Try both int and string formats to handle different storage formats
            # Also handle None values in archived_vendor_info
            archived_questionnaires_queryset = archived_questionnaires_queryset.filter(
                Q(archived_vendor_info__organization_id=organization.id) |
                Q(archived_vendor_info__organization_id=str(organization.id))
            ).exclude(archived_vendor_info__isnull=True)
        
        archived_questionnaires = archived_questionnaires_queryset.distinct().order_by('-archived_at', '-created_at')
        archived_questionnaires_serializer = QuestionnaireSerializer(archived_questionnaires, many=True)
        
        return Response({
            'archived_scans': archived_scans_serializer.data,
            'archived_questionnaires': archived_questionnaires_serializer.data,
            'total_scans': archived_scans.count(),
            'total_questionnaires': archived_questionnaires.count()
        })

