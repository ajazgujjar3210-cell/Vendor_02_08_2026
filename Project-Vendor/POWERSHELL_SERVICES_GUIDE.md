# PowerShell Services Guide

This guide explains how to start and stop all Vendor Assessment services on Windows using PowerShell.

## Prerequisites

1. **Python Virtual Environment**: Make sure you have created and activated your virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **Docker** (Optional but recommended): For Redis and ZAP services
   - Install Docker Desktop for Windows
   - Make sure Docker is running

3. **PowerShell Execution Policy**: You may need to allow script execution:
   ```powershell
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
   ```

## Starting All Services

### Quick Start

```powershell
cd A:\Vendor-Assessment\Project-Vendor
.\start_services.ps1
```

This will:
1. ✅ Start Redis (via Docker)
2. ✅ Start ZAP security scanner (via Docker, optional)
3. ✅ Start Gunicorn (Django web server)
4. ✅ Start Celery worker (background tasks)
5. ✅ Start Celery beat (scheduled tasks)

### Options

**Skip Docker services** (if Redis is already running):
```powershell
.\start_services.ps1 -SkipDocker
```

**Skip ZAP** (only start Redis):
```powershell
.\start_services.ps1 -SkipZAP
```

**Skip both Docker and ZAP**:
```powershell
.\start_services.ps1 -SkipDocker -SkipZAP
```

## Stopping All Services

```powershell
.\stop_services.ps1
```

To also stop Docker services:
```powershell
.\stop_services.ps1 -StopDocker
```

## Manual Service Management

### Start Services Individually

**1. Start Redis (Docker)**
```powershell
docker compose up -d redis
```

**2. Start Gunicorn**
```powershell
.\venv\Scripts\Activate.ps1
gunicorn -c config\gunicorn.conf.windows.py config.wsgi:application
```

Or in a separate window:
```powershell
Start-Job -ScriptBlock {
    cd A:\Vendor-Assessment\Project-Vendor
    .\venv\Scripts\python.exe -m gunicorn --workers 4 --bind 0.0.0.0:8000 --timeout 120 --access-logfile "logs\gunicorn-access.log" --error-logfile "logs\gunicorn-error.log" config.wsgi:application
}
```

**3. Start Celery Worker**
```powershell
Start-Job -ScriptBlock {
    cd A:\Vendor-Assessment\Project-Vendor
    .\venv\Scripts\python.exe -m celery -A config worker --loglevel=info --logfile="logs\celery-worker.log" -Q default,scans,notifications,questionnaires --concurrency=5
}
```

**4. Start Celery Beat**
```powershell
Start-Job -ScriptBlock {
    cd A:\Vendor-Assessment\Project-Vendor
    .\venv\Scripts\python.exe -m celery -A config beat --loglevel=info --logfile="logs\celery-beat.log"
}
```

### Stop Services Individually

**Stop Gunicorn:**
```powershell
Stop-Process -Name gunicorn -Force
```

**Stop Celery:**
```powershell
Stop-Process -Name celery -Force
```

**Stop Docker services:**
```powershell
docker compose down
```

## Monitoring Services

### Check Service Status

```powershell
# Check if processes are running
Get-Process -Name gunicorn -ErrorAction SilentlyContinue
Get-Process -Name celery -ErrorAction SilentlyContinue

# Check Docker containers
docker ps

# Check Redis
docker exec vendor_assessment_redis redis-cli ping
```

### View Logs

**Gunicorn logs:**
```powershell
Get-Content logs\gunicorn-error.log -Wait -Tail 50
```

**Celery worker logs:**
```powershell
Get-Content logs\celery-worker.log -Wait -Tail 50
```

**Celery beat logs:**
```powershell
Get-Content logs\celery-beat.log -Wait -Tail 50
```

### Health Check

```powershell
Invoke-WebRequest -Uri "http://localhost:8000/health/" -UseBasicParsing
```

## Troubleshooting

### Virtual Environment Not Found

If you get an error about the virtual environment:
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Redis Connection Failed

1. Make sure Docker is running
2. Start Redis manually:
   ```powershell
   docker compose up -d redis
   ```
3. Wait a few seconds, then verify:
   ```powershell
   docker exec vendor_assessment_redis redis-cli ping
   ```

### Gunicorn Not Starting

1. Check the error log:
   ```powershell
   Get-Content logs\gunicorn-error.log -Tail 50
   ```
2. Make sure the virtual environment is activated
3. Try running Gunicorn manually to see the error:
   ```powershell
   .\venv\Scripts\python.exe -m gunicorn --bind 0.0.0.0:8000 config.wsgi:application
   ```

### Celery Not Starting

1. Check if Redis is running and accessible
2. Check the Celery log:
   ```powershell
   Get-Content logs\celery-worker.log -Tail 50
   ```
3. Try running Celery manually:
   ```powershell
   .\venv\Scripts\python.exe -m celery -A config worker --loglevel=info
   ```

### Port Already in Use

If port 8000 is already in use:
```powershell
# Find what's using the port
netstat -ano | findstr :8000

# Kill the process (replace PID with actual process ID)
Stop-Process -Id <PID> -Force
```

## Service URLs

- **Django Application**: http://localhost:8000
- **ZAP API**: http://localhost:8080
- **Redis**: localhost:6379

## Background Jobs

When services are started using `Start-Job`, you can manage them:

**List all jobs:**
```powershell
Get-Job
```

**View job output:**
```powershell
Receive-Job -Id <JobId>
```

**Stop a job:**
```powershell
Stop-Job -Id <JobId>
Remove-Job -Id <JobId>
```

## Next Steps

After starting all services:
1. Open your browser and navigate to http://localhost:8000
2. Log in with your credentials
3. Start using the Vendor Assessment platform!

For more information, see the main [README.md](README.md).

