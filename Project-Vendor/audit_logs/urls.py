"""
URL configuration for audit logs.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from audit_logs.views import AuditLogViewSet

router = DefaultRouter()
router.register(r'audit-logs', AuditLogViewSet, basename='audit-log')

urlpatterns = [
    path('api/', include(router.urls)),
]


