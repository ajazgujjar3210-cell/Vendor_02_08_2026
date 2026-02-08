# PowerShell script to stop all Vendor Assessment services
# Usage: .\stop_services.ps1

param(
    [switch]$StopDocker
)

# Set error action preference
$ErrorActionPreference = "Continue"

# Get the script directory
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  Vendor Assessment - Stop All Services" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

# Stop Gunicorn
Write-Host "=== Stopping Gunicorn ===" -ForegroundColor Cyan
$gunicornProcesses = Get-Process -Name "gunicorn" -ErrorAction SilentlyContinue
if ($gunicornProcesses) {
    Write-Host "  Found $($gunicornProcesses.Count) Gunicorn process(es)" -ForegroundColor Yellow
    $gunicornProcesses | ForEach-Object {
        Write-Host "    Stopping PID: $($_.Id)" -ForegroundColor Gray
        Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 2
    Write-Host "  ✓ Gunicorn stopped" -ForegroundColor Green
} else {
    Write-Host "  No Gunicorn processes found" -ForegroundColor Gray
}
Write-Host ""

# Stop Celery worker and beat
Write-Host "=== Stopping Celery Services ===" -ForegroundColor Cyan

# Stop Django server processes
$djangoProcesses = Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -like "*manage.py runserver*" }
if ($djangoProcesses) {
    Write-Host "  Stopping Django server processes..." -ForegroundColor Yellow
    $djangoProcesses | ForEach-Object {
        Write-Host "    Stopping PID: $($_.ProcessId)" -ForegroundColor Gray
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 2
    Write-Host "  ✓ Django processes stopped" -ForegroundColor Green
}

# Stop Celery processes
$celeryProcesses = Get-Process -Name "celery" -ErrorAction SilentlyContinue
if ($celeryProcesses) {
    Write-Host "  Found $($celeryProcesses.Count) Celery process(es)" -ForegroundColor Yellow
    $celeryProcesses | ForEach-Object {
        Write-Host "    Stopping PID: $($_.Id)" -ForegroundColor Gray
        Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 2
    Write-Host "  ✓ Celery processes stopped" -ForegroundColor Green
} else {
    Write-Host "  No Celery processes found" -ForegroundColor Gray
}

# Stop File Watcher
$fileWatcherProcesses = Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -like "*file_watcher*" }
if ($fileWatcherProcesses) {
    Write-Host "  Stopping File Watcher..." -ForegroundColor Yellow
    $fileWatcherProcesses | ForEach-Object {
        Write-Host "    Stopping PID: $($_.ProcessId)" -ForegroundColor Gray
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 1
    Write-Host "  ✓ File Watcher stopped" -ForegroundColor Green
}

# Clean up stale PID files
Write-Host "  Cleaning up PID files..." -ForegroundColor Yellow
$pidFiles = @("logs\celery-worker.pid", "logs\celery-beat.pid", "logs\gunicorn.pid")
foreach ($pidFile in $pidFiles) {
    $pidPath = Join-Path $ScriptDir $pidFile
    if (Test-Path $pidPath) {
        Remove-Item $pidPath -Force -ErrorAction SilentlyContinue
        Write-Host "    Removed: $pidFile" -ForegroundColor Gray
    }
}
Write-Host "  ✓ PID files cleaned up" -ForegroundColor Green
Write-Host ""

# Stop PowerShell jobs (Celery workers/beat started as jobs)
Write-Host "=== Stopping Background Jobs ===" -ForegroundColor Cyan
$jobs = Get-Job -ErrorAction SilentlyContinue
if ($jobs) {
    Write-Host "  Found $($jobs.Count) background job(s)" -ForegroundColor Yellow
    $jobs | ForEach-Object {
        Write-Host "    Stopping Job ID: $($_.Id) - $($_.Name)" -ForegroundColor Gray
        Stop-Job -Id $_.Id -ErrorAction SilentlyContinue
        Remove-Job -Id $_.Id -Force -ErrorAction SilentlyContinue
    }
    Write-Host "  ✓ Background jobs stopped" -ForegroundColor Green
} else {
    Write-Host "  No background jobs found" -ForegroundColor Gray
}
Write-Host ""

# Stop Docker services if requested
if ($StopDocker) {
    Write-Host "=== Stopping Docker Services ===" -ForegroundColor Cyan
    if (Test-Path "docker-compose.yml") {
        try {
            docker compose down
            if ($LASTEXITCODE -eq 0) {
                Write-Host "  ✓ Docker services stopped" -ForegroundColor Green
            } else {
                Write-Host "  ⚠ Failed to stop Docker services" -ForegroundColor Yellow
            }
        } catch {
            Write-Host "  ⚠ Docker not available or services not running" -ForegroundColor Yellow
        }
    } else {
        Write-Host "  docker-compose.yml not found" -ForegroundColor Gray
    }
    Write-Host ""
}

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  ✅ All services stopped!" -ForegroundColor Green
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

