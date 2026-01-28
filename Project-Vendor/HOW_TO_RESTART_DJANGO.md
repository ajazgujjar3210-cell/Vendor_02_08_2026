# How to Restart Django Server

## Quick Method (Recommended)

Use the restart script:

```bash
cd /home/ubuntu/Vendor-Assessment/Project-Vendor
bash restart_server.sh
```

This script will:
- Stop Gunicorn (Django)
- Stop Celery workers
- Stop Celery beat
- Start all services with optimized settings
- Perform health checks

## Alternative Methods

### Method 1: Manual Restart (if script doesn't work)

```bash
cd /home/ubuntu/Vendor-Assessment/Project-Vendor
source venv/bin/activate

# Stop Gunicorn
pkill -f "gunicorn.*config.wsgi"

# Start Gunicorn
gunicorn -c config/gunicorn.conf.py config.wsgi:application
```

### Method 2: Using Systemd (if service is enabled)

```bash
# Check if service exists
sudo systemctl status vendor-gunicorn

# Restart service
sudo systemctl restart vendor-gunicorn

# Or restart gunicorn-vendor-assessment
sudo systemctl restart gunicorn-vendor-assessment
```

### Method 3: Graceful Reload (without downtime)

If you just need to reload configuration:

```bash
# Send HUP signal to reload workers
pkill -HUP -f "gunicorn.*config.wsgi"
```

## Verify Restart

```bash
# Check if Gunicorn is running
ps aux | grep gunicorn | grep -v grep

# Check health endpoint
curl http://localhost:8000/health/

# Check logs
tail -f logs/gunicorn-error.log
```

## After Restart

After restarting, the new `.env` configuration (Ollama settings) will be loaded.

Test the AI Template Generator:
1. Go to `/dashboard/templates/`
2. Click "Generate with AI" button
3. Generate a template

