# File Watcher for Auto-Reloading Services
# This script monitors file changes and automatically restarts services

param(
    [string]$ProjectDir = $PSScriptRoot
)

$ErrorActionPreference = "Continue"

# File patterns to watch
$watchExtensions = @(".py", ".env", ".html", ".js", ".css")
$watchFiles = @("settings.py", "celery.py", "urls.py", ".env")

# Directories to watch
$watchDirectories = @(
    "$ProjectDir\config",
    "$ProjectDir\core",
    "$ProjectDir\users",
    "$ProjectDir\vendors",
    "$ProjectDir\questionnaires",
    "$ProjectDir\assessments",
    "$ProjectDir\security_scans",
    "$ProjectDir\notifications",
    "$ProjectDir\templates",
    "$ProjectDir\static",
    "$ProjectDir"
)

# Exclude directories
$excludeDirs = @("venv", "node_modules", "__pycache__", ".git", "staticfiles", "media", "logs", "migrations")

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  File Watcher - Auto-Reload Monitor" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Watching for file changes..." -ForegroundColor Yellow
Write-Host "Monitored: .py, .env, .html, .js, .css, settings.py, celery.py" -ForegroundColor Gray
Write-Host ""

# Track file modification times
$fileTimestamps = @{}

# Function to get all files to watch
function Get-WatchedFiles {
    $files = @()
    foreach ($dir in $watchDirectories) {
        if (Test-Path $dir) {
            # Get Python files
            Get-ChildItem -Path $dir -Filter "*.py" -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
                $shouldExclude = $false
                foreach ($excludeDir in $excludeDirs) {
                    if ($_.FullName -like "*\$excludeDir\*") {
                        $shouldExclude = $true
                        break
                    }
                }
                if (-not $shouldExclude) {
                    $files += $_
                }
            }
            # Get .env files
            Get-ChildItem -Path $dir -Filter ".env*" -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
                $files += $_
            }
            # Get HTML, JS, CSS files
            Get-ChildItem -Path $dir -Include "*.html", "*.js", "*.css" -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
                $shouldExclude = $false
                foreach ($excludeDir in $excludeDirs) {
                    if ($_.FullName -like "*\$excludeDir\*") {
                        $shouldExclude = $true
                        break
                    }
                }
                if (-not $shouldExclude) {
                    $files += $_
                }
            }
        }
    }
    return $files
}

# Initialize file timestamps
$watchedFiles = Get-WatchedFiles
foreach ($file in $watchedFiles) {
    $fileTimestamps[$file.FullName] = $file.LastWriteTime
}

Write-Host "  Monitoring $(($watchedFiles | Measure-Object).Count) files..." -ForegroundColor Gray
Write-Host ""

# Function to restart Django
function Restart-Django {
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Restarting Django server..." -ForegroundColor Yellow
    
    # Create restart signal file instead of starting new window
    $signalDir = Join-Path $ProjectDir "logs\restart_signals"
    if (-not (Test-Path $signalDir)) {
        New-Item -ItemType Directory -Path $signalDir -Force | Out-Null
    }
    
    $signalFile = Join-Path $signalDir "restart_django.signal"
    "restart" | Out-File -FilePath $signalFile -Encoding UTF8 -Force
    
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Django restart signal sent (will reload in same window)" -ForegroundColor Green
}

# Function to restart Celery Worker
function Restart-CeleryWorker {
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Restarting Celery Worker..." -ForegroundColor Yellow
    
    # Create restart signal file instead of starting new window
    $signalDir = Join-Path $ProjectDir "logs\restart_signals"
    if (-not (Test-Path $signalDir)) {
        New-Item -ItemType Directory -Path $signalDir -Force | Out-Null
    }
    
    $signalFile = Join-Path $signalDir "restart_celery_worker.signal"
    "restart" | Out-File -FilePath $signalFile -Encoding UTF8 -Force
    
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Celery Worker restart signal sent (will reload in same window)" -ForegroundColor Green
}

# Function to restart Celery Beat
function Restart-CeleryBeat {
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Restarting Celery Beat..." -ForegroundColor Yellow
    
    # Create restart signal file instead of starting new window
    $signalDir = Join-Path $ProjectDir "logs\restart_signals"
    if (-not (Test-Path $signalDir)) {
        New-Item -ItemType Directory -Path $signalDir -Force | Out-Null
    }
    
    $signalFile = Join-Path $signalDir "restart_celery_beat.signal"
    "restart" | Out-File -FilePath $signalFile -Encoding UTF8 -Force
    
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Celery Beat restart signal sent (will reload in same window)" -ForegroundColor Green
}

# Function to handle file changes
function Handle-FileChange {
    param(
        [string]$FilePath,
        [string]$FileName
    )
    
    $fileExt = [System.IO.Path]::GetExtension($FilePath).ToLower()
    $dir = Split-Path -Parent $FilePath
    
    Write-Host ""
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] File changed: $FileName" -ForegroundColor Cyan
    
    # Determine which services need restart based on file type
    $restartDjango = $false
    $restartCelery = $false
    $restartBeat = $false
    
    # .env files require full restart of all services
    if ($FileName -like "*.env*" -or $FileName -eq ".env") {
        Write-Host "  → .env file changed - restarting ALL services" -ForegroundColor Yellow
        $restartDjango = $true
        $restartCelery = $true
        $restartBeat = $true
    }
    # Settings and Celery config require all services
    elseif ($FileName -eq "settings.py" -or $FileName -eq "celery.py") {
        Write-Host "  → Configuration file changed - restarting ALL services" -ForegroundColor Yellow
        $restartDjango = $true
        $restartCelery = $true
        $restartBeat = $true
    }
    # Python files in config or core directories
    elseif ($fileExt -eq ".py") {
        if ($dir -like "*\config*" -or $dir -like "*\core*") {
            Write-Host "  → Core Python file changed - restarting ALL services" -ForegroundColor Yellow
            $restartDjango = $true
            $restartCelery = $true
            $restartBeat = $true
        } else {
            Write-Host "  → Python file changed - restarting Django and Celery" -ForegroundColor Yellow
            $restartDjango = $true
            $restartCelery = $true
        }
    }
    # Templates and static files only need Django restart
    elseif ($fileExt -in @(".html", ".js", ".css")) {
        Write-Host "  → Frontend file changed - restarting Django" -ForegroundColor Yellow
        $restartDjango = $true
    }
    
    # Restart services
    if ($restartDjango) {
        Restart-Django
        Start-Sleep -Seconds 3
    }
    
    if ($restartCelery) {
        Restart-CeleryWorker
        Start-Sleep -Seconds 2
    }
    
    if ($restartBeat) {
        Restart-CeleryBeat
        Start-Sleep -Seconds 2
    }
    
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] Reload complete" -ForegroundColor Green
    Write-Host ""
}

# Debounce timer to prevent rapid restarts
$lastReloadTime = Get-Date
$reloadCooldown = 5  # seconds

# Main monitoring loop
Write-Host "File watcher is active. Monitoring for changes..." -ForegroundColor Green
Write-Host "Press Ctrl+C to stop watching" -ForegroundColor Yellow
Write-Host ""

try {
    while ($true) {
        Start-Sleep -Seconds 2  # Check every 2 seconds
        
        # Refresh file list periodically (every 30 seconds)
        if ((Get-Date).Second % 30 -eq 0) {
            $watchedFiles = Get-WatchedFiles
        }
        
        # Check each file for changes
        foreach ($file in $watchedFiles) {
            if (Test-Path $file.FullName) {
                $currentTime = (Get-Item $file.FullName).LastWriteTime
                $lastTime = $fileTimestamps[$file.FullName]
                
                if ($lastTime -and $currentTime -gt $lastTime) {
                    # Check cooldown
                    $timeSinceLastReload = (Get-Date) - $lastReloadTime
                    if ($timeSinceLastReload.TotalSeconds -ge $reloadCooldown) {
                        $fileTimestamps[$file.FullName] = $currentTime
                        $lastReloadTime = Get-Date
                        Handle-FileChange -FilePath $file.FullName -FileName $file.Name
                        # Refresh file list after change
                        Start-Sleep -Seconds 1
                        $watchedFiles = Get-WatchedFiles
                        break
                    }
                } elseif (-not $lastTime) {
                    # New file, add to tracking
                    $fileTimestamps[$file.FullName] = $currentTime
                }
            }
        }
    }
} finally {
    Write-Host "File watcher stopped." -ForegroundColor Yellow
}
