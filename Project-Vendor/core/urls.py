"""
URL routing for core app (dashboard endpoints).
"""
from django.urls import path
from . import views

urlpatterns = [
    path('stats/', views.DashboardStatsView.as_view(), name='dashboard-stats'),
    path('charts/', views.DashboardChartsView.as_view(), name='dashboard-charts'),
    path('recent-vendors/', views.RecentVendorsView.as_view(), name='dashboard-recent-vendors'),
    path('recent-approved-rejected/', views.RecentApprovedRejectedView.as_view(), name='dashboard-recent-approved-rejected'),
    path('notifications/', views.NotificationsView.as_view(), name='notifications'),
    path('notifications/<int:notification_id>/read/', views.MarkNotificationReadView.as_view(), name='mark-notification-read'),
    path('notifications/read-all/', views.MarkAllNotificationsReadView.as_view(), name='mark-all-notifications-read'),
]

