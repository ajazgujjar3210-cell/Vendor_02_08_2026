# PowerShell script to check and help start Redis without Docker
# Usage: .\check_redis.ps1

param(
    [switch]$StartRedis,
    [switch]$StopRedis
)

$ErrorActionPreference = "Continue"

Write-Host "=== Redis Connection Check ===" -ForegroundColor Cyan
Write-Host ""

# Check if Redis is accessible
$redisAccessible = $false
try {
    # Try to connect to Redis using Python (if venv exists)
    if (Test-Path "venv\Scripts\python.exe") {
        $pythonCmd = 'import redis; r = redis.Redis(host="localhost", port=6379, db=0, socket_connect_timeout=2); r.ping(); print("OK")'
        $redisCheck = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
        if ($redisCheck -match "OK") {
            Write-Host "  ✓ Redis is accessible on localhost:6379" -ForegroundColor Green
            $redisAccessible = $true
        }
    } else {
        Write-Host "  ⚠ Virtual environment not found. Cannot test Redis connection." -ForegroundColor Yellow
    }
} catch {
    # Python check failed
}

# Also try redis-cli if available
if (-not $redisAccessible) {
    try {
        $redisCliCheck = redis-cli ping 2>&1
        if ($redisCliCheck -match "PONG") {
            Write-Host "  ✓ Redis is accessible (via redis-cli)" -ForegroundColor Green
            $redisAccessible = $true
        }
    } catch {
        # redis-cli not available
    }
}

if (-not $redisAccessible) {
    Write-Host "  ✗ Redis is NOT accessible on localhost:6379" -ForegroundColor Red
    Write-Host ""
    Write-Host "=== Redis Installation Options ===" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Option 1: WSL2 (Recommended)" -ForegroundColor Yellow
    Write-Host "  In WSL2 terminal:" -ForegroundColor Gray
    Write-Host "    sudo apt update" -ForegroundColor Gray
    Write-Host "    sudo apt install redis-server -y" -ForegroundColor Gray
    Write-Host "    sudo service redis-server start" -ForegroundColor Gray
    Write-Host ""
    Write-Host "Option 2: Memurai (Native Windows)" -ForegroundColor Yellow
    Write-Host "  Download from: https://www.memurai.com/get-memurai" -ForegroundColor Gray
    Write-Host "  Install and it runs as a Windows service automatically" -ForegroundColor Gray
    Write-Host ""
    Write-Host "Option 3: Chocolatey" -ForegroundColor Yellow
    Write-Host "  choco install redis-64 -y" -ForegroundColor Gray
    Write-Host "  redis-server" -ForegroundColor Gray
    Write-Host ""
    Write-Host "See RUNNING_WITHOUT_DOCKER.md for detailed instructions" -ForegroundColor Cyan
    Write-Host ""
    
    # Try to start Redis if requested
    if ($StartRedis) {
        Write-Host "=== Attempting to Start Redis ===" -ForegroundColor Cyan
        Write-Host ""
        
        # Try WSL2
        try {
            $wslCheck = wsl --list --quiet 2>&1
            if ($LASTEXITCODE -eq 0) {
                Write-Host "  Attempting to start Redis via WSL2..." -ForegroundColor Yellow
                wsl sudo service redis-server start 2>&1 | Out-Null
                Start-Sleep -Seconds 2
                
                # Check again
                $pythonCmd = 'import redis; r = redis.Redis(host="localhost", port=6379, db=0, socket_connect_timeout=2); r.ping(); print("OK")'
                $redisCheck = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
                if ($redisCheck -match "OK") {
                    Write-Host "  ✓ Redis started successfully via WSL2" -ForegroundColor Green
                    exit 0
                }
            }
        } catch {
            # WSL2 not available or failed
        }
        
        # Try Memurai service
        try {
            $memuraiService = Get-Service -Name "Memurai" -ErrorAction SilentlyContinue
            if ($memuraiService) {
                Write-Host "  Attempting to start Memurai service..." -ForegroundColor Yellow
                Start-Service -Name "Memurai" -ErrorAction SilentlyContinue
                Start-Sleep -Seconds 2
                
                # Check again
                $pythonCmd = 'import redis; r = redis.Redis(host="localhost", port=6379, db=0, socket_connect_timeout=2); r.ping(); print("OK")'
                $redisCheck = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
                if ($redisCheck -match "OK") {
                    Write-Host "  ✓ Memurai service started successfully" -ForegroundColor Green
                    exit 0
                }
            }
        } catch {
            # Memurai not available or failed
        }
        
        Write-Host "  ⚠ Could not automatically start Redis" -ForegroundColor Yellow
        Write-Host "  Please start Redis manually using one of the options above" -ForegroundColor Gray
    }
    
    exit 1
} else {
    Write-Host ""
    Write-Host "=== Redis Status ===" -ForegroundColor Cyan
    
    # Check if it's Docker or native
    $isDocker = $false
    try {
        $dockerContainers = docker ps --filter "name=redis" --format "{{.Names}}" 2>&1
        if ($dockerContainers) {
            Write-Host "  Running in: Docker container" -ForegroundColor Gray
            Write-Host "  Container: $dockerContainers" -ForegroundColor Gray
            $isDocker = $true
        }
    } catch {
        # Docker not available
    }
    
    if (-not $isDocker) {
        Write-Host "  Running in: Native installation (not Docker)" -ForegroundColor Gray
    }
    
    Write-Host ""
    Write-Host "  ✓ Redis is ready to use!" -ForegroundColor Green
}

if ($StopRedis) {
    Write-Host ""
    Write-Host "=== Stopping Redis ===" -ForegroundColor Cyan
    
    # Try Docker first
    try {
        $dockerContainers = docker ps --filter "name=redis" --format "{{.Names}}" 2>&1
        if ($dockerContainers) {
            Write-Host "  Stopping Docker Redis container..." -ForegroundColor Yellow
            docker stop $dockerContainers 2>&1 | Out-Null
            Write-Host "  ✓ Docker Redis stopped" -ForegroundColor Green
            exit 0
        }
    } catch {
        # Docker not available
    }
    
    # Try WSL2
    try {
        $wslCheck = wsl --list --quiet 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Host "  Stopping Redis via WSL2..." -ForegroundColor Yellow
            wsl sudo service redis-server stop 2>&1 | Out-Null
            Write-Host "  ✓ Redis stopped via WSL2" -ForegroundColor Green
            exit 0
        }
    } catch {
        # WSL2 not available
    }
    
    # Try Memurai
    try {
        $memuraiService = Get-Service -Name "Memurai" -ErrorAction SilentlyContinue
        if ($memuraiService) {
            Write-Host "  Stopping Memurai service..." -ForegroundColor Yellow
            Stop-Service -Name "Memurai" -ErrorAction SilentlyContinue
            Write-Host "  ✓ Memurai service stopped" -ForegroundColor Green
            exit 0
        }
    } catch {
        # Memurai not available
    }
    
    Write-Host "  ⚠ Could not automatically stop Redis" -ForegroundColor Yellow
    Write-Host "  Please stop Redis manually" -ForegroundColor Gray
}



