"""
URL configuration for AI Chatbot app.
"""
from django.urls import path
from . import views

app_name = 'ai_chatbot'

urlpatterns = [
    path('generate-template/', views.AITemplateGeneratorView.as_view(), name='generate-template'),
    path('template-status/<str:task_id>/', views.AITemplateStatusView.as_view(), name='template-status'),
    path('save-template/', views.AITemplateSaveView.as_view(), name='save-template'),
]

