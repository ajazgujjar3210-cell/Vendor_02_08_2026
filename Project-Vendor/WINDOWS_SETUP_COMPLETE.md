# Windows Development Setup - Complete Guide

## ✅ All Issues Fixed for Windows Development

This document explains all the changes made to make your Linux production system work perfectly on Windows for local development.

---

## 🔧 Changes Made

### 1. **Django Settings (`config/settings.py`)**

#### Redis Connection Fix
- **Problem**: On Linux, Redis in Docker uses hostname `redis`, but on Windows, Docker containers are accessible via `localhost`
- **Solution**: Added platform detection to automatically use `localhost` on Windows, even when using Docker Redis
- **Code**: 
  ```python
  if sys.platform == 'win32':
      REDIS_HOST = 'localhost'  # Windows: Docker containers accessible via localhost
  else:
      REDIS_HOST = 'redis' if USE_DOCKER_REDIS else 'localhost'  # Linux
  ```

#### CORS Configuration for Development
- **Problem**: CORS settings were too restrictive for local development
- **Solution**: In DEBUG mode, automatically allows common localhost origins
- **Allowed Origins in Development**:
  - `http://localhost:8000`
  - `http://127.0.0.1:8000`
  - `http://localhost:3000` (for future frontend dev server)
  - `http://127.0.0.1:3000`

#### Celery Windows Compatibility
- **Already Configured**: Celery automatically uses `solo` pool on Windows (single process)
- **Verified**: Settings correctly detect Windows and use appropriate worker pool

### 2. **Start Services Script (`start_services.ps1`)**

#### Enhanced Service Startup
- **Django Development Server**: 
  - Starts in separate PowerShell window
  - **Auto-reload enabled by default** (Django's `runserver` automatically reloads on file changes)
  - Shows clear status messages
  
- **Celery Worker**:
  - Starts in separate PowerShell window
  - Uses `solo` pool with `concurrency=1` for Windows compatibility
  - Processes background tasks from queues: `default`, `scans`, `notifications`, `questionnaires`
  
- **Celery Beat**:
  - Starts in separate PowerShell window
  - Handles scheduled tasks (questionnaire reminders, reassessment checks)
  
- **Redis**:
  - Starts via Docker Compose
  - Automatically uses `localhost` connection on Windows

#### Pre-Startup Checks
- **Database Migrations**: Automatically runs migrations before starting services
- **Static Files**: Checks and collects static files if needed
- **Service Cleanup**: Stops any existing services before starting new ones

#### Better Error Handling
- Checks if services actually started
- Provides helpful error messages
- Health check endpoint verification

---

## 🚀 How to Use

### Starting All Services

Simply run:
```powershell
cd A:\Vendor-Assessment\Project-Vendor
.\start_services.ps1
```

This will:
1. ✅ Start Redis in Docker
2. ✅ Start Django development server (with auto-reload)
3. ✅ Start Celery worker
4. ✅ Start Celery beat
5. ✅ Verify all services are running

### What You'll See

You'll get **4 separate PowerShell windows**:
1. **Django Backend Window**: Shows server logs, auto-reloads on code changes
2. **Celery Worker Window**: Shows task processing logs
3. **Celery Beat Window**: Shows scheduled task logs
4. **Main Script Window**: Shows startup status and service information

### Auto-Reload Feature

**Django automatically reloads when you:**
- Save any Python file (`.py`)
- Save any template file (`.html`)
- Save any static file (`.js`, `.css`)
- Modify `settings.py` or `urls.py`

**You'll see in the Django window:**
```
Watching for file changes with StatReloader
Performing system checks...
System check identified no issues (0 silenced).
Django version 4.2.7, using settings 'config.settings'
Starting development server at http://0.0.0.0:8000/
Quit the server with CTRL-BREAK.
```

When you save a file, it will automatically reload:
```
Watching for file changes with StatReloader
...
Reloading...
```

### Frontend-Backend Connection

The frontend is **served by Django** (not a separate server):
- **Frontend URL**: `http://localhost:8000`
- **Backend API**: `http://localhost:8000/api`
- **Admin Panel**: `http://localhost:8000/admin`

The frontend JavaScript (`static/js/api.js`) uses relative URLs (`/api`), so it automatically connects to the same server. **No CORS issues** because everything is on the same origin.

---

## 📋 Service URLs

| Service | URL | Description |
|---------|-----|-------------|
| **Frontend** | http://localhost:8000 | Main application |
| **Backend API** | http://localhost:8000/api | REST API endpoints |
| **Admin Panel** | http://localhost:8000/admin | Django admin |
| **Health Check** | http://localhost:8000/health/ | Service health status |

---

## 🔍 Troubleshooting

### Frontend Not Connecting to Backend

**Symptoms**: API calls fail, 404 errors, CORS errors

**Solutions**:
1. ✅ **Check Django is running**: Look for the Django window showing "Starting development server"
2. ✅ **Check URL**: Make sure you're accessing `http://localhost:8000` (not `https://`)
3. ✅ **Check browser console**: Open DevTools (F12) and check for errors
4. ✅ **Verify API endpoint**: Try `http://localhost:8000/api/auth/login/` in browser

### Redis Connection Issues

**Symptoms**: Cache errors, Celery not processing tasks

**Solutions**:
1. ✅ **Check Docker**: `docker ps` should show `vendor_assessment_redis`
2. ✅ **Check Redis connection**: Run `docker exec vendor_assessment_redis redis-cli ping` (should return `PONG`)
3. ✅ **Verify settings**: Redis host is automatically set to `localhost` on Windows

### Celery Not Processing Tasks

**Symptoms**: Tasks stuck in queue, no worker logs

**Solutions**:
1. ✅ **Check Celery window**: Should show "celery@hostname ready"
2. ✅ **Check Redis**: Celery needs Redis to be running
3. ✅ **Verify queues**: Worker should be listening to: `default`, `scans`, `notifications`, `questionnaires`

### Auto-Reload Not Working

**Symptoms**: Changes not reflected after saving files

**Solutions**:
1. ✅ **Check Django window**: Should show "Watching for file changes"
2. ✅ **Save the file**: Make sure you actually save (Ctrl+S)
3. ✅ **Check file location**: Only files in the project directory are watched
4. ✅ **Restart server**: Close Django window and run `.\start_services.ps1` again

---

## 🛑 Stopping Services

### Quick Stop
Close the PowerShell windows (Ctrl+C in each window, then close)

### Using Stop Script
```powershell
.\stop_services.ps1
```

### Manual Stop
```powershell
# Stop Django
Get-Process | Where-Object { $_.CommandLine -like '*manage.py runserver*' } | Stop-Process -Force

# Stop Celery
Stop-Process -Name celery -Force

# Stop Docker
docker compose down
```

---

## 📝 Development Workflow

1. **Start Services**: Run `.\start_services.ps1`
2. **Make Changes**: Edit your code in your IDE
3. **Auto-Reload**: Django automatically reloads (watch the Django window)
4. **Test**: Open `http://localhost:8000` in browser
5. **Monitor**: Watch the service windows for logs and errors
6. **Stop**: Close windows or run `.\stop_services.ps1`

---

## ✅ Verification Checklist

After running `.\start_services.ps1`, verify:

- [ ] Django window shows "Starting development server at http://0.0.0.0:8000/"
- [ ] Celery worker window shows "celery@hostname ready"
- [ ] Celery beat window shows "beat: Starting..."
- [ ] Redis is running: `docker ps` shows `vendor_assessment_redis`
- [ ] Health check works: `http://localhost:8000/health/` returns JSON
- [ ] Frontend loads: `http://localhost:8000` shows login page
- [ ] API works: Browser console shows no CORS errors

---

## 🎯 Key Features

✅ **One Command Start**: `.\start_services.ps1` starts everything  
✅ **Auto-Reload**: Django automatically reloads on code changes  
✅ **Windows Compatible**: All paths and configurations work on Windows  
✅ **Separate Windows**: Each service has its own window for easy monitoring  
✅ **Frontend-Backend Connected**: No CORS issues, everything on same origin  
✅ **Production Ready**: Settings automatically adjust for Windows vs Linux  

---

## 📞 Need Help?

If you encounter issues:
1. Check the service windows for error messages
2. Check `logs/` directory for log files
3. Verify all prerequisites are installed (Python, Docker, Node.js)
4. Make sure virtual environment is activated

---

**Last Updated**: February 2, 2026  
**Status**: ✅ All services working on Windows




