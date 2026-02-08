"""
URL configuration for Vendor Assessment Platform project.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView, RedirectView
from django.contrib.staticfiles.storage import staticfiles_storage
from django.views.decorators.cache import cache_control
from django.http import HttpResponse, JsonResponse
from django.db import connection
from django.core.cache import cache
import os
import time


def health_check(request):
    """
    Health check endpoint for load balancers and monitoring systems.
    Returns status of database and cache connections.
    """
    health_status = {
        'status': 'healthy',
        'timestamp': time.time(),
        'checks': {}
    }
    
    # Check database
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        health_status['checks']['database'] = 'ok'
    except Exception as e:
        health_status['checks']['database'] = f'error: {str(e)}'
        health_status['status'] = 'unhealthy'
    
    # Check Redis cache
    try:
        cache.set('health_check', 'ok', 10)
        if cache.get('health_check') == 'ok':
            health_status['checks']['cache'] = 'ok'
        else:
            health_status['checks']['cache'] = 'error: cache read failed'
            health_status['status'] = 'degraded'
    except Exception as e:
        health_status['checks']['cache'] = f'error: {str(e)}'
        health_status['status'] = 'degraded'
    
    status_code = 200 if health_status['status'] == 'healthy' else 503
    return JsonResponse(health_status, status=status_code)


def ready_check(request):
    """
    Readiness check - returns OK if the application is ready to receive traffic.
    Lighter check than health_check, just verifies the app is running.
    """
    return HttpResponse('OK', content_type='text/plain', status=200)


@cache_control(max_age=86400)  # Cache for 1 day
def favicon_view(request):
    """Serve favicon directly"""
    favicon_path = os.path.join(settings.STATIC_ROOT, 'images', 'favicon.ico')
    if os.path.exists(favicon_path):
        with open(favicon_path, 'rb') as f:
            response = HttpResponse(f.read(), content_type='image/x-icon')
            response['Cache-Control'] = 'public, max-age=86400'
            return response
    return HttpResponse(status=404)

urlpatterns = [
    path('', RedirectView.as_view(url='/login/', permanent=False), name='home'),
    # Health check endpoints for monitoring and load balancers
    path('health/', health_check, name='health-check'),
    path('ready/', ready_check, name='ready-check'),
    # Favicon route - serve directly instead of redirect
    path('favicon.ico', favicon_view, name='favicon'),
    path('admin/', admin.site.urls),
    path('login/', TemplateView.as_view(template_name='login.html'), name='login'),
    path('signup/', TemplateView.as_view(template_name='signup.html'), name='signup'),
    path('reset-password/', TemplateView.as_view(template_name='reset_password.html'), name='reset-password'),
    path('super-admin/', TemplateView.as_view(template_name='super_admin/dashboard.html'), name='super-admin-dashboard'),
    path('super-admin/organizations/', TemplateView.as_view(template_name='super_admin/organizations.html'), name='super-admin-organizations'),
    path('super-admin/users/', TemplateView.as_view(template_name='super_admin/users.html'), name='super-admin-users'),
    path('super-admin/analytics/', TemplateView.as_view(template_name='super_admin/analytics.html'), name='super-admin-analytics'),
    path('super-admin/question-banks/', TemplateView.as_view(template_name='super_admin/question_banks.html'), name='super-admin-question-banks'),
    path('super-admin/audit-logs/', TemplateView.as_view(template_name='super_admin/audit_logs.html'), name='super-admin-audit-logs'),
    path('super-admin/settings/', TemplateView.as_view(template_name='super_admin/settings.html'), name='super-admin-settings'),
    path('dashboard/', TemplateView.as_view(template_name='dashboard/home.html'), name='dashboard'),
    path('dashboard/vendors/', TemplateView.as_view(template_name='dashboard/vendors.html'), name='dashboard-vendors'),
    path('dashboard/questionnaires/', TemplateView.as_view(template_name='dashboard/questionnaires.html'), name='dashboard-questionnaires'),
    path('dashboard/questionnaires/<int:questionnaire_id>/', TemplateView.as_view(template_name='dashboard/questionnaire_detail.html'), name='dashboard-questionnaire-detail'),
    path('dashboard/scans/', TemplateView.as_view(template_name='dashboard/scans.html'), name='dashboard-scans'),
    path('dashboard/setup-questionnaire/', TemplateView.as_view(template_name='dashboard/setup_questionnaire.html'), name='dashboard-setup-questionnaire'),
    path('dashboard/templates/', TemplateView.as_view(template_name='dashboard/templates.html'), name='dashboard-templates'),
    path('dashboard/users/', TemplateView.as_view(template_name='dashboard/users.html'), name='dashboard-users'),
    path('dashboard/vendor-settings/', TemplateView.as_view(template_name='dashboard/vendor_settings.html'), name='dashboard-vendor-settings'),
    path('dashboard/settings/', TemplateView.as_view(template_name='dashboard/vendor_settings.html'), name='dashboard-settings'),
    path('dashboard/audit-logs/', TemplateView.as_view(template_name='dashboard/audit_logs.html'), name='dashboard-audit-logs'),
    path('api/auth/', include('users.urls')),
    path('api/organizations/', include('organizations.urls')),
    path('api/vendors/', include('vendors.urls')),
    path('api/question-templates/', include('question_templates.urls')),
    path('api/questionnaires/', include('questionnaires.urls')),
    path('api/assessments/', include('assessments.urls')),
    path('api/security/scans/', include('security_scans.urls')),
    path('api/dashboard/', include('core.urls')),
    path('api/notifications/', include('notifications.urls')),
    path('api/ai-chatbot/', include('ai_chatbot.urls')),
    path('', include('audit_logs.urls')),
]

# Serve media and static files in development
if settings.DEBUG:
    from django.contrib.staticfiles.urls import staticfiles_urlpatterns
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += staticfiles_urlpatterns()

