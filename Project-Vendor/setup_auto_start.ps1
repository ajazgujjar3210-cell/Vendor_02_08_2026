# PowerShell script to set up automatic service startup
# This will add a function to your PowerShell profile that starts all services automatically

$ErrorActionPreference = "Continue"

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  Setting Up Automatic Service Startup" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

# Get the project directory
$ProjectDir = "a:\Vendor-Assessment\Project-Vendor"
$StartScript = Join-Path $ProjectDir "start_services.ps1"

# Check if PowerShell profile exists
$ProfilePath = $PROFILE.CurrentUserAllHosts
$ProfileDir = Split-Path -Parent $ProfilePath

Write-Host "=== PowerShell Profile Setup ===" -ForegroundColor Cyan
Write-Host "  Profile location: $ProfilePath" -ForegroundColor Gray
Write-Host ""

# Create profile directory if it doesn't exist
if (-not (Test-Path $ProfileDir)) {
    Write-Host "  Creating profile directory..." -ForegroundColor Yellow
    New-Item -ItemType Directory -Path $ProfileDir -Force | Out-Null
    Write-Host "  ✓ Profile directory created" -ForegroundColor Green
}

# Check if profile exists
if (-not (Test-Path $ProfilePath)) {
    Write-Host "  Creating PowerShell profile..." -ForegroundColor Yellow
    New-Item -ItemType File -Path $ProfilePath -Force | Out-Null
    Write-Host "  ✓ Profile created" -ForegroundColor Green
} else {
    Write-Host "  ✓ Profile already exists" -ForegroundColor Green
}

Write-Host ""

# Function to add to profile
$AutoStartFunction = @'
# Vendor Assessment - Auto Start Services Function
function Start-VendorServices {
    <#
    .SYNOPSIS
    Starts all Vendor Assessment services automatically
    
    .DESCRIPTION
    This function automatically starts all Vendor Assessment services:
    - Django development server
    - Celery worker
    - Celery beat
    - Redis (if not running)
    
    .PARAMETER SkipDocker
    Skip Docker services (use native Redis)
    
    .PARAMETER SkipZAP
    Skip ZAP security scanner
    
    .PARAMETER StartCSSWatch
    Start CSS watch for frontend development
    
    .PARAMETER DisableAutoReload
    Disable auto-reload feature
    
    .EXAMPLE
    Start-VendorServices
    Starts all services with default settings
    
    .EXAMPLE
    Start-VendorServices -SkipDocker
    Starts services without Docker (uses native Redis)
    #>
    param(
        [switch]$SkipDocker,
        [switch]$SkipZAP,
        [switch]$StartCSSWatch,
        [switch]$DisableAutoReload
    )
    
    $ProjectDir = "a:\Vendor-Assessment\Project-Vendor"
    $StartScript = Join-Path $ProjectDir "start_services.ps1"
    
    if (-not (Test-Path $StartScript)) {
        Write-Host "ERROR: start_services.ps1 not found at $StartScript" -ForegroundColor Red
        return
    }
    
    Write-Host "Starting Vendor Assessment services..." -ForegroundColor Cyan
    Set-Location $ProjectDir
    
    $args = @()
    if ($SkipDocker) { $args += "-SkipDocker" }
    if ($SkipZAP) { $args += "-SkipZAP" }
    if ($StartCSSWatch) { $args += "-StartCSSWatch" }
    if ($DisableAutoReload) { $args += "-DisableAutoReload" }
    
    & $StartScript @args
}

# Alias for convenience
Set-Alias -Name vendor-start -Value Start-VendorServices -ErrorAction SilentlyContinue
Set-Alias -Name vs -Value Start-VendorServices -ErrorAction SilentlyContinue

# Auto-start services when terminal opens (optional - uncomment to enable)
# Start-VendorServices -SkipDocker
'@

# Check if function already exists in profile
$ProfileContent = ""
if (Test-Path $ProfilePath) {
    $ProfileContent = Get-Content $ProfilePath -Raw
}

if ($ProfileContent -match "Start-VendorServices") {
    Write-Host "  ⚠ Function already exists in profile" -ForegroundColor Yellow
    $response = Read-Host "  Do you want to update it? (Y/N)"
    if ($response -eq "n" -or $response -eq "N") {
        Write-Host "  Skipping profile update" -ForegroundColor Gray
    } else {
        # Remove old function
        $ProfileContent = $ProfileContent -replace "(?s)# Vendor Assessment.*?Start-VendorServices.*?\n", ""
        $ProfileContent = $ProfileContent -replace "(?s)Set-Alias.*?vendor-start.*?\n", ""
        $ProfileContent = $ProfileContent -replace "(?s)Set-Alias.*?vs.*?\n", ""
        $ProfileContent = $ProfileContent -replace "(?s)Start-VendorServices.*?\n", ""
        
        # Add new function
        $ProfileContent += "`n`n$AutoStartFunction"
        Set-Content -Path $ProfilePath -Value $ProfileContent -Encoding UTF8
        Write-Host "  ✓ Profile updated" -ForegroundColor Green
    }
} else {
    # Add function to profile
    Write-Host "  Adding function to profile..." -ForegroundColor Yellow
    Add-Content -Path $ProfilePath -Value "`n`n$AutoStartFunction" -Encoding UTF8
    Write-Host "  ✓ Function added to profile" -ForegroundColor Green
}

Write-Host ""
Write-Host "=== Setup Complete! ===" -ForegroundColor Green
Write-Host ""
Write-Host "You can now use these commands:" -ForegroundColor Cyan
Write-Host "  Start-VendorServices          - Start all services" -ForegroundColor Yellow
Write-Host "  vendor-start                  - Alias for Start-VendorServices" -ForegroundColor Yellow
Write-Host "  vs                            - Short alias for Start-VendorServices" -ForegroundColor Yellow
Write-Host ""
Write-Host "Examples:" -ForegroundColor Cyan
Write-Host "  vs                            - Quick start (uses native Redis)" -ForegroundColor Gray
Write-Host "  vs -SkipDocker               - Explicitly skip Docker" -ForegroundColor Gray
Write-Host "  vs -StartCSSWatch            - Start with CSS watch" -ForegroundColor Gray
Write-Host ""
Write-Host "To enable auto-start on terminal open:" -ForegroundColor Cyan
Write-Host "  1. Edit your profile: notepad `$PROFILE" -ForegroundColor Gray
Write-Host "  2. Uncomment the line: # Start-VendorServices -SkipDocker" -ForegroundColor Gray
Write-Host "  3. Save and restart your terminal" -ForegroundColor Gray
Write-Host ""

