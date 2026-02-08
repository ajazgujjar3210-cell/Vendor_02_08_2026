# ✅ Auto-Reload Feature - Complete Setup

## 🎯 Overview

The system now has **automatic reloading** for ALL services when you make ANY changes to your code, configuration files, or environment variables.

---

## 🚀 How It Works

### Automatic Service Reloading

When you run `.\start_services.ps1`, a **File Watcher** automatically starts and monitors your project for changes. When it detects a file change, it automatically restarts the affected services.

### What Gets Reloaded

| File Type | Services Reloaded |
|-----------|-------------------|
| **`.env` files** | ALL services (Django, Celery Worker, Celery Beat) |
| **`settings.py`** | ALL services |
| **`celery.py`** | ALL services |
| **Core Python files** (config/, core/) | ALL services |
| **Other Python files** (`.py`) | Django + Celery Worker |
| **Frontend files** (`.html`, `.js`, `.css`) | Django only |

---

## 📋 Usage

### Start Services with Auto-Reload (Default)

```powershell
cd A:\Vendor-Assessment\Project-Vendor
.\start_services.ps1
```

**Auto-reload is ENABLED by default!** You'll see:
- 5 PowerShell windows (Django, Celery Worker, Celery Beat, File Watcher, Main Script)
- File Watcher monitoring for changes
- Services automatically restart when you save files

### Disable Auto-Reload (if needed)

```powershell
.\start_services.ps1 -DisableAutoReload
```

---

## 🔍 What the File Watcher Monitors

### File Types
- ✅ `.py` - Python files
- ✅ `.env` - Environment files
- ✅ `.html` - Templates
- ✅ `.js` - JavaScript
- ✅ `.css` - Stylesheets
- ✅ `settings.py` - Django settings
- ✅ `celery.py` - Celery configuration
- ✅ `urls.py` - URL routing

### Directories Watched
- `config/` - Django configuration
- `core/` - Core application code
- `users/`, `vendors/`, `questionnaires/`, etc. - App directories
- `templates/` - HTML templates
- `static/` - Static files
- Project root (for `.env` files)

### Excluded Directories
- `venv/` - Virtual environment
- `node_modules/` - Node packages
- `__pycache__/` - Python cache
- `.git/` - Git repository
- `staticfiles/` - Collected static files
- `media/` - Media uploads
- `logs/` - Log files
- `migrations/` - Database migrations

---

## ⚡ How Auto-Reload Works

### Example: Changing a Python File

1. **You save** `users/views.py`
2. **File Watcher detects** the change (within 2 seconds)
3. **Services restart**:
   - Django server restarts (new window opens)
   - Celery Worker restarts (new window opens)
   - Celery Beat continues (no change needed)
4. **You see** in the File Watcher window:
   ```
   [14:30:15] File changed: views.py (Changed)
     → Python file changed - restarting Django and Celery
   [14:30:15] Restarting Django server...
   [14:30:18] Django server restarted
   [14:30:18] Restarting Celery Worker...
   [14:30:20] Celery Worker restarted
   [14:30:20] Reload complete
   ```

### Example: Changing .env File

1. **You save** `.env` or `.env.local`
2. **File Watcher detects** the change
3. **ALL services restart**:
   - Django server restarts
   - Celery Worker restarts
   - Celery Beat restarts
4. **You see**:
   ```
   [14:30:15] File changed: .env (Changed)
     → .env file changed - restarting ALL services
   [14:30:15] Restarting Django server...
   [14:30:18] Django server restarted
   [14:30:18] Restarting Celery Worker...
   [14:30:20] Celery Worker restarted
   [14:30:20] Restarting Celery Beat...
   [14:30:22] Celery Beat restarted
   [14:30:22] Reload complete
   ```

### Example: Changing Frontend File

1. **You save** `templates/dashboard.html` or `static/js/api.js`
2. **File Watcher detects** the change
3. **Only Django restarts** (frontend files don't affect Celery)
4. **You see**:
   ```
   [14:30:15] File changed: dashboard.html (Changed)
     → Frontend file changed - restarting Django
   [14:30:15] Restarting Django server...
   [14:30:18] Django server restarted
   [14:30:18] Reload complete
   ```

---

## 🎯 Features

### ✅ Smart Reloading
- **Intelligent detection**: Only restarts services that need it
- **Debouncing**: Prevents rapid restarts (5-second cooldown)
- **Efficient**: Only monitors relevant files and directories

### ✅ Comprehensive Monitoring
- **All file types**: Python, environment, templates, static files
- **All directories**: Watches all app directories
- **Real-time**: Detects changes within 2 seconds

### ✅ Service Management
- **Automatic restart**: Services restart in new windows
- **Clean shutdown**: Properly stops old processes
- **Status messages**: Clear feedback on what's happening

---

## 📝 Development Workflow

1. **Start Services**: Run `.\start_services.ps1`
2. **Make Changes**: Edit any file in your IDE
3. **Save File**: Press Ctrl+S
4. **Auto-Reload**: Services automatically restart (watch the File Watcher window)
5. **Test**: Your changes are live immediately!

### No Manual Restart Needed!

You **never need to manually restart** services anymore. Just:
- Save your file
- Wait 2-5 seconds
- Services automatically reload
- Your changes are live!

---

## 🔧 Troubleshooting

### File Watcher Not Starting

**Check**: Look for the File Watcher window
```powershell
Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -like "*file_watcher*" }
```

**Solution**: Restart services
```powershell
.\start_services.ps1
```

### Services Not Reloading

**Check**: File Watcher window should show file change detection

**Common Issues**:
1. File not in watched directory
2. File in excluded directory (venv, node_modules, etc.)
3. Cooldown period (wait 5 seconds between changes)

**Solution**: Check the File Watcher window for messages

### Too Many Restarts

**Issue**: Rapid file saves causing multiple restarts

**Solution**: The watcher has a 5-second cooldown to prevent this. Wait a few seconds between saves.

---

## 🎉 Benefits

✅ **No Manual Restart**: Never restart services manually again  
✅ **Instant Updates**: Changes go live within seconds  
✅ **Smart Detection**: Only restarts what needs restarting  
✅ **Environment Changes**: .env changes automatically reload everything  
✅ **Frontend Changes**: Template/JS/CSS changes reload Django instantly  
✅ **Backend Changes**: Python code changes reload Django and Celery  
✅ **Configuration Changes**: Settings changes reload all services  

---

## 📊 Service Windows

When you start services, you'll see:

1. **Django Backend Window**: Server logs, shows reloads
2. **Celery Worker Window**: Task processing
3. **Celery Beat Window**: Scheduled tasks
4. **File Watcher Window**: Shows file change detection and reloads
5. **Main Script Window**: Startup status

---

## 🛑 Stopping Services

### Quick Stop
Close all PowerShell windows (Ctrl+C in each, then close)

### Using Stop Script
```powershell
.\stop_services.ps1
```

This will stop:
- Django server
- Celery Worker
- Celery Beat
- File Watcher

---

## ✅ Verification

After starting, verify:

- [x] File Watcher window is open and showing "Monitoring for changes..."
- [x] Django window shows "Starting development server"
- [x] Celery Worker window shows "celery@hostname ready"
- [x] Celery Beat window shows "beat: Starting..."
- [x] Make a test file change and see services reload

---

**Last Updated**: February 2, 2026  
**Status**: ✅ Auto-Reload Fully Operational  
**Default**: Enabled by default (use `-DisableAutoReload` to disable)




