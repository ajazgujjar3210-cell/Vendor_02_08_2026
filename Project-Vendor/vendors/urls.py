"""
URL routing for vendors app.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    VendorViewSet, VendorPOCViewSet,
    VendorFieldSettingsViewSet, VendorFieldRequirementsView,
    VendorProjectNamesView, ArchivedDataView
)

router = DefaultRouter()
# Register specific routes first (before catch-all route)
router.register(r'pocs', VendorPOCViewSet, basename='vendor-poc')
router.register(r'settings', VendorFieldSettingsViewSet, basename='vendor-settings')
router.register(r'', VendorViewSet, basename='vendor')  # Catch-all route should be last

urlpatterns = [
    path('field-requirements/', VendorFieldRequirementsView.as_view(), name='vendor-field-requirements'),
    path('project-names/', VendorProjectNamesView.as_view(), name='vendor-project-names'),
    path('archived-data/', ArchivedDataView.as_view(), name='archived-data'),
] + router.urls

