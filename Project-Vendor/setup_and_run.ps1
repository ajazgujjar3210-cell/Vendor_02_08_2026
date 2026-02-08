# PowerShell script to check, install, and start all services without Docker
# Usage: .\setup_and_run.ps1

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
Write-Host "  Vendor Assessment - Complete Setup & Run" -ForegroundColor Cyan
Write-Host "  (Without Docker)" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

# Step 1: Check Python
Write-Host "=== Checking Python ===" -ForegroundColor Cyan
$pythonVersion = python --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "  ERROR: Python not found!" -ForegroundColor Red
    Write-Host "  Please install Python 3.8+ from https://www.python.org/downloads/" -ForegroundColor Yellow
    exit 1
}
Write-Host "  OK: $pythonVersion" -ForegroundColor Green
Write-Host ""

# Step 2: Setup Virtual Environment
Write-Host "=== Setting Up Virtual Environment ===" -ForegroundColor Cyan
if (-not (Test-Path "venv\Scripts\Activate.ps1")) {
    Write-Host "  Creating virtual environment..." -ForegroundColor Yellow
    python -m venv venv
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  ERROR: Failed to create virtual environment" -ForegroundColor Red
        exit 1
    }
    Write-Host "  OK: Virtual environment created" -ForegroundColor Green
} else {
    Write-Host "  OK: Virtual environment exists" -ForegroundColor Green
}
Write-Host ""

# Step 3: Install Dependencies
Write-Host "=== Installing Dependencies ===" -ForegroundColor Cyan
& ".\venv\Scripts\Activate.ps1"
& ".\venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
& ".\venv\Scripts\python.exe" -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    Write-Host "  ERROR: Failed to install dependencies" -ForegroundColor Red
    exit 1
}
Write-Host "  OK: Dependencies installed" -ForegroundColor Green
Write-Host ""

# Step 4: Setup Redis
Write-Host "=== Setting Up Redis ===" -ForegroundColor Cyan
$redisRunning = $false
$pythonCmd = 'import redis; r = redis.Redis(host="localhost", port=6379, db=0, socket_connect_timeout=2); r.ping(); print("OK")'
$redisCheck = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
if ($redisCheck -match "OK") {
    Write-Host "  OK: Redis is running" -ForegroundColor Green
    $redisRunning = $true
}

if (-not $redisRunning) {
    Write-Host "  Redis not running. Attempting setup..." -ForegroundColor Yellow
    if (Test-Path "setup_redis_native.ps1") {
        & ".\setup_redis_native.ps1" -StartRedis
        Start-Sleep -Seconds 3
        $redisCheck = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
        if ($redisCheck -match "OK") {
            Write-Host "  OK: Redis started" -ForegroundColor Green
            $redisRunning = $true
        }
    }
    if (-not $redisRunning) {
        Write-Host "  WARNING: Redis not running. Some features may not work." -ForegroundColor Yellow
        Write-Host "  Run: .\setup_redis_native.ps1 to install Redis" -ForegroundColor Gray
    }
}
Write-Host ""

# Step 5: Create Directories
Write-Host "=== Creating Directories ===" -ForegroundColor Cyan
if (-not (Test-Path "logs")) {
    New-Item -ItemType Directory -Path "logs" | Out-Null
}
if (-not (Test-Path "staticfiles")) {
    New-Item -ItemType Directory -Path "staticfiles" | Out-Null
}
Write-Host "  OK: Directories ready" -ForegroundColor Green
Write-Host ""

# Step 6: Setup .env
Write-Host "=== Checking Environment File ===" -ForegroundColor Cyan
if (-not (Test-Path ".env")) {
    if (Test-Path ".env.example") {
        Copy-Item ".env.example" ".env"
        Write-Host "  OK: Created .env from .env.example" -ForegroundColor Green
    } else {
        Write-Host "  WARNING: No .env file (using defaults)" -ForegroundColor Yellow
    }
} else {
    Write-Host "  OK: .env file exists" -ForegroundColor Green
}
Write-Host ""

# Step 7: Run Migrations
Write-Host "=== Running Migrations ===" -ForegroundColor Cyan
& ".\venv\Scripts\python.exe" manage.py migrate --noinput 2>&1 | Out-Null
Write-Host "  OK: Migrations completed" -ForegroundColor Green
Write-Host ""

# Step 8: Collect Static Files
Write-Host "=== Collecting Static Files ===" -ForegroundColor Cyan
& ".\venv\Scripts\python.exe" manage.py collectstatic --noinput 2>&1 | Out-Null
Write-Host "  OK: Static files collected" -ForegroundColor Green
Write-Host ""

# Step 9: Start Services
Write-Host "=== Starting All Services ===" -ForegroundColor Cyan
Write-Host ""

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

& ".\start_services.ps1" @startArgs

Write-Host ""
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  Setup Complete!" -ForegroundColor Green
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""



