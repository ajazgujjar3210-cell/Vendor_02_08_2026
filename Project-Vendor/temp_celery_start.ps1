Set-Location 'a:\Vendor-Assessment\Project-Vendor'
& '.\venv\Scripts\Activate.ps1'
$env:PYTHONUNBUFFERED = '1'
Write-Host 'Celery Worker - Background Tasks' -ForegroundColor Cyan
Write-Host '=================================' -ForegroundColor Cyan
Write-Host 'Queues: default, scans, notifications, questionnaires' -ForegroundColor Yellow
Write-Host ''
& '.\venv\Scripts\python.exe' -m celery -A config worker --loglevel=info --logfile='logs\celery-worker.log' --pidfile='logs\celery-worker.pid' -Q default,scans,notifications,questionnaires --pool=solo --concurrency=1 --max-tasks-per-child=100
