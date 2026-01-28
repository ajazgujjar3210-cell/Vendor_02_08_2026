"""
Views for security_scans app.
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination

from core.permissions import IsSimpleUserOrAbove, IsOrganizationAdmin
from .models import SecurityScan
from .serializers import SecurityScanSerializer
from .services.scan_service import ScanService


class SecurityScanPagination(PageNumberPagination):
    """Custom pagination for SecurityScan - 15 scans per page."""
    page_size = 15
    page_size_query_param = 'page_size'
    max_page_size = 100


class SecurityScanViewSet(viewsets.ModelViewSet):
    """ViewSet for SecurityScan management."""
    queryset = SecurityScan.objects.all()
    serializer_class = SecurityScanSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = SecurityScanPagination
    
    def get_permissions(self):
        """Allow all authenticated users to view, but only admins to delete."""
        if self.action == 'destroy':
            # Only organization admins can delete scans
            return [IsAuthenticated(), IsOrganizationAdmin()]
        else:
            # All authenticated users can view and perform other actions
            return [IsAuthenticated(), IsSimpleUserOrAbove()]
    
    def get_queryset(self):
        """Filter by organization if not super admin, and exclude archived items."""
        queryset = super().get_queryset()
        
        # Exclude archived items from normal views (archived items have vendor=NULL)
        queryset = queryset.exclude(is_archived=True).exclude(vendor__isnull=True)
        
        if self.request.user.role != 'super_admin':
            # For non-archived items, filter by vendor organization
            queryset = queryset.filter(vendor__organization=self.request.user.organization)
        
        # Status filter
        status_filter = self.request.query_params.get('status', None)
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        # Scan type filter
        scan_type_filter = self.request.query_params.get('scan_type', None)
        if scan_type_filter:
            queryset = queryset.filter(scan_type=scan_type_filter)
        
        return queryset
    
    @action(detail=False, methods=['post'])
    def initiate(self, request):
        """Initiate a new security scan."""
        vendor_id = request.data.get('vendor_id')
        scan_type = request.data.get('scan_type', 'standard')
        
        if not vendor_id:
            return Response(
                {'error': 'vendor_id is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Validate vendor belongs to user's organization (if not super admin)
        if request.user.role != 'super_admin':
            try:
                from vendors.models import Vendor
                vendor = Vendor.objects.get(id=vendor_id)
                if vendor.organization != request.user.organization:
                    return Response(
                        {'error': 'You do not have permission to scan this vendor.'},
                        status=status.HTTP_403_FORBIDDEN
                    )
            except Vendor.DoesNotExist:
                return Response(
                    {'error': 'Vendor not found.'},
                    status=status.HTTP_404_NOT_FOUND
                )
        
        try:
            scan = ScanService.initiate_scan(vendor_id, scan_type, request.user)
            serializer = self.get_serializer(scan)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        except Exception as e:
            import logging
            logger = logging.getLogger('security_scans')
            logger.error(f"Error initiating scan: {str(e)}", exc_info=True)
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get scan statistics."""
        # Filter by organization if not super admin, exclude archived (archived items have vendor=NULL)
        queryset = SecurityScan.objects.exclude(is_archived=True).exclude(vendor__isnull=True)
        if request.user.role != 'super_admin':
            queryset = queryset.filter(vendor__organization=request.user.organization)
        
        return Response({
            'total_scans': queryset.count(),
            'completed_scans': queryset.filter(status='completed').count(),
            'running_scans': queryset.filter(status__in=['running', 'queued']).count(),  # Include queued as running
            'failed_scans': queryset.filter(status='failed').count(),
        })
    
    @action(detail=True, methods=['post'])
    def stop(self, request, pk=None):
        """Stop a running scan."""
        scan = self.get_object()
        
        if scan.status not in ['running', 'queued']:
            return Response(
                {'error': 'Only running or queued scans can be stopped.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            scan = ScanService.stop_scan(scan.id)
            serializer = self.get_serializer(scan)
            return Response(serializer.data)
        except Exception as e:
            import logging
            logger = logging.getLogger('security_scans')
            logger.error(f"Error stopping scan: {str(e)}", exc_info=True)
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['get'])
    def download_report(self, request, pk=None):
        """Download PDF report for a completed scan."""
        from django.http import HttpResponse
        from .services.report_service import ReportService
        
        scan = self.get_object()
        
        # Check if scan is completed
        if scan.status != 'completed':
            return Response(
                {'error': 'Report can only be downloaded for completed scans.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Generate PDF report
            pdf_buffer = ReportService.generate_pdf_report(scan.id)
            
            # Create HTTP response with PDF
            response = HttpResponse(pdf_buffer.read(), content_type='application/pdf')
            # Get vendor name from vendor or archived vendor info
            vendor_name = 'Unknown'
            if scan.vendor:
                vendor_name = scan.vendor.company_name
            elif scan.archived_vendor_info:
                vendor_name = scan.archived_vendor_info.get('company_name', 'Unknown')
            filename = f"security_scan_report_{vendor_name}_{scan.id}_{scan.completed_at.strftime('%Y%m%d')}.pdf"
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            
            return response
        except ValueError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            import logging
            logger = logging.getLogger('security_scans')
            logger.error(f"Error generating report: {str(e)}", exc_info=True)
            return Response(
                {'error': 'Failed to generate report. Please try again.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

