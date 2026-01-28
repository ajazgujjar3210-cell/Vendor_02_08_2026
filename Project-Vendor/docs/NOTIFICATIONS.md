# Notification System Documentation

## Overview

The notification system provides real-time in-app notifications for key events in the Vendor Assessment Platform. Users receive notifications for important events like assessment completions, overdue assessments, scan completions, and scan failures.

## Features

- ✅ **Real-time Notifications**: Automatic notifications for key events
- ✅ **Unread Count Badge**: Visual indicator showing number of unread notifications
- ✅ **Notification Dropdown**: Beautiful dropdown UI with color-coded notifications
- ✅ **Mark as Read**: Individual and bulk mark-as-read functionality
- ✅ **Auto-refresh**: Notifications automatically refresh every 30 seconds
- ✅ **Priority Levels**: Notifications support different priority levels (low, medium, high, urgent)
- ✅ **Generic Relations**: Notifications can link to any related object (Assessment, SecurityScan, etc.)

## Notification Types

### 1. Assessment Completed
- **Trigger**: When an assessment is approved or rejected (status changes to 'completed')
- **Priority**: Medium
- **Message**: Includes vendor name and risk score
- **Icon**: Green check circle

### 2. Assessment Overdue
- **Trigger**: When an assessment passes its deadline
- **Priority**: Urgent
- **Message**: Alerts about overdue assessments requiring immediate attention
- **Icon**: Red exclamation triangle

### 3. Scan Completed
- **Trigger**: When a security scan successfully completes
- **Priority**: High (if critical vulnerabilities found), Medium (otherwise)
- **Message**: Includes vendor name and critical vulnerability count
- **Icon**: Blue shield

### 4. Scan Failed
- **Trigger**: When a security scan fails
- **Priority**: High
- **Message**: Includes vendor name and error details
- **Icon**: Red exclamation triangle

## Database Model

### Notification Model

Located in `core/models.py`:

```python
class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    notification_type = models.CharField(max_length=50, choices=TYPE_CHOICES)
    title = models.CharField(max_length=255)
    message = models.TextField()
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium')
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
```

**Fields:**
- `user`: User who receives the notification
- `notification_type`: Type of notification (assessment_completed, assessment_overdue, scan_completed, scan_failed)
- `title`: Notification title
- `message`: Notification message/description
- `priority`: Priority level (low, medium, high, urgent)
- `is_read`: Whether notification has been read
- `read_at`: Timestamp when notification was read
- `content_object`: Generic foreign key to related object (Assessment, SecurityScan, etc.)
- `created_at`: Notification creation timestamp
- `updated_at`: Last update timestamp

## API Endpoints

### Get Notifications
**Endpoint:** `GET /api/dashboard/notifications/`

**Headers:**
```
Authorization: Bearer <access_token>
```

**Response:**
```json
{
    "unread_count": 5,
    "notifications": [
        {
            "id": 1,
            "notification_type": "assessment_completed",
            "type_display": "Assessment Completed",
            "title": "Assessment Completed",
            "message": "Assessment for ABC Company has been completed. Risk Score: 45.5%",
            "priority": "medium",
            "priority_display": "Medium",
            "is_read": false,
            "read_at": null,
            "created_at": "2025-01-15T10:30:00Z",
            "time_ago": "2 hours ago",
            "object_id": 123
        }
    ]
}
```

### Mark Notification as Read
**Endpoint:** `POST /api/dashboard/notifications/<notification_id>/read/`

**Headers:**
```
Authorization: Bearer <access_token>
Content-Type: application/json
```

**Response:**
```json
{
    "success": true
}
```

### Mark All Notifications as Read
**Endpoint:** `POST /api/dashboard/notifications/read-all/`

**Headers:**
```
Authorization: Bearer <access_token>
Content-Type: application/json
```

**Response:**
```json
{
    "success": true,
    "updated_count": 5
}
```

## Service Layer

### NotificationService

Located in `core/services/notification_service.py`:

#### Methods

##### `create_notification(user, notification_type, title, message, priority='medium', content_object=None)`
Creates a new notification for a user.

**Parameters:**
- `user`: User instance to notify
- `notification_type`: Type of notification
- `title`: Notification title
- `message`: Notification message
- `priority`: Priority level (default: 'medium')
- `content_object`: Related object (optional)

**Returns:** Notification instance

##### `create_assessment_completed_notification(assessment)`
Creates notification when assessment is completed.

**Parameters:**
- `assessment`: Assessment instance

**Behavior:**
- Notifies all active users in the assessment's vendor organization
- Includes vendor name and risk score in message

##### `create_assessment_overdue_notification(assessment)`
Creates notification when assessment becomes overdue.

**Parameters:**
- `assessment`: Assessment instance

**Behavior:**
- Notifies all active users in the assessment's vendor organization
- Sets priority to 'urgent'

##### `create_scan_completed_notification(scan)`
Creates notification when scan is completed.

**Parameters:**
- `scan`: SecurityScan instance

**Behavior:**
- Notifies all active users in the scan's vendor organization
- Priority is 'high' if critical vulnerabilities found, 'medium' otherwise
- Includes critical vulnerability count in message

##### `create_scan_failed_notification(scan, error_message=None)`
Creates notification when scan fails.

**Parameters:**
- `scan`: SecurityScan instance
- `error_message`: Optional error message

**Behavior:**
- Notifies all active users in the scan's vendor organization
- Sets priority to 'high'
- Includes error details in message

## Integration Points

### Assessment Service

**File:** `assessments/services/assessment_service.py`

Notifications are created in:
- `approve_assessment()`: When assessment is approved
- `reject_assessment()`: When assessment is rejected

```python
# After setting status to 'completed'
NotificationService.create_assessment_completed_notification(assessment)
```

### Security Scan Service

**File:** `security_scans/services/scan_service.py`

Notifications are created in:
- `complete_scan()`: When scan completes successfully
- `fail_scan()`: When scan fails

```python
# After scan completion
NotificationService.create_scan_completed_notification(scan)

# After scan failure
NotificationService.create_scan_failed_notification(scan, error_message)
```

### Security Scan Tasks

**File:** `security_scans/tasks.py`

Scan failures in Celery tasks use `ScanService.fail_scan()` which automatically creates notifications.

## Frontend Implementation

### Notification Dropdown

**Location:** `templates/dashboard/base.html`

**Features:**
- Bell icon with unread count badge
- Dropdown with notification list
- Color-coded icons based on notification type
- Click to mark as read
- "Mark all read" button
- Auto-refresh every 30 seconds
- Loading and empty states

### JavaScript Functions

**Location:** `templates/dashboard/base.html` (dashboard function)

#### `loadNotifications()`
Fetches notifications from API and updates UI.

**Called:**
- On page load
- Every 30 seconds (auto-refresh)

#### `markAsRead(notificationId)`
Marks a single notification as read.

**Parameters:**
- `notificationId`: ID of notification to mark as read

#### `markAllAsRead()`
Marks all notifications as read.

## Setup Instructions

### 1. Run Migrations

```bash
python manage.py makemigrations core
python manage.py migrate
```

### 2. Verify Installation

Check that the Notification model is created:
```bash
python manage.py shell
>>> from core.models import Notification
>>> Notification.objects.count()
```

### 3. Test Notifications

1. Complete an assessment - should create notification
2. Complete a scan - should create notification
3. Fail a scan - should create notification
4. Check notification dropdown in dashboard

## Usage Examples

### Creating a Custom Notification

```python
from core.services.notification_service import NotificationService
from users.models import User

# Get user
user = User.objects.get(id=1)

# Create notification
notification = NotificationService.create_notification(
    user=user,
    notification_type='assessment_completed',
    title='Custom Notification',
    message='This is a custom notification message',
    priority='high',
    content_object=some_assessment_instance
)
```

### Querying Notifications

```python
from core.models import Notification

# Get unread notifications for a user
unread = Notification.objects.filter(
    user=user,
    is_read=False
)

# Get notifications by type
completed = Notification.objects.filter(
    notification_type='assessment_completed'
)

# Get urgent notifications
urgent = Notification.objects.filter(
    priority='urgent',
    is_read=False
)
```

### Marking Notifications as Read

```python
# Mark single notification
notification = Notification.objects.get(id=1)
notification.mark_as_read()

# Mark all for a user
Notification.objects.filter(
    user=user,
    is_read=False
).update(
    is_read=True,
    read_at=timezone.now()
)
```

## UI Components

### Notification Bell Icon

- Shows unread count badge (red dot with number)
- Badge shows "9+" if count > 9
- Badge animates (pulse effect)

### Notification Dropdown

**Layout:**
- Header with title and "Mark all read" button
- Scrollable notification list
- Footer with "View all notifications" link

**Notification Item:**
- Color-coded icon (left)
- Title and message (center)
- Unread indicator dot (right)
- Time ago display
- Click to mark as read

**Colors:**
- Green: Assessment completed
- Red: Assessment overdue, Scan failed
- Blue: Scan completed

## Best Practices

1. **Notification Frequency**: Don't create duplicate notifications for the same event
2. **Priority Levels**: Use appropriate priority levels:
   - Urgent: Requires immediate action (overdue assessments)
   - High: Important but not critical (scan failures, critical vulnerabilities)
   - Medium: Standard notifications (completions)
   - Low: Informational only

3. **Message Clarity**: Keep messages concise and actionable
4. **User Targeting**: Only notify relevant users (organization members)
5. **Performance**: Use bulk operations when creating multiple notifications

## Troubleshooting

### Notifications Not Appearing

1. Check that migrations have been run
2. Verify user is in the correct organization
3. Check browser console for API errors
4. Verify authentication token is valid

### Notifications Not Auto-Refreshing

1. Check browser console for JavaScript errors
2. Verify API endpoint is accessible
3. Check network tab for failed requests

### Notification Creation Failing

1. Check database connection
2. Verify user and organization exist
3. Check service logs for errors
4. Verify content_object is valid (if provided)

## Future Enhancements

Potential improvements:
- Email notifications integration
- Push notifications
- Notification preferences/settings
- Notification categories/filters
- Notification history/archiving
- Real-time updates via WebSockets
- Notification templates
- Scheduled notifications

## Related Files

- `core/models.py` - Notification model
- `core/services/notification_service.py` - Notification service
- `core/views.py` - API endpoints
- `core/urls.py` - URL routing
- `core/serializers.py` - API serializers
- `templates/dashboard/base.html` - UI components
- `assessments/services/assessment_service.py` - Assessment integration
- `security_scans/services/scan_service.py` - Scan integration

## Support

For issues or questions:
1. Check this documentation
2. Review code comments
3. Check Django logs
4. Check browser console for frontend issues

