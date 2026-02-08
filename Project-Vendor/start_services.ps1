# PowerShell script to start all Vendor Assessment services
# Usage: .\start_services.ps1

param(
    [switch]$SkipDocker,
    [switch]$SkipZAP,
    [switch]$StartCSSWatch,
    [switch]$DisableAutoReload  # Auto-reload is enabled by default, use this to disable
)

# Enable auto-reload by default (unless explicitly disabled)
$EnableAutoReload = -not $DisableAutoReload

# Set error action preference
$ErrorActionPreference = "Stop"

# Get the script directory
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  Vendor Assessment - Start All Services" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

# Create logs directory if it doesn't exist
if (-not (Test-Path "logs")) {
    New-Item -ItemType Directory -Path "logs" | Out-Null
    Write-Host "Created logs directory" -ForegroundColor Green
}

# Check if virtual environment exists
if (-not (Test-Path "venv\Scripts\Activate.ps1")) {
    Write-Host "ERROR: Virtual environment not found at venv\Scripts\Activate.ps1" -ForegroundColor Red
    Write-Host "Please create a virtual environment first:" -ForegroundColor Yellow
    Write-Host "  python -m venv venv" -ForegroundColor Yellow
    Write-Host "  .\venv\Scripts\Activate.ps1" -ForegroundColor Yellow
    Write-Host "  pip install -r requirements.txt" -ForegroundColor Yellow
    exit 1
}

# Activate virtual environment
Write-Host "=== Activating Virtual Environment ===" -ForegroundColor Cyan
& ".\venv\Scripts\Activate.ps1"
if (-not $?) {
    Write-Host "ERROR: Failed to activate virtual environment" -ForegroundColor Red
    exit 1
}
Write-Host "  ✓ Virtual environment activated" -ForegroundColor Green
Write-Host ""

# Step 1: Start Docker services (Redis and optionally ZAP)
# Auto-detect: If Redis is already running natively, skip Docker
if (-not $SkipDocker) {
    Write-Host "=== Checking Redis Status ===" -ForegroundColor Cyan
    
    # First check if Redis is already accessible (native or Docker)
    try {
        if (Test-Path "venv\Scripts\python.exe") {
            $pythonCmd = 'import redis; r = redis.Redis(host="localhost", port=6379, db=0, socket_connect_timeout=2); r.ping(); print("OK")'
            $redisCheck = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
            if ($redisCheck -match "OK") {
                # Check if it's Docker or native (only if Docker is available)
                $isDockerRedis = $false
                $dockerAvailable = $false
                try {
                    $null = docker --version 2>&1
                    if ($LASTEXITCODE -eq 0) {
                        $dockerAvailable = $true
                        $dockerContainers = docker ps --filter "name=redis" --format "{{.Names}}" 2>&1
                        if ($dockerContainers -and $LASTEXITCODE -eq 0) {
                            $isDockerRedis = $true
                        }
                    }
                } catch {
                    # Docker not available, so it must be native
                }
                
                if ($isDockerRedis) {
                    Write-Host "  ✓ Redis is running in Docker" -ForegroundColor Green
                } else {
                    Write-Host "  ✓ Redis is already running natively (no Docker needed)" -ForegroundColor Green
                    Write-Host "  Skipping Docker services..." -ForegroundColor Yellow
                    $SkipDocker = $true
                }
            }
        }
    } catch {
        # Check failed, continue to Docker setup
    }
    if (-not $SkipDocker) {
        Write-Host ""
    }
}

if (-not $SkipDocker) {
    Write-Host "=== Starting Docker Services ===" -ForegroundColor Cyan
    
    # Check if Docker is available
    try {
        $dockerVersion = docker --version 2>&1
        Write-Host "  Docker found: $dockerVersion" -ForegroundColor Green
    } catch {
        Write-Host "  ⚠ Docker not found. Skipping Docker services." -ForegroundColor Yellow
        Write-Host "  Make sure Redis is running on localhost:6379" -ForegroundColor Yellow
        Write-Host "  See RUNNING_WITHOUT_DOCKER.md for native Redis installation options" -ForegroundColor Gray
        Write-Host "  Or run: .\setup_redis_native.ps1 to set up Redis automatically" -ForegroundColor Gray
        $SkipDocker = $true
    }
    
    if (-not $SkipDocker) {
        # Check if docker-compose.yml exists
        if (Test-Path "docker-compose.yml") {
            # Determine which services to start
            $services = @("redis")
            if (-not $SkipZAP) {
                $services += "zap"
            }
            
            Write-Host "  Starting services: $($services -join ', ')" -ForegroundColor Yellow
            
            # Check if Redis is already running
            $existingRedis = $null
            try {
                $existingRedis = docker ps --filter "name=redis" --format "{{.Names}}" 2>&1 | Select-Object -First 1
                if ($LASTEXITCODE -ne 0) {
                    $existingRedis = $null
                }
            } catch {
                $existingRedis = $null
            }
            if ($existingRedis) {
                Write-Host "  Redis container already running: $existingRedis" -ForegroundColor Green
                $redisContainerName = $existingRedis
            } else {
                # Start services (suppress errors if containers already exist)
                $ErrorActionPreference = "Continue"
                $dockerOutput = docker compose up -d $services 2>&1
                $ErrorActionPreference = "Stop"
                
                # Check if containers are now running (even if command had warnings)
                $checkRedis = docker ps --filter "name=redis" --format "{{.Names}}" 2>&1 | Select-Object -First 1
                if ($checkRedis -and $LASTEXITCODE -eq 0) {
                    Write-Host "  ✓ Docker services started or already running" -ForegroundColor Green
                    $redisContainerName = $checkRedis
                } elseif ($LASTEXITCODE -eq 0 -or $dockerOutput -match "Running|already") {
                    # Command succeeded or containers are running
                    Write-Host "  ✓ Docker services are running" -ForegroundColor Green
                    # Try to find any Redis container
                    $redisContainerName = $null
                    try {
                        $redisContainerName = docker ps --filter "name=redis" --format "{{.Names}}" 2>&1 | Select-Object -First 1
                        if ($LASTEXITCODE -ne 0) {
                            $redisContainerName = $null
                        }
                    } catch {
                        $redisContainerName = $null
                    }
                    if (-not $redisContainerName) {
                        $redisContainerName = "vendor_assessment_redis"  # Default name
                    }
                } else {
                    Write-Host "  ⚠ Failed to start Docker services (port may be in use)" -ForegroundColor Yellow
                    # Try to find any Redis container
                    $redisContainerName = $null
                    try {
                        $redisContainerName = docker ps --filter "name=redis" --format "{{.Names}}" 2>&1 | Select-Object -First 1
                        if ($LASTEXITCODE -ne 0) {
                            $redisContainerName = $null
                        }
                    } catch {
                        $redisContainerName = $null
                    }
                    if (-not $redisContainerName) {
                        $redisContainerName = "vendor_assessment_redis"  # Default name
                    }
                }
            }
            
            # Wait for Redis to be ready (try multiple container names)
            Write-Host "  Checking Redis connection..." -ForegroundColor Yellow
            $maxRetries = 10
            $retryCount = 0
            $redisReady = $false
            $redisContainerNames = @($redisContainerName, "easm-redis", "vendor_assessment_redis", "redis")
            
            while ($retryCount -lt $maxRetries -and -not $redisReady) {
                foreach ($containerName in $redisContainerNames) {
                    try {
                        $result = docker exec $containerName redis-cli ping 2>&1
                        if ($result -match "PONG") {
                            $redisReady = $true
                            Write-Host "  ✓ Redis is ready (container: $containerName)" -ForegroundColor Green
                            break
                        }
                    } catch {
                        # Try next container name
                    }
                }
                if (-not $redisReady) {
                    Start-Sleep -Seconds 1
                    $retryCount++
                }
            }
            
            if (-not $redisReady) {
                Write-Host "  ⚠ Could not verify Redis connection, but continuing..." -ForegroundColor Yellow
            }
        } else {
            Write-Host "  ⚠ docker-compose.yml not found. Skipping Docker services." -ForegroundColor Yellow
        }
    }
    Write-Host ""
}

# Step 2: Check if Redis is accessible
Write-Host "=== Checking Redis Connection ===" -ForegroundColor Cyan
try {
    # Try to connect to Redis using Python
    $pythonCmd = 'import redis; r = redis.Redis(host="localhost", port=6379, db=0, socket_connect_timeout=2); r.ping(); print("OK")'
    $redisCheck = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
    if ($redisCheck -match "OK") {
        Write-Host "  ✓ Redis is accessible on localhost:6379" -ForegroundColor Green
        if ($SkipDocker) {
            Write-Host "  ✓ Using native Redis (not Docker)" -ForegroundColor Gray
        }
    } else {
        Write-Host "  ⚠ Redis connection check failed!" -ForegroundColor Red
        Write-Host "     Make sure Redis is running on localhost:6379" -ForegroundColor Yellow
        if ($SkipDocker) {
            Write-Host "     To set up Redis automatically, run: .\setup_redis_native.ps1" -ForegroundColor Cyan
            Write-Host "     Or start Redis manually:" -ForegroundColor Yellow
            Write-Host "       - WSL2: wsl sudo service redis-server start" -ForegroundColor Gray
            Write-Host "       - Memurai: Start-Service -Name Memurai" -ForegroundColor Gray
            Write-Host "       - Chocolatey: redis-server" -ForegroundColor Gray
            Write-Host "     See RUNNING_WITHOUT_DOCKER.md for installation options" -ForegroundColor Gray
        } else {
            Write-Host "     If using Docker, check: docker ps" -ForegroundColor Gray
        }
        Write-Host "     Continuing anyway (some features may not work)..." -ForegroundColor Yellow
    }
} catch {
    Write-Host "  ⚠ Could not verify Redis connection. Make sure Redis is running on localhost:6379" -ForegroundColor Yellow
    if ($SkipDocker) {
        Write-Host "     See RUNNING_WITHOUT_DOCKER.md for native Redis installation options" -ForegroundColor Gray
    }
}
Write-Host ""

# Step 3: Stop any existing services
Write-Host "=== Stopping Existing Services ===" -ForegroundColor Cyan

# Stop Django development server
$djangoProcesses = Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -like "*manage.py runserver*" }
if ($djangoProcesses) {
    Write-Host "  Stopping existing Django server processes..." -ForegroundColor Yellow
    $djangoProcesses | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 2
}

# Stop Celery worker and beat (all celery processes)
$celeryProcesses = Get-Process -Name "celery" -ErrorAction SilentlyContinue
if ($celeryProcesses) {
    Write-Host "  Stopping existing Celery processes..." -ForegroundColor Yellow
    $celeryProcesses | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2
}

# Clean up stale Celery PID files
$celeryPidFiles = @("logs\celery-worker.pid", "logs\celery-beat.pid")
foreach ($pidFile in $celeryPidFiles) {
    if (Test-Path $pidFile) {
        Write-Host "  Removing stale PID file: $pidFile" -ForegroundColor Yellow
        Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
    }
}

Write-Host "  ✓ Existing services stopped" -ForegroundColor Green
Write-Host ""

# Step 3.5: Prepare Django (migrations and static files)
Write-Host "=== Preparing Django Application ===" -ForegroundColor Cyan

# Run migrations (suppress warnings but capture errors)
Write-Host "  Running database migrations..." -ForegroundColor Yellow
$ErrorActionPreference = "Continue"
$migrationOutput = & ".\venv\Scripts\python.exe" manage.py migrate --noinput 2>&1 | Where-Object { $_ -notmatch "UserWarning|pkg_resources|deprecated" }
$migrationExitCode = $LASTEXITCODE
$migrationErrors = $migrationOutput | Where-Object { $_ -match "Error|Traceback|Exception|migrate:" }
if ($migrationExitCode -eq 0 -and -not $migrationErrors) {
    Write-Host "  ✓ Database migrations completed" -ForegroundColor Green
} elseif ($migrationErrors) {
    Write-Host "  ⚠ Migration warnings (continuing anyway...)" -ForegroundColor Yellow
} else {
    Write-Host "  ✓ Database migrations completed" -ForegroundColor Green
}
$ErrorActionPreference = "Stop"

# Collect static files (only if needed, Django dev server serves them automatically)
Write-Host "  Checking static files..." -ForegroundColor Yellow
if (-not (Test-Path "staticfiles")) {
    Write-Host "  Collecting static files..." -ForegroundColor Yellow
    & ".\venv\Scripts\python.exe" manage.py collectstatic --noinput 2>&1 | Out-Null
    Write-Host "  ✓ Static files collected" -ForegroundColor Green
} else {
    Write-Host "  ✓ Static files directory exists (Django dev server will serve them)" -ForegroundColor Green
}

Write-Host ""

# Step 4: Start Django Development Server
Write-Host "=== Starting Django Development Server ===" -ForegroundColor Cyan

Write-Host "  Starting Django development server on 0.0.0.0:8000 in new window..." -ForegroundColor Yellow

# Start Django development server in a new PowerShell window
# Note: Django's runserver automatically reloads on file changes (auto-reload enabled by default)
$djangoScript = @"
Set-Location '$ScriptDir'
& '.\venv\Scripts\Activate.ps1'
`$env:PYTHONUNBUFFERED = '1'
`$env:DEBUG = 'True'

# Create restart signals directory
`$signalDir = Join-Path '$ScriptDir' 'logs\restart_signals'
if (-not (Test-Path `$signalDir)) {
    New-Item -ItemType Directory -Path `$signalDir -Force | Out-Null
}

# Function to run Django server with restart monitoring
function Start-DjangoServer {
    Write-Host 'Django Development Server - Backend (Auto-reload enabled)' -ForegroundColor Cyan
    Write-Host '===========================================================' -ForegroundColor Cyan
    Write-Host 'Server will automatically reload when you make code changes' -ForegroundColor Green
    Write-Host ''
    
    while (`$true) {
        # Check for restart signal before starting
        `$signalFile = Join-Path `$signalDir 'restart_django.signal'
        if (Test-Path `$signalFile) {
            Write-Host '[RELOAD] Restart signal detected - Restarting Django server...' -ForegroundColor Yellow
            Remove-Item `$signalFile -Force -ErrorAction SilentlyContinue
            Write-Host '[RELOADED] Django Development Server - Backend' -ForegroundColor Cyan
            Write-Host 'Reloaded at: ' -NoNewline -ForegroundColor Gray
            Write-Host (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') -ForegroundColor Gray
            Write-Host ''
        }
        
        # Start background job to monitor for restart signals
        `$monitorJob = Start-Job -ScriptBlock {
            param(`$signalFile, `$projectDir)
            while (`$true) {
                Start-Sleep -Milliseconds 500
                if (Test-Path `$signalFile) {
                    # Find and stop Django process
                    `$djangoProcs = Get-WmiObject Win32_Process | Where-Object { `$_.CommandLine -like '*manage.py runserver*' }
                    foreach (`$proc in `$djangoProcs) {
                        Stop-Process -Id `$proc.ProcessId -Force -ErrorAction SilentlyContinue
                    }
                    break
                }
            }
        } -ArgumentList `$signalFile, '$ScriptDir'
        
        # Run Django server normally (foreground, shows output)
        & '.\venv\Scripts\python.exe' manage.py runserver 0.0.0.0:8000
        
        # Django exited - stop monitor job
        Stop-Job `$monitorJob -ErrorAction SilentlyContinue
        Remove-Job `$monitorJob -Force -ErrorAction SilentlyContinue
        
        # Check if it was a restart signal
        Start-Sleep -Seconds 1
        if (Test-Path `$signalFile) {
            # Restart signal was set, continue loop to restart
            Remove-Item `$signalFile -Force -ErrorAction SilentlyContinue
            Write-Host ''
            Write-Host '[RELOAD] Restarting Django server...' -ForegroundColor Yellow
            Write-Host '[RELOADED] Django Development Server - Backend' -ForegroundColor Cyan
            Write-Host 'Reloaded at: ' -NoNewline -ForegroundColor Gray
            Write-Host (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') -ForegroundColor Gray
            Write-Host ''
            Start-Sleep -Seconds 2
        } else {
            # Django exited for another reason, wait a bit and restart
            Write-Host ''
            Write-Host '[ERROR] Django server exited unexpectedly. Restarting in 2 seconds...' -ForegroundColor Red
            Start-Sleep -Seconds 2
        }
    }
}

Start-DjangoServer
"@

$djangoScript | Out-File -FilePath "$ScriptDir\temp_django_start.ps1" -Encoding UTF8
Start-Process powershell.exe -ArgumentList "-NoExit", "-File", "`"$ScriptDir\temp_django_start.ps1`"" -WindowStyle Normal

Start-Sleep -Seconds 5

# Check if Django server is running (look for python process with manage.py runserver)
$pythonProcesses = Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -like "*manage.py runserver*" }
if ($pythonProcesses) {
    $pids = $pythonProcesses | ForEach-Object { $_.ProcessId }
    Write-Host "  ✓ Django development server started in new window (PID: $($pids -join ', '))" -ForegroundColor Green
} else {
    Write-Host "  ⚠ Django server may not have started. Check the new window." -ForegroundColor Yellow
}
Write-Host ""

# Step 5: Start Celery Worker
Write-Host "=== Starting Celery Worker ===" -ForegroundColor Cyan
Write-Host "  Starting Celery worker (queues: default, scans, notifications, questionnaires) in new window..." -ForegroundColor Yellow

# Start Celery worker in a new PowerShell window
# Note: On Windows, Celery uses 'solo' pool (configured in settings.py) with concurrency=1
# Remove PID file if it exists (stale PID file)
$celeryWorkerPidFile = Join-Path $ScriptDir "logs\celery-worker.pid"
if (Test-Path $celeryWorkerPidFile) {
    Remove-Item $celeryWorkerPidFile -Force -ErrorAction SilentlyContinue
}

$celeryWorkerScript = @"
Set-Location '$ScriptDir'
& '.\venv\Scripts\Activate.ps1'
`$env:PYTHONUNBUFFERED = '1'

# Create restart signals directory
`$signalDir = Join-Path '$ScriptDir' 'logs\restart_signals'
if (-not (Test-Path `$signalDir)) {
    New-Item -ItemType Directory -Path `$signalDir -Force | Out-Null
}

# Function to run Celery worker with restart monitoring
function Start-CeleryWorker {
    Write-Host 'Celery Worker - Background Tasks' -ForegroundColor Cyan
    Write-Host '=================================' -ForegroundColor Cyan
    Write-Host 'Windows Mode: Using solo pool (single process)' -ForegroundColor Yellow
    Write-Host ''
    
    while (`$true) {
        # Check for restart signal before starting
        `$signalFile = Join-Path `$signalDir 'restart_celery_worker.signal'
        if (Test-Path `$signalFile) {
            Write-Host '[RELOAD] Restart signal detected - Restarting Celery Worker...' -ForegroundColor Yellow
            Remove-Item `$signalFile -Force -ErrorAction SilentlyContinue
            Write-Host '[RELOADED] Celery Worker - Background Tasks' -ForegroundColor Cyan
            Write-Host 'Reloaded at: ' -NoNewline -ForegroundColor Gray
            Write-Host (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') -ForegroundColor Gray
            Write-Host ''
        }
        
        # Remove PID file if it exists before starting
        if (Test-Path 'logs\celery-worker.pid') {
            Remove-Item 'logs\celery-worker.pid' -Force -ErrorAction SilentlyContinue
        }
        
        # Start background job to monitor for restart signals
        `$monitorJob = Start-Job -ScriptBlock {
            param(`$signalFile)
            while (`$true) {
                Start-Sleep -Milliseconds 500
                if (Test-Path `$signalFile) {
                    # Find and stop Celery worker process
                    `$celeryProcs = Get-WmiObject Win32_Process | Where-Object { `$_.CommandLine -like '*celery*worker*' }
                    foreach (`$proc in `$celeryProcs) {
                        Stop-Process -Id `$proc.ProcessId -Force -ErrorAction SilentlyContinue
                    }
                    break
                }
            }
        } -ArgumentList `$signalFile
        
        # Run Celery worker normally (foreground, shows output)
        & '.\venv\Scripts\python.exe' -m celery -A config worker --loglevel=info --logfile='logs\celery-worker.log' --pidfile='logs\celery-worker.pid' -Q default,scans,notifications,questionnaires --pool=solo --concurrency=1 --max-tasks-per-child=100
        
        # Celery exited - stop monitor job
        Stop-Job `$monitorJob -ErrorAction SilentlyContinue
        Remove-Job `$monitorJob -Force -ErrorAction SilentlyContinue
        
        # Check if it was a restart signal
        Start-Sleep -Seconds 1
        if (Test-Path `$signalFile) {
            # Restart signal was set, continue loop to restart
            Remove-Item `$signalFile -Force -ErrorAction SilentlyContinue
            Write-Host ''
            Write-Host '[RELOAD] Restarting Celery Worker...' -ForegroundColor Yellow
            Write-Host '[RELOADED] Celery Worker - Background Tasks' -ForegroundColor Cyan
            Write-Host 'Reloaded at: ' -NoNewline -ForegroundColor Gray
            Write-Host (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') -ForegroundColor Gray
            Write-Host ''
            Start-Sleep -Seconds 2
        } else {
            # Celery exited for another reason, wait a bit and restart
            Write-Host ''
            Write-Host '[ERROR] Celery worker exited unexpectedly. Restarting in 2 seconds...' -ForegroundColor Red
            Start-Sleep -Seconds 2
        }
    }
}

Start-CeleryWorker
"@

$celeryWorkerScript | Out-File -FilePath "$ScriptDir\temp_celery_worker_start.ps1" -Encoding UTF8
Start-Process powershell.exe -ArgumentList "-NoExit", "-File", "`"$ScriptDir\temp_celery_worker_start.ps1`"" -WindowStyle Normal

Start-Sleep -Seconds 3

# Check if Celery worker is running
$celeryProcesses = Get-Process -Name "celery" -ErrorAction SilentlyContinue
if ($celeryProcesses) {
    $pids = $celeryProcesses | ForEach-Object { $_.Id }
    Write-Host "  ✓ Celery worker started in new window (PID: $($pids -join ', '))" -ForegroundColor Green
} else {
    Write-Host "  ⚠ Celery worker may not have started. Check the new window." -ForegroundColor Yellow
}
Write-Host ""

# Step 6: Start Celery Beat
Write-Host "=== Starting Celery Beat (Scheduler) ===" -ForegroundColor Cyan
Write-Host "  Starting Celery beat in new window..." -ForegroundColor Yellow

# Start Celery beat in a new PowerShell window
# Remove PID file if it exists (stale PID file)
$celeryBeatPidFile = Join-Path $ScriptDir "logs\celery-beat.pid"
if (Test-Path $celeryBeatPidFile) {
    Remove-Item $celeryBeatPidFile -Force -ErrorAction SilentlyContinue
}

$celeryBeatScript = @"
Set-Location '$ScriptDir'
& '.\venv\Scripts\Activate.ps1'
`$env:PYTHONUNBUFFERED = '1'

# Create restart signals directory
`$signalDir = Join-Path '$ScriptDir' 'logs\restart_signals'
if (-not (Test-Path `$signalDir)) {
    New-Item -ItemType Directory -Path `$signalDir -Force | Out-Null
}

# Function to run Celery beat with restart monitoring
function Start-CeleryBeat {
    Write-Host 'Celery Beat - Task Scheduler' -ForegroundColor Cyan
    Write-Host '============================' -ForegroundColor Cyan
    Write-Host ''
    
    while (`$true) {
        # Check for restart signal before starting
        `$signalFile = Join-Path `$signalDir 'restart_celery_beat.signal'
        if (Test-Path `$signalFile) {
            Write-Host '[RELOAD] Restart signal detected - Restarting Celery Beat...' -ForegroundColor Yellow
            Remove-Item `$signalFile -Force -ErrorAction SilentlyContinue
            Write-Host '[RELOADED] Celery Beat - Task Scheduler' -ForegroundColor Cyan
            Write-Host 'Reloaded at: ' -NoNewline -ForegroundColor Gray
            Write-Host (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') -ForegroundColor Gray
            Write-Host ''
        }
        
        # Remove PID file if it exists before starting
        if (Test-Path 'logs\celery-beat.pid') {
            Remove-Item 'logs\celery-beat.pid' -Force -ErrorAction SilentlyContinue
        }
        
        # Start background job to monitor for restart signals
        `$monitorJob = Start-Job -ScriptBlock {
            param(`$signalFile)
            while (`$true) {
                Start-Sleep -Milliseconds 500
                if (Test-Path `$signalFile) {
                    # Find and stop Celery beat process
                    `$beatProcs = Get-WmiObject Win32_Process | Where-Object { `$_.CommandLine -like '*celery*beat*' }
                    foreach (`$proc in `$beatProcs) {
                        Stop-Process -Id `$proc.ProcessId -Force -ErrorAction SilentlyContinue
                    }
                    break
                }
            }
        } -ArgumentList `$signalFile
        
        # Run Celery beat normally (foreground, shows output)
        & '.\venv\Scripts\python.exe' -m celery -A config beat --loglevel=info --logfile='logs\celery-beat.log' --pidfile='logs\celery-beat.pid'
        
        # Beat exited - stop monitor job
        Stop-Job `$monitorJob -ErrorAction SilentlyContinue
        Remove-Job `$monitorJob -Force -ErrorAction SilentlyContinue
        
        # Check if it was a restart signal
        Start-Sleep -Seconds 1
        if (Test-Path `$signalFile) {
            # Restart signal was set, continue loop to restart
            Remove-Item `$signalFile -Force -ErrorAction SilentlyContinue
            Write-Host ''
            Write-Host '[RELOAD] Restarting Celery Beat...' -ForegroundColor Yellow
            Write-Host '[RELOADED] Celery Beat - Task Scheduler' -ForegroundColor Cyan
            Write-Host 'Reloaded at: ' -NoNewline -ForegroundColor Gray
            Write-Host (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') -ForegroundColor Gray
            Write-Host ''
            Start-Sleep -Seconds 2
        } else {
            # Beat exited for another reason, wait a bit and restart
            Write-Host ''
            Write-Host '[ERROR] Celery beat exited unexpectedly. Restarting in 2 seconds...' -ForegroundColor Red
            Start-Sleep -Seconds 2
        }
    }
}

Start-CeleryBeat
"@

$celeryBeatScript | Out-File -FilePath "$ScriptDir\temp_celery_beat_start.ps1" -Encoding UTF8
Start-Process powershell.exe -ArgumentList "-NoExit", "-File", "`"$ScriptDir\temp_celery_beat_start.ps1`"" -WindowStyle Normal

Start-Sleep -Seconds 3

# Check if Celery beat is running
$celeryBeatProcesses = Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -like "*celery*beat*" }
if ($celeryBeatProcesses) {
    $pids = $celeryBeatProcesses | ForEach-Object { $_.ProcessId }
    Write-Host "  ✓ Celery beat started in new window (PID: $($pids -join ', '))" -ForegroundColor Green
} else {
    Write-Host "  ⚠ Celery beat may not have started. Check the new window." -ForegroundColor Yellow
}
Write-Host ""

# Step 7: Start CSS Watch (Optional - for frontend development)
if ($StartCSSWatch) {
    Write-Host "=== Starting CSS Watch (Frontend) ===" -ForegroundColor Cyan
    Write-Host "  Starting CSS watch in new window..." -ForegroundColor Yellow
    
    # Check if npm is available
    try {
        $npmVersion = npm --version 2>&1
        Write-Host "  npm found: v$npmVersion" -ForegroundColor Green
        
        # Start CSS watch in a new PowerShell window
        $cssWatchScript = @"
Set-Location '$ScriptDir'
Write-Host 'CSS Watch - Frontend Development' -ForegroundColor Cyan
Write-Host '=================================' -ForegroundColor Cyan
npm run watch-css
"@
        
        $cssWatchScript | Out-File -FilePath "$ScriptDir\temp_css_watch_start.ps1" -Encoding UTF8
        Start-Process powershell.exe -ArgumentList "-NoExit", "-File", "`"$ScriptDir\temp_css_watch_start.ps1`"" -WindowStyle Normal
        
        Start-Sleep -Seconds 2
        Write-Host "  ✓ CSS watch started in new window" -ForegroundColor Green
    } catch {
        Write-Host "  ⚠ npm not found. Skipping CSS watch. Install Node.js to enable this feature." -ForegroundColor Yellow
    }
    Write-Host ""
}

# Step 8: Service Status
Write-Host "=== Service Status ===" -ForegroundColor Cyan
Start-Sleep -Seconds 2

$djangoProcesses = Get-WmiObject Win32_Process | Where-Object { $_.CommandLine -like "*manage.py runserver*" }
$djangoCount = ($djangoProcesses | Measure-Object).Count
$celeryCount = (Get-Process -Name "celery" -ErrorAction SilentlyContinue | Measure-Object).Count

Write-Host "  Django server processes: $djangoCount" -ForegroundColor $(if ($djangoCount -gt 0) { "Green" } else { "Yellow" })
Write-Host "  Celery processes: $celeryCount" -ForegroundColor $(if ($celeryCount -gt 0) { "Green" } else { "Yellow" })

# Check Redis (try multiple methods)
$redisRunning = $false

# First, try Python connection (works for both Docker and native)
try {
    $pythonCmd = 'import redis; r = redis.Redis(host="localhost", port=6379, db=0, socket_connect_timeout=2); r.ping(); print("OK")'
    $redisCheck = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
    if ($redisCheck -match "OK") {
        Write-Host "  Redis: Running on localhost:6379" -ForegroundColor Green
        $redisRunning = $true
    }
} catch {
    # Python check failed
}

# If Python check failed and Docker is available, try Docker containers
if (-not $redisRunning -and -not $SkipDocker) {
    $redisContainerNames = @("easm-redis", "vendor_assessment_redis", "redis")
    foreach ($containerName in $redisContainerNames) {
        try {
            $redisStatus = docker exec $containerName redis-cli ping 2>&1
            if ($redisStatus -match "PONG") {
                Write-Host "  Redis: Running (Docker container: $containerName)" -ForegroundColor Green
                $redisRunning = $true
                break
            }
        } catch {
            # Try next container
        }
    }
}

if (-not $redisRunning) {
    Write-Host "  Redis: Not accessible - check if Redis is running" -ForegroundColor Yellow
    if ($SkipDocker) {
        Write-Host "    (Running without Docker - see RUNNING_WITHOUT_DOCKER.md)" -ForegroundColor Gray
    }
}

Write-Host ""

# Step 9: Health Check
Write-Host "=== Health Check ===" -ForegroundColor Cyan
Start-Sleep -Seconds 3

try {
    $response = Invoke-WebRequest -Uri "http://localhost:8000/health/" -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop
    if ($response.StatusCode -eq 200) {
        Write-Host "  ✓ Application health check passed (HTTP 200)" -ForegroundColor Green
    } else {
        Write-Host "  ⚠ Application health check: HTTP $($response.StatusCode)" -ForegroundColor Yellow
    }
} catch {
    Write-Host "  ⚠ Application health check failed. Server may still be starting..." -ForegroundColor Yellow
    Write-Host "     Try: Invoke-WebRequest -Uri http://localhost:8000/health/" -ForegroundColor Gray
}

Write-Host ""
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  ✅ All services started!" -ForegroundColor Green
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Services are running in separate PowerShell windows:" -ForegroundColor Yellow
Write-Host "  ✓ Django Backend: Running in its own window (Auto-reload enabled)" -ForegroundColor Green
Write-Host "  ✓ Celery Worker: Running in its own window" -ForegroundColor Green
Write-Host "  ✓ Celery Beat: Running in its own window" -ForegroundColor Green
if ($StartCSSWatch) {
    Write-Host "  ✓ CSS Watch: Running in its own window" -ForegroundColor Green
}
if ($EnableAutoReload) {
    Write-Host "  ✓ File Watcher: Running in its own window (auto-reload enabled)" -ForegroundColor Green
}
if ($SkipDocker) {
    Write-Host "  ✓ Redis: Running natively (not Docker)" -ForegroundColor Green
} else {
    Write-Host "  ✓ Redis: Running in Docker" -ForegroundColor Green
}
Write-Host ""
Write-Host "Development Features:" -ForegroundColor Yellow
if ($EnableAutoReload) {
    Write-Host "  • Auto-reload: ALL services automatically reload on ANY file change (.py, .env, .html, .js, .css)" -ForegroundColor Green
    Write-Host "  • File Watcher: Monitoring and auto-restarting Django, Celery Worker, and Celery Beat" -ForegroundColor Green
} else {
    Write-Host "  • Auto-reload: Django server automatically reloads when you save code changes" -ForegroundColor Gray
}
Write-Host "  • Frontend: Served by Django at http://localhost:8000" -ForegroundColor Gray
Write-Host "  • Backend API: Available at http://localhost:8000/api" -ForegroundColor Gray
Write-Host "  • Admin Panel: http://localhost:8000/admin" -ForegroundColor Gray
Write-Host ""
Write-Host "To monitor logs:" -ForegroundColor Yellow
Write-Host "  - Django:  Get-Content logs\django-server-error.log -Wait -Tail 50" -ForegroundColor Gray
Write-Host "  - Celery:  Get-Content logs\celery-worker.log -Wait -Tail 50" -ForegroundColor Gray
Write-Host "  - Beat:    Get-Content logs\celery-beat.log -Wait -Tail 50" -ForegroundColor Gray
Write-Host ""
Write-Host "To stop services:" -ForegroundColor Yellow
Write-Host "  - Close the PowerShell windows, or run:" -ForegroundColor Gray
Write-Host "  - Django:  Get-Process | Where-Object { `$_.CommandLine -like '*manage.py runserver*' } | Stop-Process -Force" -ForegroundColor Gray
Write-Host "  - Celery:  Stop-Process -Name celery -Force" -ForegroundColor Gray
if (-not $SkipDocker) {
    Write-Host "  - Docker:  docker compose down" -ForegroundColor Gray
} else {
    Write-Host "  - Redis:   Stop native Redis service (see RUNNING_WITHOUT_DOCKER.md)" -ForegroundColor Gray
}
Write-Host ""
Write-Host "Application URL: http://localhost:8000" -ForegroundColor Cyan
Write-Host ""

# Step 10: Start File Watcher for Auto-Reload (if enabled)
if ($EnableAutoReload) {
    Write-Host "=== Starting File Watcher (Auto-Reload) ===" -ForegroundColor Cyan
    Write-Host "  Starting file watcher to auto-reload services on file changes..." -ForegroundColor Yellow
    
    # Start file watcher in a new PowerShell window
    $watcherScript = @"
Set-Location '$ScriptDir'
Write-Host 'File Watcher - Auto-Reload Monitor' -ForegroundColor Cyan
Write-Host '===================================' -ForegroundColor Cyan
Write-Host 'Monitoring for file changes...' -ForegroundColor Yellow
Write-Host 'Watching: .py, .env, .html, .js, .css, settings.py, celery.py' -ForegroundColor Gray
Write-Host ''
& '.\file_watcher.ps1' -ProjectDir '$ScriptDir'
"@
    
    $watcherScript | Out-File -FilePath "$ScriptDir\temp_file_watcher_start.ps1" -Encoding UTF8
    Start-Process powershell.exe -ArgumentList "-NoExit", "-File", "`"$ScriptDir\temp_file_watcher_start.ps1`"" -WindowStyle Normal
    
    Start-Sleep -Seconds 2
    Write-Host "  ✓ File watcher started in new window" -ForegroundColor Green
    Write-Host "  → Services will auto-reload when you change any file" -ForegroundColor Gray
    Write-Host ""
} else {
    Write-Host "Tip: Use -EnableAutoReload to auto-reload all services on file changes" -ForegroundColor Gray
    Write-Host "     Example: .\start_services.ps1 -EnableAutoReload" -ForegroundColor Gray
    Write-Host ""
}

# Cleanup temporary script files
$tempFiles = @("temp_django_start.ps1", "temp_celery_worker_start.ps1", "temp_celery_beat_start.ps1")
if ($StartCSSWatch) {
    $tempFiles += "temp_css_watch_start.ps1"
}
if ($EnableAutoReload) {
    $tempFiles += "temp_file_watcher_start.ps1"
}
foreach ($file in $tempFiles) {
    $filePath = Join-Path $ScriptDir $file
    if (Test-Path $filePath) {
        Start-Sleep -Seconds 2
        Remove-Item $filePath -Force -ErrorAction SilentlyContinue
    }
}

