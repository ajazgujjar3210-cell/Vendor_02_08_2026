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
        import logging
        logger = logging.getLogger('security_scans')
        
        logger.info(f"Scan initiation request received. Data: {request.data}")
        
        vendor_id = request.data.get('vendor_id')
        scan_type = request.data.get('scan_type', 'standard')
        
        logger.info(f"Parsed vendor_id: {vendor_id}, scan_type: {scan_type}")
        
        if not vendor_id:
            logger.warning("Scan initiation failed: vendor_id is required")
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
            logger.info(f"Calling ScanService.initiate_scan with vendor_id={vendor_id}, scan_type={scan_type}")
            scan = ScanService.initiate_scan(vendor_id, scan_type, request.user)
            logger.info(f"Scan created successfully: {scan.id}")
            
            # Log scan initiation
            try:
                from audit_logs.services.audit_service import AuditService
                vendor_name = scan.vendor.company_name if scan.vendor else 'Unknown'
                AuditService.log_action(
                    action_type='scan_initiate',
                    user=request.user,
                    request=request,
                    obj=scan,
                    description=f"{request.user.get_full_name()} initiated {scan_type} scan for vendor: {vendor_name}"
                )
            except Exception as e:
                logger.warning(f"Failed to log audit action: {str(e)}")
            
            serializer = self.get_serializer(scan)
            logger.info(f"Returning scan data for scan {scan.id}")
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        except Exception as e:
            logger.error(f"Error initiating scan: {str(e)}", exc_info=True)
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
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

    @action(detail=True, methods=['get'])
    def download_report_excel(self, request, pk=None):
        """Download Excel report for a completed scan."""
        from django.http import HttpResponse
        from .services.report_service import ReportService

        scan = self.get_object()
        if scan.status != 'completed':
            return Response(
                {'error': 'Report can only be downloaded for completed scans.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        try:
            excel_buffer = ReportService.generate_excel_report(scan.id)
            vendor_name = 'Unknown'
            if scan.vendor:
                vendor_name = scan.vendor.company_name
            elif scan.archived_vendor_info:
                vendor_name = scan.archived_vendor_info.get('company_name', 'Unknown')
            filename = f"security_scan_report_{vendor_name}_{scan.id}_{scan.completed_at.strftime('%Y%m%d')}.xlsx"
            response = HttpResponse(excel_buffer.read(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            import logging
            logger = logging.getLogger('security_scans')
            logger.error(f"Error generating scan Excel report: {str(e)}", exc_info=True)
            return Response(
                {'error': 'Failed to generate report. Please try again.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=True, methods=['post'])
    def send_email(self, request, pk=None):
        """Send scan/discovery results email to vendor."""
        from notifications.services.email_service import EmailService
        from django.utils import timezone
        
        scan = self.get_object()
        
        # Check if scan is completed
        if scan.status != 'completed':
            return Response(
                {'error': 'Email can only be sent for completed scans or assessments.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get vendor information
        vendor = scan.vendor
        if not vendor:
            # Try to get from archived vendor info
            if scan.archived_vendor_info:
                vendor_name = scan.archived_vendor_info.get('company_name', 'Unknown Vendor')
                vendor_email = scan.archived_vendor_info.get('contact_person_email', '')
                if not vendor_email:
                    return Response(
                        {'error': 'Vendor email address not found in archived information.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            else:
                return Response(
                    {'error': 'Vendor information not found for this scan.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        else:
            vendor_name = vendor.company_name
            # Get primary POC email, or fall back to contact person email
            primary_poc = vendor.pocs.filter(is_primary=True, is_active=True).first()
            if primary_poc:
                vendor_email = primary_poc.email
            else:
                vendor_email = vendor.contact_person_email
        
        if not vendor_email:
            return Response(
                {'error': 'Vendor email address not found. Please ensure the vendor has a contact email or primary POC.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get target URL
        target_url = ''
        if vendor:
            target_url = vendor.company_website or vendor.domain_name or ''
        elif scan.archived_vendor_info:
            target_url = scan.archived_vendor_info.get('company_website') or scan.archived_vendor_info.get('domain_name', '')
        
        # Get findings (exclude ZAP error findings)
        findings = scan.findings.all().exclude(
            scanner='zap'
        ).exclude(
            title__icontains='ZAP'
        ).exclude(
            title__icontains='Scan Error'
        ).exclude(
            description__icontains='ZAP scan failed'
        )
        
        # Serialize findings
        from .serializers import ScanFindingSerializer
        findings_data = ScanFindingSerializer(findings, many=True).data
        
        # Get discovered assets for asset discovery scans
        discovered_assets = None
        if scan.scan_type == 'asset_discovery' and scan.scan_metadata:
            discovered_assets = scan.scan_metadata.get('discovered_assets', [])
        
        # Format scan date
        scan_date = scan.completed_at.strftime('%B %d, %Y at %I:%M %p') if scan.completed_at else 'N/A'
        
        # Get organization name
        organization_name = None
        if vendor and vendor.organization:
            organization_name = vendor.organization.name
        elif request.user.organization:
            organization_name = request.user.organization.name
        
        # Get contact email (from request user or organization)
        contact_email = None
        if request.user.email:
            contact_email = request.user.email
        
        try:
            # Send email
            email_log = EmailService.send_scan_results_email(
                vendor_email=vendor_email,
                vendor_name=vendor_name,
                scan_type=scan.scan_type,
                target_url=target_url,
                risk_score=float(scan.risk_score or 0),
                findings=findings_data,
                scan_date=scan_date,
                organization_name=organization_name,
                contact_email=contact_email,
                discovered_assets=discovered_assets
            )
            
            # Log action
            try:
                from audit_logs.services.audit_service import AuditService
                AuditService.log_action(
                    action_type='scan_email_sent',
                    user=request.user,
                    request=request,
                    obj=scan,
                    description=f"{request.user.get_full_name()} sent scan results email to {vendor_name}"
                )
            except Exception as e:
                import logging
                logger = logging.getLogger('security_scans')
                logger.warning(f"Failed to log audit action: {str(e)}")
            
            return Response({
                'success': True,
                'message': f'Email sent successfully to {vendor_email}',
                'email_log_id': email_log.id
            })
        except Exception as e:
            import logging
            logger = logging.getLogger('security_scans')
            logger.error(f"Error sending scan results email: {str(e)}", exc_info=True)
            return Response(
                {'error': f'Failed to send email: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

