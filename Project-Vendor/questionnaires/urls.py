"""
URL routing for questionnaires app.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import QuestionnaireViewSet, VendorQuestionnaireDetailView, VendorQuestionnaireTemplateView, VendorResponseView, VendorDeclineConsentView, VendorMarkOpenedView, ResponseFileDownloadView

# Custom routes must come BEFORE the router to avoid conflicts
urlpatterns = [
    # Public vendor questionnaire access (HTML template)
    path('vendor/<str:token>/', VendorQuestionnaireTemplateView.as_view(), name='vendor-questionnaire'),
    # API endpoint for vendor questionnaire data (JSON)
    path('vendor/<str:token>/api/', VendorQuestionnaireDetailView.as_view(), name='vendor-questionnaire-api'),
    # Public endpoint for submitting responses
    path('<int:questionnaire_id>/questions/<int:question_id>/response/', VendorResponseView.as_view(), name='vendor-response'),
    # Public endpoint for declining consent
    path('vendor/<str:token>/decline-consent/', VendorDeclineConsentView.as_view(), name='vendor-decline-consent'),
    # Public endpoint for marking questionnaire as opened
    path('vendor/<str:token>/mark-opened/', VendorMarkOpenedView.as_view(), name='vendor-mark-opened'),
    # File download endpoints
    # Vendor access (with token)
    path('vendor/<str:token>/responses/<int:response_id>/files/<int:file_id>/download/', 
         ResponseFileDownloadView.as_view(), 
         name='vendor-response-file-download'),
    # Admin access (authenticated)
    path('<int:questionnaire_id>/responses/<int:response_id>/files/<int:file_id>/download/', 
         ResponseFileDownloadView.as_view(), 
         name='response-file-download'),
]

# Router routes (must come after custom routes)
router = DefaultRouter()
router.register(r'', QuestionnaireViewSet, basename='questionnaire')
urlpatterns += router.urls

