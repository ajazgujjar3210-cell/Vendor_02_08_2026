"""
URL routing for security_scans app.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import SecurityScanViewSet

router = DefaultRouter()
router.register(r'', SecurityScanViewSet, basename='security-scan')

urlpatterns = router.urls

