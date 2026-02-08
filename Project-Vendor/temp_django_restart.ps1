Set-Location 'A:\Vendor-Assessment\Project-Vendor'
& '.\venv\Scripts\Activate.ps1'
$env:PYTHONUNBUFFERED = '1'
$env:DEBUG = 'True'
Write-Host 'Django Development Server - Backend' -ForegroundColor Cyan
Write-Host '====================================' -ForegroundColor Cyan
Write-Host 'Starting on http://0.0.0.0:8000' -ForegroundColor Green
Write-Host ''
& '.\venv\Scripts\python.exe' manage.py runserver 0.0.0.0:8000
