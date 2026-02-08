# Quick script to start Redis
# Usage: .\start_redis.ps1

Write-Host "=== Starting Redis ===" -ForegroundColor Cyan

# Try WSL2 first
$wslAvailable = $false
try {
    $wslCheck = wsl --list --quiet 2>&1
    if ($LASTEXITCODE -eq 0 -and $wslCheck) {
        $wslAvailable = $true
        Write-Host "  Attempting to start Redis via WSL2..." -ForegroundColor Yellow
        wsl sudo service redis-server start 2>&1 | Out-Null
        Start-Sleep -Seconds 2
        
        # Test connection
        if (Test-Path "venv\Scripts\python.exe") {
            $pythonCmd = "import redis; r = redis.Redis(host='localhost', port=6379, db=0, socket_connect_timeout=3); print('OK' if r.ping() else 'FAILED')"
            $result = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
            if ($result -match "OK") {
                Write-Host "  ✓ Redis started successfully via WSL2" -ForegroundColor Green
                exit 0
            }
        }
    }
} catch {
    # WSL2 not available
}

# Try Memurai service
try {
    $memuraiService = Get-Service -Name "Memurai" -ErrorAction SilentlyContinue
    if ($memuraiService) {
        Write-Host "  Attempting to start Memurai service..." -ForegroundColor Yellow
        Start-Service -Name "Memurai" -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 2
        
        # Test connection
        if (Test-Path "venv\Scripts\python.exe") {
            $pythonCmd = "import redis; r = redis.Redis(host='localhost', port=6379, db=0, socket_connect_timeout=3); print('OK' if r.ping() else 'FAILED')"
            $result = & ".\venv\Scripts\python.exe" -c $pythonCmd 2>&1
            if ($result -match "OK") {
                Write-Host "  ✓ Memurai started successfully" -ForegroundColor Green
                exit 0
            }
        }
    }
} catch {
    # Memurai not available
}

Write-Host "  ✗ Could not start Redis automatically" -ForegroundColor Red
Write-Host ""
Write-Host "Please start Redis manually:" -ForegroundColor Yellow
Write-Host "  - WSL2: wsl sudo service redis-server start" -ForegroundColor Gray
Write-Host "  - Memurai: Start-Service -Name Memurai" -ForegroundColor Gray
Write-Host "  - Or run: .\setup_redis_native.ps1" -ForegroundColor Gray
Write-Host ""
exit 1



