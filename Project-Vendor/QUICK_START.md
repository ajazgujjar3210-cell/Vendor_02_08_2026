# Quick Start Guide - Vendor Assessment Services

## 🚀 Automatic Startup (Recommended)

After running `.\setup_auto_start.ps1`, you can start all services with a simple command:

```powershell
vs
```

Or use the full command:
```powershell
Start-VendorServices
```

Or the alias:
```powershell
vendor-start
```

## 📋 Available Commands

### Start Services
```powershell
# Quick start (uses native Redis, no Docker)
vs

# With options
vs -SkipDocker              # Skip Docker (use native Redis)
vs -SkipZAP                 # Skip ZAP security scanner
vs -StartCSSWatch           # Start CSS watch for frontend
vs -DisableAutoReload       # Disable auto-reload feature
```

### Manual Start (Alternative)
```powershell
cd a:\Vendor-Assessment\Project-Vendor
.\start_services.ps1 -SkipDocker
```

### Complete Setup and Start
```powershell
cd a:\Vendor-Assessment\Project-Vendor
.\setup_and_run.ps1
```

## 🔄 Enable Auto-Start on Terminal Open

To automatically start services when you open a terminal:

1. Edit your PowerShell profile:
   ```powershell
   notepad $PROFILE
   ```

2. Find the line that says:
   ```powershell
   # Start-VendorServices -SkipDocker
   ```

3. Uncomment it (remove the `#`):
   ```powershell
   Start-VendorServices -SkipDocker
   ```

4. Save and close the file

5. Restart your terminal - services will start automatically!

## 🛑 Stop Services

To stop all services:
```powershell
cd a:\Vendor-Assessment\Project-Vendor
.\stop_services.ps1
```

## 📍 Access the Application

Once services are running:
- **Main Application**: http://localhost:8000
- **Admin Panel**: http://localhost:8000/admin
- **API**: http://localhost:8000/api

## ✅ What Gets Started

When you run `vs` or `Start-VendorServices`, it starts:
1. ✅ Django Development Server (port 8000)
2. ✅ Celery Worker (background tasks)
3. ✅ Celery Beat (task scheduler)
4. ✅ File Watcher (auto-reload on file changes)
5. ✅ Redis (native, no Docker needed)

All services run in separate PowerShell windows so you can monitor them individually.



