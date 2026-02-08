# PowerShell script to set up Redis natively (without Docker)
# Usage: .\setup_redis_native.ps1

$ErrorActionPreference = "Continue"

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  Redis Native Setup (No Docker Required)" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

# Check if Redis is already running
Write-Host "=== Checking Current Redis Status ===" -ForegroundColor Cyan
$redisRunning = $false

try {
    if (Test-Path "venv\Scripts\python.exe") {
        $pythonCmd = 'import redis; r = redis.Redis(host="localhost", port=6379, db=0, socket_connect_timeout=2); r.ping(); print("OK")'
        $redisCheck = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
        if ($redisCheck -match "OK") {
            Write-Host "  ✓ Redis is already running on localhost:6379" -ForegroundColor Green
            $redisRunning = $true
        }
    }
} catch {
    # Check failed
}

if ($redisRunning) {
    Write-Host ""
    Write-Host "Redis is already set up and running!" -ForegroundColor Green
    Write-Host "You can use: .\start_services.ps1 -SkipDocker" -ForegroundColor Yellow
    exit 0
}

Write-Host "  ✗ Redis is not running" -ForegroundColor Yellow
Write-Host ""

# Check available installation methods
Write-Host "=== Detecting Available Installation Methods ===" -ForegroundColor Cyan
Write-Host ""

$hasWSL2 = $false
$hasChocolatey = $false
$hasMemurai = $false

# Check WSL2
try {
    $wslVersion = wsl --version 2>&1
    if ($LASTEXITCODE -eq 0) {
        $wslList = wsl --list --quiet 2>&1
        if ($LASTEXITCODE -eq 0 -and $wslList) {
            Write-Host "  ✓ WSL2 detected" -ForegroundColor Green
            $hasWSL2 = $true
        }
    }
} catch {
    Write-Host "  ✗ WSL2 not available" -ForegroundColor Gray
}

# Check Chocolatey
try {
    $chocoVersion = choco --version 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  ✓ Chocolatey detected (v$chocoVersion)" -ForegroundColor Green
        $hasChocolatey = $true
    }
} catch {
    Write-Host "  ✗ Chocolatey not available" -ForegroundColor Gray
}

# Check Memurai
try {
    $memuraiService = Get-Service -Name "Memurai" -ErrorAction SilentlyContinue
    if ($memuraiService) {
        Write-Host "  ✓ Memurai service found (but not running)" -ForegroundColor Yellow
        $hasMemurai = $true
    } else {
        # Check if Memurai is installed but service has different name
        $memuraiProcess = Get-Process -Name "memurai*" -ErrorAction SilentlyContinue
        if ($memuraiProcess) {
            Write-Host "  ✓ Memurai process found" -ForegroundColor Yellow
            $hasMemurai = $true
        }
    }
} catch {
    Write-Host "  ✗ Memurai not installed" -ForegroundColor Gray
}

Write-Host ""

# Recommend installation method
Write-Host "=== Installation Recommendation ===" -ForegroundColor Cyan
Write-Host ""

if ($hasWSL2) {
    Write-Host "Recommended: Install Redis via WSL2" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "This will install Redis in your WSL2 Linux environment." -ForegroundColor Gray
    Write-Host "Redis will be accessible from Windows at localhost:6379" -ForegroundColor Gray
    Write-Host ""
    
    $response = Read-Host "Install Redis via WSL2? (Y/n)"
    if ($response -eq "" -or $response -eq "Y" -or $response -eq "y") {
        Write-Host ""
        Write-Host "=== Installing Redis via WSL2 ===" -ForegroundColor Cyan
        Write-Host "  Updating package list..." -ForegroundColor Yellow
        wsl sudo apt update 2>&1 | Out-Null
        
        Write-Host "  Installing Redis server..." -ForegroundColor Yellow
        wsl sudo apt install redis-server -y 2>&1 | Out-Null
        
        if ($LASTEXITCODE -eq 0) {
            Write-Host "  Starting Redis service..." -ForegroundColor Yellow
            wsl sudo service redis-server start 2>&1 | Out-Null
            
            # Configure Redis to start on boot
            Write-Host "  Configuring Redis to start on boot..." -ForegroundColor Yellow
            wsl sudo systemctl enable redis-server 2>&1 | Out-Null
            
            Start-Sleep -Seconds 2
            
            # Verify installation
            Write-Host "  Verifying Redis connection..." -ForegroundColor Yellow
            try {
                if (Test-Path "venv\Scripts\python.exe") {
                    $pythonCmd = 'import redis; r = redis.Redis(host="localhost", port=6379, db=0, socket_connect_timeout=2); r.ping(); print("OK")'
                    $redisCheck = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
                    if ($redisCheck -match "OK") {
                        Write-Host ""
                        Write-Host "  ✓ Redis installed and running successfully!" -ForegroundColor Green
                        Write-Host ""
                        Write-Host "You can now use: .\start_services.ps1 -SkipDocker" -ForegroundColor Yellow
                        exit 0
                    }
                }
            } catch {
                Write-Host "  ⚠ Redis installed but connection test failed" -ForegroundColor Yellow
                Write-Host "  Try: wsl sudo service redis-server restart" -ForegroundColor Gray
            }
        } else {
            Write-Host "  ✗ Installation failed" -ForegroundColor Red
            Write-Host "  Try running manually in WSL2:" -ForegroundColor Yellow
            Write-Host "    sudo apt update" -ForegroundColor Gray
            Write-Host "    sudo apt install redis-server -y" -ForegroundColor Gray
            Write-Host "    sudo service redis-server start" -ForegroundColor Gray
        }
    }
} elseif ($hasChocolatey) {
    Write-Host "Recommended: Install Redis via Chocolatey" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "This will install Redis-64 for Windows." -ForegroundColor Gray
    Write-Host ""
    
    $response = Read-Host "Install Redis via Chocolatey? (Y/n)"
    if ($response -eq "" -or $response -eq "Y" -or $response -eq "y") {
        Write-Host ""
        Write-Host "=== Installing Redis via Chocolatey ===" -ForegroundColor Cyan
        Write-Host "  Installing redis-64..." -ForegroundColor Yellow
        choco install redis-64 -y 2>&1 | Out-Null
        
        if ($LASTEXITCODE -eq 0) {
            Write-Host "  ✓ Redis installed via Chocolatey" -ForegroundColor Green
            Write-Host ""
            Write-Host "  To start Redis, run:" -ForegroundColor Yellow
            Write-Host "    redis-server" -ForegroundColor Gray
            Write-Host ""
            Write-Host "  Or start it in a separate terminal window" -ForegroundColor Gray
        } else {
            Write-Host "  ✗ Installation failed" -ForegroundColor Red
        }
    }
} elseif ($hasMemurai) {
    Write-Host "Memurai is installed but not running" -ForegroundColor Yellow
    Write-Host ""
    
    $response = Read-Host "Start Memurai service? (Y/n)"
    if ($response -eq "" -or $response -eq "Y" -or $response -eq "y") {
        Write-Host ""
        Write-Host "=== Starting Memurai Service ===" -ForegroundColor Cyan
        try {
            Start-Service -Name "Memurai" -ErrorAction Stop
            Start-Sleep -Seconds 2
            
            # Verify
            try {
                if (Test-Path "venv\Scripts\python.exe") {
                    $pythonCmd = 'import redis; r = redis.Redis(host="localhost", port=6379, db=0, socket_connect_timeout=2); r.ping(); print("OK")'
                    $redisCheck = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
                    if ($redisCheck -match "OK") {
                        Write-Host "  ✓ Memurai started successfully!" -ForegroundColor Green
                        Write-Host ""
                        Write-Host "You can now use: .\start_services.ps1 -SkipDocker" -ForegroundColor Yellow
                        exit 0
                    }
                }
            } catch {
                Write-Host "  ⚠ Service started but connection test failed" -ForegroundColor Yellow
            }
        } catch {
            Write-Host "  ✗ Failed to start Memurai service" -ForegroundColor Red
            Write-Host "  Try starting it manually via Services (services.msc)" -ForegroundColor Gray
        }
    }
} else {
    Write-Host "No automatic installation method detected." -ForegroundColor Yellow
    Write-Host ""
    Write-Host "=== Manual Installation Options ===" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Option 1: Install WSL2 and Redis" -ForegroundColor Yellow
    Write-Host "  1. Install WSL2: wsl --install" -ForegroundColor Gray
    Write-Host "  2. Restart your computer" -ForegroundColor Gray
    Write-Host "  3. Run this script again" -ForegroundColor Gray
    Write-Host ""
    Write-Host "Option 2: Install Memurai (Native Windows)" -ForegroundColor Yellow
    Write-Host "  1. Download from: https://www.memurai.com/get-memurai" -ForegroundColor Gray
    Write-Host "  2. Install the free developer edition" -ForegroundColor Gray
    Write-Host "  3. It runs as a Windows service automatically" -ForegroundColor Gray
    Write-Host ""
    Write-Host "Option 3: Install Chocolatey and Redis" -ForegroundColor Yellow
    Write-Host "  1. Install Chocolatey: https://chocolatey.org/install" -ForegroundColor Gray
    Write-Host "  2. Run: choco install redis-64 -y" -ForegroundColor Gray
    Write-Host ""
    Write-Host "See RUNNING_WITHOUT_DOCKER.md for detailed instructions" -ForegroundColor Cyan
}

Write-Host ""



