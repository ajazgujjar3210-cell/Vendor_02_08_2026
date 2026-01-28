"""
URL routing for question_templates app.
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import QuestionTemplateViewSet, SetupQuestionViewSet

router = DefaultRouter()
# Register setup-questions first (more specific route must come before generic route)
router.register(r'setup-questions', SetupQuestionViewSet, basename='setup-question')
router.register(r'', QuestionTemplateViewSet, basename='question-template')

urlpatterns = router.urls

