"""
Dashboard views for the Vendor Assessment Platform.
"""
import logging
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from django.db.models import Count, Q, Avg, Exists, OuterRef, Subquery
from django.utils import timezone
from django.core.cache import cache
from datetime import timedelta

from vendors.models import Vendor
from assessments.models import Assessment
from security_scans.models import SecurityScan
from questionnaires.models import Questionnaire
from vendors.serializers import VendorSerializer
from core.models import Notification
from core.serializers import NotificationSerializer
from core.cache_utils import get_or_set_cache

logger = logging.getLogger(__name__)


class DashboardStatsView(APIView):
    """Get dashboard statistics."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Return dashboard statistics with caching."""
        # Cache key based on user and organization
        cache_key = f"dashboard_stats:{request.user.id}:{request.user.organization_id if request.user.organization else 'none'}"
        
        # Get from cache or calculate
        stats = get_or_set_cache(cache_key, lambda: self._calculate_stats(request), timeout=300)
        return Response(stats)
    
    def _calculate_stats(self, request):
        """Calculate dashboard statistics."""
        # Filter by organization if user is not super admin
        # OPTIMIZED: Add select_related and prefetch_related to avoid N+1 queries
        if request.user.role == 'super_admin':
            vendors_qs = Vendor.objects.select_related('organization', 'created_by')
            assessments_qs = Assessment.objects.select_related('vendor', 'questionnaire', 'reviewer')
            questionnaires_qs = Questionnaire.objects.filter(is_archived=False).select_related('vendor', 'vendor__organization')
            scans_qs = SecurityScan.objects.all()
        else:
            vendors_qs = Vendor.objects.filter(organization=request.user.organization).select_related('organization', 'created_by')
            assessments_qs = Assessment.objects.filter(
                vendor__organization=request.user.organization
            ).select_related('vendor', 'questionnaire', 'reviewer')
            questionnaires_qs = Questionnaire.objects.filter(
                is_archived=False,
                vendor__organization=request.user.organization
            ).select_related('vendor', 'vendor__organization')
            scans_qs = SecurityScan.objects.filter(
                vendor__organization=request.user.organization
            )
        
        # Count unique vendors by company_name to avoid counting same vendor with different projects
        total_vendors = vendors_qs.values('company_name').distinct().count()
        # Pending = questionnaires jo sent / in_progress / expired hain (in_progress bhi count — Assessment tab hi banta hai jab 100% complete)
        pending_assessments = questionnaires_qs.filter(
            status__in=['sent', 'in_progress', 'expired'],
            vendor__isnull=False
        ).count()
        # Completed = questionnaire page par jo complete dikh rahe hain (Questionnaire status completed)
        completed_assessments = assessments_qs.filter(questionnaire__status='completed').count()
        # Total = Pending + Completed (consistent)
        total_assessments = pending_assessments + completed_assessments
        
        # Calculate completion rate; avoid division by zero
        completion_rate = 0.0
        if total_assessments > 0:
            completion_rate = round((completed_assessments / total_assessments) * 100, 1)
        
        # Count expired questionnaires for overdue assessments
        now = timezone.now()
        # Questionnaires that are explicitly marked as expired
        expired_status_questionnaires = questionnaires_qs.filter(
            status='expired'
        ).distinct().count()
        
        # Questionnaires with deadline passed but not completed, declined, or in_progress
        # Note: in_progress questionnaires are counted in pending, not overdue
        overdue_questionnaires = questionnaires_qs.filter(
            deadline__lt=now,
            status__in=['sent', 'draft']  # Removed 'in_progress' from here
        ).distinct().count()
        
        # Total expired questionnaires = explicitly expired + deadline passed (excluding in_progress)
        total_expired_questionnaires = expired_status_questionnaires + overdue_questionnaires
        
        # Also include assessments that are overdue
        overdue_assessments_count = assessments_qs.filter(
            status__in=['submitted', 'in_review'],
            vendor__assessment_deadline__lt=now
        ).count()
        
        # Total overdue = overdue assessments + expired questionnaires (excluding in_progress)
        overdue_assessments = overdue_assessments_count + total_expired_questionnaires
        
        # Calculate growth percentages (current month vs last month)
        # Get organization creation date to determine if it's a new org
        org_created_at = None
        if request.user.organization:
            org_created_at = request.user.organization.created_at
        elif request.user.role != 'super_admin':
            # For non-super-admin users, try to get org from first vendor
            first_vendor = vendors_qs.first()
            if first_vendor:
                org_created_at = first_vendor.organization.created_at
        
        # Calculate date ranges for current and previous month
        current_month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        # Calculate last month start - handle year boundaries
        if current_month_start.month == 1:
            last_month_start = current_month_start.replace(year=current_month_start.year - 1, month=12, day=1)
        else:
            last_month_start = current_month_start.replace(month=current_month_start.month - 1, day=1)
        
        # Calculate if organization is new (less than 1 month old)
        is_new_org = False
        if org_created_at:
            is_new_org = (now - org_created_at).days < 30
        
        def calculate_growth(current_count, previous_count):
            """Calculate growth percentage."""
            if is_new_org or previous_count == 0:
                # For new organizations or when there's no previous data, return 0
                return 0.0
            if current_count == 0:
                return 0.0
            growth = ((current_count - previous_count) / previous_count) * 100
            return round(growth, 1)
        
        # Calculate current month counts
        # Count unique vendors by company_name for current month
        current_vendors = vendors_qs.filter(created_at__gte=current_month_start).values('company_name').distinct().count()
        current_assessments = assessments_qs.filter(created_at__gte=current_month_start).count()
        current_scans = scans_qs.filter(created_at__gte=current_month_start).count()
        
        # Calculate previous month counts
        # Count unique vendors by company_name for previous month
        previous_vendors = vendors_qs.filter(
            created_at__gte=last_month_start,
            created_at__lt=current_month_start
        ).values('company_name').distinct().count()
        previous_assessments = assessments_qs.filter(
            created_at__gte=last_month_start,
            created_at__lt=current_month_start
        ).count()
        previous_scans = scans_qs.filter(
            created_at__gte=last_month_start,
            created_at__lt=current_month_start
        ).count()
        
        # Calculate growth percentages
        vendors_growth = calculate_growth(current_vendors, previous_vendors)
        assessments_growth = calculate_growth(current_assessments, previous_assessments)
        scans_growth = calculate_growth(current_scans, previous_scans)
        
        return {
            'total_vendors': total_vendors,
            'total_assessments': total_assessments,
            'pending_assessments': pending_assessments,
            'completed_assessments': completed_assessments,
            'overdue_assessments': overdue_assessments,
            'completion_rate': completion_rate,
            'vendors_growth': vendors_growth,
            'assessments_growth': assessments_growth,
            'scans_growth': scans_growth,
        }


class DashboardChartsView(APIView):
    """Get dashboard chart data."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Return chart data with caching."""
        # Cache key based on user and organization
        cache_key = f"dashboard_charts:{request.user.id}:{request.user.organization_id if request.user.organization else 'none'}"
        
        # Get from cache or calculate
        charts = get_or_set_cache(cache_key, lambda: self._calculate_charts(request), timeout=600)
        return Response(charts)
    
    def _calculate_charts(self, request):
        """Calculate dashboard chart data."""
        # Filter by organization if user is not super admin
        # OPTIMIZED: Add select_related to avoid N+1 queries
        if request.user.role == 'super_admin':
            vendors_qs = Vendor.objects.select_related('organization', 'created_by')
            assessments_qs = Assessment.objects.select_related('vendor', 'questionnaire', 'reviewer')
        else:
            vendors_qs = Vendor.objects.filter(organization=request.user.organization).select_related('organization', 'created_by')
            assessments_qs = Assessment.objects.filter(
                vendor__organization=request.user.organization
            ).select_related('vendor', 'questionnaire', 'reviewer')
        
        # Risk distribution
        risk_distribution = vendors_qs.values('risk_level').annotate(
            count=Count('id')
        )
        risk_chart = {
            'labels': ['Low Risk', 'Medium Risk', 'High Risk', 'Critical Risk'],
            'data': [0, 0, 0, 0]
        }
        for item in risk_distribution:
            level = item['risk_level']
            if level == 'low':
                risk_chart['data'][0] = item['count']
            elif level == 'medium':
                risk_chart['data'][1] = item['count']
            elif level == 'high':
                risk_chart['data'][2] = item['count']
            elif level == 'critical':
                risk_chart['data'][3] = item['count']
        
        # Compliance chart based on vendor compliance scores (from questionnaires)
        # OPTIMIZED: Use prefetch_related to avoid N+1 queries
        vendors_qs_optimized = vendors_qs.select_related('organization').prefetch_related(
            'assessments'
        )
        
        # Get all latest assessments in one query using Subquery
        from django.db.models import OuterRef, Subquery
        latest_assessments = Assessment.objects.filter(
            vendor=OuterRef('pk')
        ).order_by('-updated_at', '-created_at')[:1]
        
        vendors_with_scores = vendors_qs_optimized.annotate(
            latest_compliance_score=Subquery(
                latest_assessments.values('compliance_score')[:1]
            ),
            latest_risk_score=Subquery(
                latest_assessments.values('risk_score')[:1]
            )
        )
        
        compliance_chart = {
            'labels': ['Compliant', 'Partially Compliant', 'Non-Compliant'],
            'data': [0, 0, 0]
        }
        
        # Calculate compliance distribution - OPTIMIZED: single query
        compliant_count = 0
        partial_count = 0
        non_compliant_count = 0
        
        for vendor in vendors_with_scores:
            # Use latest assessment score if available, otherwise vendor's score
            if vendor.latest_compliance_score is not None:
                compliance_score = float(vendor.latest_compliance_score)
            elif vendor.compliance_score is not None:
                compliance_score = float(vendor.compliance_score)
            else:
                compliance_score = 0.0
            
            # Categorize based on compliance score
            if compliance_score >= 80:
                compliant_count += 1
            elif compliance_score >= 50:
                partial_count += 1
            else:
                non_compliant_count += 1
        
        compliance_chart['data'] = [compliant_count, partial_count, non_compliant_count]
        
        # Top 10 vendors by compliance score - OPTIMIZED: single query with annotation
        top_vendors_list = []
        for vendor in vendors_with_scores:
            if vendor.latest_compliance_score is not None:
                compliance_score = float(vendor.latest_compliance_score)
            elif vendor.compliance_score is not None:
                compliance_score = float(vendor.compliance_score)
            else:
                compliance_score = 0.0
            
            top_vendors_list.append({
                'company_name': vendor.company_name,
                'compliance_score': compliance_score
            })
        
        # Sort by compliance score (descending) and get top 10
        top_vendors_list.sort(key=lambda x: x['compliance_score'], reverse=True)
        top_vendors_list = top_vendors_list[:10]
        
        top_vendors_chart = {
            'labels': [v['company_name'] for v in top_vendors_list],
            'data': [v['compliance_score'] for v in top_vendors_list]
        }
        
        # Lowest 10 vendors by risk score - OPTIMIZED: single query with annotation
        lowest_vendors_list = []
        for vendor in vendors_with_scores:
            if vendor.latest_risk_score is not None:
                risk_score = float(vendor.latest_risk_score)
            elif vendor.risk_score is not None:
                risk_score = float(vendor.risk_score)
            else:
                risk_score = 0.0
            
            lowest_vendors_list.append({
                'company_name': vendor.company_name,
                'risk_score': risk_score
            })
        
        # Sort by risk score (descending - highest risk first) and get top 10 worst
        lowest_vendors_list.sort(key=lambda x: x['risk_score'], reverse=True)
        lowest_vendors_list = lowest_vendors_list[:10]
        
        lowest_vendors_chart = {
            'labels': [v['company_name'] for v in lowest_vendors_list],
            'data': [v['risk_score'] for v in lowest_vendors_list]
        }
        
        # Security Posture chart based on completed security scans
        if request.user.role == 'super_admin':
            scans_qs = SecurityScan.objects.filter(status='completed')
        else:
            scans_qs = SecurityScan.objects.filter(
                status='completed',
                vendor__organization=request.user.organization
            )
        
        # Categorize scans by risk score
        secure = scans_qs.filter(risk_score__lt=25).count()
        moderate = scans_qs.filter(risk_score__gte=25, risk_score__lt=50).count()
        vulnerable = scans_qs.filter(risk_score__gte=50, risk_score__lt=75).count()
        critical = scans_qs.filter(risk_score__gte=75).count()
        
        security_posture_chart = {
            'labels': ['Secure', 'Moderate', 'Vulnerable', 'Critical'],
            'data': [secure, moderate, vulnerable, critical]
        }
        
        return {
            'risk_chart': risk_chart,
            'compliance_chart': compliance_chart,
            'security_posture_chart': security_posture_chart,
            'top_vendors_chart': top_vendors_chart,
            'lowest_vendors_chart': lowest_vendors_chart,
        }


class RecentVendorsView(APIView):
    """Get recent vendors for dashboard."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Return recent vendors."""
        # Filter by organization if user is not super admin
        if request.user.role == 'super_admin':
            vendors_qs = Vendor.objects.all()
        else:
            vendors_qs = Vendor.objects.filter(organization=request.user.organization)
        
        # Get recent vendors (last 10)
        # OPTIMIZED: Already has select_related, add prefetch_related for POCs
        recent_vendors = vendors_qs.prefetch_related('pocs').order_by('-created_at')[:10]
        
        serializer = VendorSerializer(recent_vendors, many=True)
        return Response(serializer.data)


class RecentApprovedRejectedView(APIView):
    """Get 5 most recent approved and 5 most recent rejected assessments for dashboard."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """Return recent_approved (5) and recent_rejected (5)."""
        if request.user.role == 'super_admin':
            assessments_qs = Assessment.objects.select_related(
                'vendor', 'questionnaire', 'questionnaire__project'
            )
        else:
            assessments_qs = Assessment.objects.filter(
                vendor__organization=request.user.organization
            ).select_related('vendor', 'questionnaire', 'questionnaire__project')

        approved_qs = assessments_qs.filter(
            approval_status__in=['approved', 'approved_with_controls']
        ).order_by('-approved_at', '-reviewed_at')[:5]
        rejected_qs = assessments_qs.filter(
            approval_status='rejected'
        ).order_by('-reviewed_at')[:5]

        def to_item(a):
            project_name = ''
            if a.questionnaire.project:
                project_name = a.questionnaire.project.name
            elif getattr(a.questionnaire, 'project_name', None):
                project_name = a.questionnaire.project_name or ''
            return {
                'id': a.id,
                'vendor_name': a.vendor.company_name,
                'assessment_title': a.questionnaire.title,
                'project_name': project_name,
                'date': (a.approved_at or a.reviewed_at).isoformat() if (a.approved_at or a.reviewed_at) else a.updated_at.isoformat(),
                'approval_status': a.approval_status,
            }

        return Response({
            'recent_approved': [to_item(a) for a in approved_qs],
            'recent_rejected': [to_item(a) for a in rejected_qs],
        })


class NotificationsView(APIView):
    """Get user notifications."""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """Return user notifications."""
        # Get unread count
        unread_count = Notification.objects.filter(
            user=request.user,
            is_read=False
        ).count()
        
        # Get recent notifications (last 20)
        # OPTIMIZED: Add select_related if Notification has foreign keys
        notifications = Notification.objects.filter(
            user=request.user
        ).order_by('-created_at')[:20]
        
        serializer = NotificationSerializer(notifications, many=True)
        
        return Response({
            'unread_count': unread_count,
            'notifications': serializer.data
        })


class MarkNotificationReadView(APIView):
    """Mark notification as read."""
    permission_classes = [IsAuthenticated]
    
    def post(self, request, notification_id):
        """Mark notification as read."""
        try:
            notification = Notification.objects.get(
                id=notification_id,
                user=request.user
            )
            notification.mark_as_read()
            return Response({'success': True})
        except Notification.DoesNotExist:
            return Response(
                {'error': 'Notification not found'},
                status=status.HTTP_404_NOT_FOUND
            )


class MarkAllNotificationsReadView(APIView):
    """Mark all notifications as read."""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        """Mark all user notifications as read."""
        updated = Notification.objects.filter(
            user=request.user,
            is_read=False
        ).update(
            is_read=True,
            read_at=timezone.now()
        )
        
        return Response({
            'success': True,
            'updated_count': updated
        })
