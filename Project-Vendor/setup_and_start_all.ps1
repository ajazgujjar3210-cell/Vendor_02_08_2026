# PowerShell script to check, install, and start all services without Docker
# Usage: .\setup_and_start_all.ps1

param(
    [switch]$SkipZAP,
    [switch]$StartCSSWatch,
    [switch]$DisableAutoReload
)

$ErrorActionPreference = "Continue"

# Get the script directory
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  Vendor Assessment - Complete Setup" -ForegroundColor Cyan
Write-Host "  (Without Docker)" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

$allChecksPassed = $true

# ============================================
# Step 1: Check Python Installation
# ============================================
Write-Host "=== Step 1: Checking Python Installation ===" -ForegroundColor Cyan
$pythonFound = $false
$pythonVersion = $null

$ErrorActionPreference = "SilentlyContinue"
$pythonVersion = python --version 2>&1
$ErrorActionPreference = "Continue"

if ($pythonVersion -and $pythonVersion -match "Python") {
    Write-Host "  ✓ Python found: $pythonVersion" -ForegroundColor Green
    $pythonFound = $true
    
    # Check Python version (need 3.8+)
    $versionMatch = $pythonVersion -match "Python (\d+)\.(\d+)"
    if ($versionMatch) {
        $major = [int]$matches[1]
        $minor = [int]$matches[2]
        if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 8)) {
            Write-Host "  ✗ Python 3.8+ required. Found: $pythonVersion" -ForegroundColor Red
            $allChecksPassed = $false
        } else {
            Write-Host "  ✓ Python version is compatible" -ForegroundColor Green
        }
    }
}

if (-not $pythonFound) {
    Write-Host "  ✗ Python not found. Please install Python 3.8 or higher." -ForegroundColor Red
    Write-Host "     Download from: https://www.python.org/downloads/" -ForegroundColor Yellow
    $allChecksPassed = $false
}
Write-Host ""

if (-not $allChecksPassed) {
    Write-Host "Please install Python first, then run this script again." -ForegroundColor Red
    exit 1
}

# ============================================
# Step 2: Setup Virtual Environment
# ============================================
Write-Host "=== Step 2: Setting Up Virtual Environment ===" -ForegroundColor Cyan

if (-not (Test-Path "venv\Scripts\Activate.ps1")) {
    Write-Host "  Creating virtual environment..." -ForegroundColor Yellow
    python -m venv venv
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  ✗ Failed to create virtual environment" -ForegroundColor Red
        exit 1
    }
    Write-Host "  ✓ Virtual environment created" -ForegroundColor Green
} else {
    Write-Host "  ✓ Virtual environment already exists" -ForegroundColor Green
}

# Activate virtual environment
Write-Host "  Activating virtual environment..." -ForegroundColor Yellow
& ".\venv\Scripts\Activate.ps1"
if (-not $?) {
    Write-Host "  ✗ Failed to activate virtual environment" -ForegroundColor Red
    exit 1
}
Write-Host "  ✓ Virtual environment activated" -ForegroundColor Green
Write-Host ""

# ============================================
# Step 3: Install Python Dependencies
# ============================================
Write-Host "=== Step 3: Installing Python Dependencies ===" -ForegroundColor Cyan

if (-not (Test-Path "requirements.txt")) {
    Write-Host "  ✗ requirements.txt not found" -ForegroundColor Red
    exit 1
}

Write-Host "  Upgrading pip..." -ForegroundColor Yellow
& ".\venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
Write-Host "  Installing dependencies from requirements.txt..." -ForegroundColor Yellow
& ".\venv\Scripts\python.exe" -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    Write-Host "  ✗ Failed to install dependencies" -ForegroundColor Red
    exit 1
}
Write-Host "  ✓ All dependencies installed" -ForegroundColor Green
Write-Host ""

# ============================================
# Step 4: Setup Redis (Without Docker)
# ============================================
Write-Host "=== Step 4: Setting Up Redis (Native) ===" -ForegroundColor Cyan

# Check if Redis is already running
$redisRunning = $false
try {
    $pythonCmd = 'import redis; r = redis.Redis(host="localhost", port=6379, db=0, socket_connect_timeout=2); r.ping(); print("OK")'
    $redisCheck = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
    if ($redisCheck -match "OK") {
        Write-Host "  ✓ Redis is already running on localhost:6379" -ForegroundColor Green
        $redisRunning = $true
    }
} catch {
    # Redis not running
}

if (-not $redisRunning) {
    Write-Host "  Redis is not running. Attempting to set up..." -ForegroundColor Yellow
    
    # Try to use the setup script
    if (Test-Path "setup_redis_native.ps1") {
        Write-Host "  Running Redis setup script..." -ForegroundColor Yellow
        & ".\setup_redis_native.ps1" -StartRedis
        
        # Check again after setup attempt
        Start-Sleep -Seconds 3
        try {
            $pythonCmd = 'import redis; r = redis.Redis(host="localhost", port=6379, db=0, socket_connect_timeout=2); r.ping(); print("OK")'
            $redisCheck = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
            if ($redisCheck -match "OK") {
                Write-Host "  ✓ Redis is now running" -ForegroundColor Green
                $redisRunning = $true
            }
        } catch {
            # Still not running
        }
    }
    
    if (-not $redisRunning) {
        Write-Host "  ⚠ Could not automatically start Redis" -ForegroundColor Yellow
        Write-Host "  Please install and start Redis manually:" -ForegroundColor Yellow
        Write-Host "    - Run: .\setup_redis_native.ps1" -ForegroundColor Gray
        Write-Host "    - Or see: RUNNING_WITHOUT_DOCKER.md" -ForegroundColor Gray
        Write-Host "  Continuing anyway (some features may not work without Redis)..." -ForegroundColor Yellow
    }
} else {
    # Check if it's Docker Redis and warn
    try {
        $dockerContainers = docker ps --filter "name=redis" --format "{{.Names}}" 2>&1
        if ($dockerContainers -and $LASTEXITCODE -eq 0) {
            Write-Host "  ⚠ Redis is running in Docker. Consider using native Redis." -ForegroundColor Yellow
        }
    } catch {
        # Docker not available, which is fine
    }
}
Write-Host ""

# ============================================
# Step 5: Create Logs Directory
# ============================================
Write-Host "=== Step 5: Setting Up Directories ===" -ForegroundColor Cyan
if (-not (Test-Path "logs")) {
    New-Item -ItemType Directory -Path "logs" | Out-Null
    Write-Host "  ✓ Created logs directory" -ForegroundColor Green
} else {
    Write-Host "  ✓ Logs directory exists" -ForegroundColor Green
}

if (-not (Test-Path "staticfiles")) {
    New-Item -ItemType Directory -Path "staticfiles" | Out-Null
    Write-Host "  ✓ Created staticfiles directory" -ForegroundColor Green
} else {
    Write-Host "  ✓ Staticfiles directory exists" -ForegroundColor Green
}
Write-Host ""

# ============================================
# Step 6: Check/Setup Environment File
# ============================================
Write-Host "=== Step 6: Checking Environment Configuration ===" -ForegroundColor Cyan
if (-not (Test-Path ".env")) {
    Write-Host "  ⚠ .env file not found" -ForegroundColor Yellow
    if (Test-Path ".env.example") {
        Write-Host "  Creating .env from .env.example..." -ForegroundColor Yellow
        Copy-Item ".env.example" ".env"
        Write-Host "  ✓ Created .env file (please review and update if needed)" -ForegroundColor Green
    } else {
        Write-Host "  ⚠ No .env.example found. Using defaults." -ForegroundColor Yellow
    }
} else {
    Write-Host "  ✓ .env file exists" -ForegroundColor Green
}
Write-Host ""

# ============================================
# Step 7: Run Database Migrations
# ============================================
Write-Host "=== Step 7: Running Database Migrations ===" -ForegroundColor Cyan
Write-Host "  Running migrations..." -ForegroundColor Yellow
$ErrorActionPreference = "Continue"
$migrationOutput = & ".\venv\Scripts\python.exe" manage.py migrate --noinput 2>&1 | Where-Object { $_ -notmatch "UserWarning|pkg_resources|deprecated" }
$migrationExitCode = $LASTEXITCODE
$ErrorActionPreference = "Stop"

if ($migrationExitCode -eq 0) {
    Write-Host "  ✓ Database migrations completed" -ForegroundColor Green
} else {
    Write-Host "  ⚠ Migration had issues (check output above)" -ForegroundColor Yellow
}
Write-Host ""

# ============================================
# Step 8: Collect Static Files
# ============================================
Write-Host "=== Step 8: Collecting Static Files ===" -ForegroundColor Cyan
Write-Host "  Collecting static files..." -ForegroundColor Yellow
& ".\venv\Scripts\python.exe" manage.py collectstatic --noinput 2>&1 | Out-Null
if ($LASTEXITCODE -eq 0) {
    Write-Host "  ✓ Static files collected" -ForegroundColor Green
} else {
    Write-Host "  ⚠ Static file collection had issues" -ForegroundColor Yellow
}
Write-Host ""

# ============================================
# Step 9: Start All Services
# ============================================
Write-Host "=== Step 9: Starting All Services ===" -ForegroundColor Cyan
Write-Host "  Calling start_services.ps1 with -SkipDocker..." -ForegroundColor Yellow
Write-Host ""

# Build arguments for start_services.ps1
$startArgs = @("-SkipDocker")
if ($SkipZAP) {
    $startArgs += "-SkipZAP"
}
if ($StartCSSWatch) {
    $startArgs += "-StartCSSWatch"
}
if ($DisableAutoReload) {
    $startArgs += "-DisableAutoReload"
}

# Call the start script
& ".\start_services.ps1" @startArgs

Write-Host ""
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  ✅ Setup Complete!" -ForegroundColor Green
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "All services should now be running." -ForegroundColor Green
Write-Host "Check the PowerShell windows that opened for each service." -ForegroundColor Yellow
Write-Host ""
Write-Host "Application URL: http://localhost:8000" -ForegroundColor Cyan
Write-Host ""

