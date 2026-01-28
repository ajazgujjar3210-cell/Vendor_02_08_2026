# Notification System - Quick Start Guide

## Quick Overview

The notification system automatically notifies users about important events:
- ✅ Assessment completed
- ⚠️ Assessment overdue  
- 🔒 Scan completed
- ❌ Scan failed

## Setup (One-Time)

```bash
# Run migrations
python manage.py makemigrations core
python manage.py migrate
```

## How It Works

### Automatic Notifications

Notifications are created automatically when:

1. **Assessment Completed**: When you approve or reject an assessment
   - Location: `assessments/services/assessment_service.py`
   - Methods: `approve_assessment()`, `reject_assessment()`

2. **Scan Completed**: When a security scan finishes successfully
   - Location: `security_scans/services/scan_service.py`
   - Method: `complete_scan()`

3. **Scan Failed**: When a security scan fails
   - Location: `security_scans/services/scan_service.py`
   - Method: `fail_scan()`

### User Interface

- **Bell Icon**: Top right corner of dashboard
- **Badge**: Shows unread count (red dot with number)
- **Dropdown**: Click bell to see notifications
- **Auto-refresh**: Updates every 30 seconds

## API Endpoints

### Get Notifications
```
GET /api/dashboard/notifications/
Authorization: Bearer <token>
```

### Mark as Read
```
POST /api/dashboard/notifications/<id>/read/
Authorization: Bearer <token>
```

### Mark All Read
```
POST /api/dashboard/notifications/read-all/
Authorization: Bearer <token>
```

## Creating Custom Notifications

```python
from core.services.notification_service import NotificationService

NotificationService.create_notification(
    user=user_instance,
    notification_type='assessment_completed',
    title='Custom Title',
    message='Custom message here',
    priority='high',
    content_object=related_object  # Optional
)
```

## Notification Types

| Type | Priority | When |
|------|----------|------|
| `assessment_completed` | Medium | Assessment approved/rejected |
| `assessment_overdue` | Urgent | Assessment deadline passed |
| `scan_completed` | High/Medium | Scan finished successfully |
| `scan_failed` | High | Scan failed |

## Files Structure

```
core/
├── models.py                    # Notification model
├── services/
│   └── notification_service.py  # Notification creation logic
├── views.py                      # API endpoints
├── urls.py                       # URL routing
└── serializers.py                # API serializers

templates/dashboard/
└── base.html                     # UI components

assessments/services/
└── assessment_service.py         # Assessment notifications

security_scans/services/
└── scan_service.py               # Scan notifications
```

## Testing

1. **Test Assessment Notification**:
   - Approve or reject an assessment
   - Check notification dropdown

2. **Test Scan Notification**:
   - Complete a security scan
   - Check notification dropdown

3. **Test Failed Scan**:
   - Trigger a scan failure
   - Check notification dropdown

## Troubleshooting

**Notifications not showing?**
- Check migrations: `python manage.py showmigrations core`
- Check API: Open browser console, check Network tab
- Check user organization: Notifications only show for organization members

**Badge not updating?**
- Check auto-refresh: Should update every 30 seconds
- Check browser console for errors
- Verify API endpoint is accessible

## Full Documentation

For detailed documentation, see: [NOTIFICATIONS.md](./NOTIFICATIONS.md)

