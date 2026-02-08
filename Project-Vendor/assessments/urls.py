"""
URL routing for assessments app.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import AssessmentViewSet, ProjectCreateView

router = DefaultRouter()
router.register(r'', AssessmentViewSet, basename='assessment')

urlpatterns = [
    path('projects/', ProjectCreateView.as_view(), name='project-create'),
    path('', include(router.urls)),
]

