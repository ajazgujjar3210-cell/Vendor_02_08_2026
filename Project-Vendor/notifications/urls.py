"""
URL routing for notifications app.
"""
from django.urls import path
from . import views

urlpatterns = [
    path('templates/', views.EmailTemplateListCreateView.as_view(), name='email-template-list'),
    path('templates/<int:pk>/', views.EmailTemplateDetailView.as_view(), name='email-template-detail'),
    path('logs/', views.EmailLogListView.as_view(), name='email-log-list'),
]

