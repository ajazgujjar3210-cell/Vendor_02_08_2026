Set-Location 'A:\Vendor-Assessment\Project-Vendor'
& '.\venv\Scripts\Activate.ps1'
$env:PYTHONUNBUFFERED = '1'
Write-Host 'Celery Beat - Task Scheduler' -ForegroundColor Cyan
Write-Host '============================' -ForegroundColor Cyan
Write-Host ''
& '.\venv\Scripts\python.exe' -m celery -A config beat --loglevel=info --logfile='logs\celery-beat.log' --pidfile='logs\celery-beat.pid'
