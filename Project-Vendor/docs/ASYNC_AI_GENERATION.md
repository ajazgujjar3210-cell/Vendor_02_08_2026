# Async AI Template Generation

## Overview
AI template generation now runs asynchronously using Celery, allowing users to continue working while generation happens in the background.

## How It Works

### 1. User Flow
1. User fills out AI generation form
2. Clicks "Generate Template"
3. **Immediately redirected** to templates page
4. Generation continues in background
5. **Notification appears** when complete
6. Template is **auto-saved** to database

### 2. Technical Flow

```
User clicks Generate
    ↓
Django API starts Celery task
    ↓
Returns task_id immediately (HTTP 202)
    ↓
Frontend starts polling /api/ai-chatbot/template-status/{task_id}/
    ↓
Celery worker processes generation
    ↓
Frontend receives success notification
    ↓
Template auto-saved
```

## API Endpoints

### POST `/api/ai-chatbot/generate-template/`
**Request:**
```json
{
    "template_name": "ISO 27001 Security Assessment",
    "vendor_id": 1,
    "framework": "iso27001",
    "category": "information_security",
    "domain": "Network Security",
    "control": "AC-1",
    "additional_context": "Optional context"
}
```

**Response (202 Accepted):**
```json
{
    "success": true,
    "task_id": "abc123-def456-...",
    "status": "processing",
    "message": "Template generation started. You will be notified when it completes."
}
```

### GET `/api/ai-chatbot/template-status/{task_id}/`
**Response (200 OK):**
```json
{
    "status": "processing|success|error",
    "template": {...},  // if success
    "error": "...",     // if error
    "template_name": "...",
    "questions_count": 5
}
```

## Frontend Polling

- Polls every 5 seconds
- Maximum 120 attempts (10 minutes)
- Shows notifications for:
  - Task started
  - Generation complete
  - Generation failed
  - Timeout

## Notifications

Notifications appear in top-right corner:
- **Success** (green): Template generated and saved
- **Error** (red): Generation failed
- **Warning** (yellow): Timeout or save failed

## Benefits

✅ **Non-blocking**: User can continue working
✅ **Better UX**: No waiting on page
✅ **Auto-save**: Template saved automatically
✅ **Notifications**: Clear feedback
✅ **Background processing**: Uses Celery workers

## Monitoring

Watch live logs:
```bash
bash scripts/watch_ai_generation_live.sh
```

Check Celery task status:
```bash
celery -A config inspect active
```

