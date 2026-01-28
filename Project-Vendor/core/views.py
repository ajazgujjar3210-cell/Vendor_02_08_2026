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
        else:
            vendors_qs = Vendor.objects.filter(organization=request.user.organization).select_related('organization', 'created_by')
            assessments_qs = Assessment.objects.filter(
                vendor__organization=request.user.organization
            ).select_related('vendor', 'questionnaire', 'reviewer')
            questionnaires_qs = Questionnaire.objects.filter(
                is_archived=False,
                vendor__organization=request.user.organization
            ).select_related('vendor', 'vendor__organization')
        
        total_vendors = vendors_qs.count()
        
        # Count pending assessments - exclude completed ones
        # Pending assessments are: submitted, in_review, pending_clarification
        # But NOT completed
        # Also exclude assessments where the questionnaire is already completed
        pending_assessments = assessments_qs.exclude(
            status='completed'
        ).exclude(
            questionnaire__status='completed'
        ).filter(
            status__in=['submitted', 'in_review', 'pending_clarification']
        ).count()
        
        # Count in_progress questionnaires and add to pending assessments
        # Simple: count all in_progress questionnaires
        in_progress_questionnaires = questionnaires_qs.filter(
            status='in_progress',
            vendor__isnull=False
        ).exclude(
            assessment__status='completed'  # Exclude if assessment is already completed
        ).distinct().count()
        
        # Total pending = pending assessments + in_progress questionnaires
        pending_assessments = pending_assessments + in_progress_questionnaires
        
        # Count completed questionnaires for completed assessments
        completed_questionnaires = questionnaires_qs.filter(
            status='completed'
        ).distinct().count()
        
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
        
        # Total completed = completed assessments + completed questionnaires
        completed_assessments = assessments_qs.filter(
            status='completed'
        ).count() + completed_questionnaires
        
        # Total overdue = overdue assessments + expired questionnaires (excluding in_progress)
        overdue_assessments = overdue_assessments_count + total_expired_questionnaires
        
        return {
            'total_vendors': total_vendors,
            'pending_assessments': pending_assessments,
            'completed_assessments': completed_assessments,
            'overdue_assessments': overdue_assessments,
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
