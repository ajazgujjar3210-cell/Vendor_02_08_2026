"""
Views for audit logs.
"""
from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from django.db.models import Count, Q
from datetime import timedelta
import csv
from django.http import HttpResponse

from core.permissions import IsOrganizationAdmin, IsSuperAdmin
from audit_logs.models import AuditLog
from audit_logs.serializers import AuditLogSerializer


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing audit logs.
    
    Access Control:
    - Super Admin: Can see all logs from all organizations
    - Organization Admin: Can see logs from their organization only (includes all users in their org)
    - Simple Users/View Only: Cannot access logs
    """
    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated]
    
    def check_permissions(self, request):
        """Explicit permission check - only admins can access."""
        super().check_permissions(request)
        user = request.user
        if user.role not in ['super_admin', 'organization_admin']:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only organization admins and super admins can view audit logs.")
    
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['action_description', 'user__username', 'user__email', 'user__first_name', 'user__last_name']
    ordering_fields = ['timestamp']
    ordering = ['-timestamp']
    
    def get_queryset(self):
        """
        Filter logs based on user role.
        
        - Super Admin: Can see all logs (optionally filtered by organization_id)
        - Organization Admin: Can only see logs from their organization (includes all users in their org)
        - Simple Users/View Only: Cannot see any logs
        """
        queryset = AuditLog.objects.select_related(
            'user', 'organization', 'content_type'
        ).prefetch_related('user__organization')
        
        user = self.request.user
        
        # Super admin can see all logs
        if user.role == 'super_admin':
            # Optional: Filter by organization_id query param
            org_id = self.request.query_params.get('organization_id')
            if org_id:
                try:
                    queryset = queryset.filter(organization_id=int(org_id))
                except ValueError:
                    pass
        # Organization admin can only see their organization's logs
        # This includes logs from ALL users in their organization (simple_user, view_only, etc.)
        elif user.role == 'organization_admin':
            if user.organization:
                # Filter by organization - this will show logs from all users in this organization
                queryset = queryset.filter(organization=user.organization)
            else:
                queryset = queryset.none()
        # Simple users and view-only users cannot see logs
        else:
            queryset = queryset.none()
        
        # Date range filtering
        days = self.request.query_params.get('days', None)
        if days:
            try:
                days = int(days)
                if days > 0:
                    date_from = timezone.now() - timedelta(days=days)
                    queryset = queryset.filter(timestamp__gte=date_from)
            except ValueError:
                pass
        
        # Filter by action_type if provided
        action_type = self.request.query_params.get('action_type')
        if action_type:
            queryset = queryset.filter(action_type=action_type)
        
        # Filter by user if provided
        user_id = self.request.query_params.get('user')
        if user_id:
            try:
                queryset = queryset.filter(user_id=int(user_id))
            except ValueError:
                pass
        
        # Filter by organization if provided (for super admin)
        org_id = self.request.query_params.get('organization')
        if org_id:
            try:
                queryset = queryset.filter(organization_id=int(org_id))
            except ValueError:
                pass
        
        return queryset
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get audit log statistics."""
        queryset = self.get_queryset()
        
        # Get date range
        days = int(request.query_params.get('days', 30))
        if days > 0:
            date_from = timezone.now() - timedelta(days=days)
            queryset = queryset.filter(timestamp__gte=date_from)
        
        # Count by action type
        action_counts = {}
        for action_type, label in AuditLog.ACTION_TYPES:
            count = queryset.filter(action_type=action_type).count()
            if count > 0:
                action_counts[action_type] = {
                    'label': label,
                    'count': count
                }
        
        # Count by user
        user_counts = queryset.values(
            'user__username', 
            'user__email',
            'user__first_name',
            'user__last_name'
        ).annotate(
            count=Count('id')
        ).order_by('-count')[:10]
        
        # Calculate today's logs
        today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
        today_logs = queryset.filter(timestamp__gte=today_start).count()
        
        # Calculate this week's logs
        week_start = today_start - timedelta(days=today_start.weekday())
        week_logs = queryset.filter(timestamp__gte=week_start).count()
        
        # Count unique users
        unique_users = queryset.values('user').distinct().count()
        
        return Response({
            'total_logs': queryset.count(),
            'today_logs': today_logs,
            'week_logs': week_logs,
            'unique_users': unique_users,
            'action_type_counts': action_counts,
            'top_users': list(user_counts),
            'date_range_days': days
        })
    
    @action(detail=False, methods=['get'])
    def export(self, request):
        """Export audit logs as CSV."""
        queryset = self.get_queryset()
        
        # Limit export to prevent memory issues
        queryset = queryset[:10000]  # Max 10k records
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="audit-logs-{timezone.now().date()}.csv"'
        
        writer = csv.writer(response)
        writer.writerow([
            'Timestamp', 'User ID', 'User Name', 'User Email', 'Action Type', 
            'Description', 'IP Address', 'Request Method', 'Organization'
        ])
        
        for log in queryset:
            user_id = log.user.id if log.user else ''
            user_name = log.user.get_full_name() if log.user else 'System'
            user_email = log.user.email if log.user else ''
            org_name = log.organization.name if log.organization else ''
            
            writer.writerow([
                log.timestamp.isoformat(),
                user_id,
                user_name,
                user_email,
                log.get_action_type_display(),
                log.action_description,
                log.ip_address or '',
                log.request_method or '',
                org_name
            ])
        
        return response
