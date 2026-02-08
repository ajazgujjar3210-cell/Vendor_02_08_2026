#!/bin/bash
# Server Restart Script (Optimized for High Availability SaaS)
# This script restarts Django (Gunicorn) and Celery workers with optimized settings

set -e  # Exit on error

cd /home/ubuntu/Vendor-Assessment/Project-Vendor
source venv/bin/activate

echo "============================================="
echo "  Vendor Assessment - Server Restart Script"
echo "============================================="
echo ""

# Create logs directory if it doesn't exist
mkdir -p logs

echo "=== Stopping Services ==="

# Stop Gunicorn (Django server)
echo "Stopping Gunicorn..."
pkill -f "gunicorn.*config.wsgi" 2>/dev/null || echo "  Gunicorn not running"
sleep 2

# Stop Celery workers
echo "Stopping Celery workers..."
if [ -f logs/celery-worker.pid ]; then
    celery -A config control shutdown 2>/dev/null || pkill -f "celery.*worker" 2>/dev/null || echo "  Celery not running"
    rm -f logs/celery-worker.pid
else
    pkill -f "celery.*worker" 2>/dev/null || echo "  Celery not running"
fi
sleep 2

# Stop Celery beat
echo "Stopping Celery beat..."
if [ -f logs/celery-beat.pid ]; then
    kill $(cat logs/celery-beat.pid) 2>/dev/null || echo "  Celery beat not running"
    rm -f logs/celery-beat.pid
else
    pkill -f "celery.*beat" 2>/dev/null || echo "  Celery beat not running"
fi
sleep 1

echo ""
echo "=== Starting Services ==="

# Verify Redis is running
echo "Checking Redis..."
if redis-cli ping > /dev/null 2>&1; then
    echo "  ✓ Redis is running"
else
    echo "  ✗ Redis is NOT running - please start it first!"
    exit 1
fi

# Start Gunicorn with optimized configuration
echo "Starting Gunicorn (optimized)..."
if [ -f config/gunicorn.conf.py ]; then
    gunicorn -c config/gunicorn.conf.py config.wsgi:application > logs/gunicorn.log 2>&1 &
else
    # Fallback to basic configuration
    gunicorn --workers 9 --bind 0.0.0.0:8000 --timeout 120 \
        --max-requests 1000 --max-requests-jitter 50 \
        --access-logfile logs/gunicorn-access.log \
        --error-logfile logs/gunicorn-error.log \
        --capture-output \
        config.wsgi:application > logs/gunicorn.log 2>&1 &
fi
GUNICORN_PID=$!
echo "  Gunicorn started (PID: $GUNICORN_PID)"

# Wait for Gunicorn to start
sleep 3

# Verify Gunicorn is running
if pgrep -f "gunicorn.*config.wsgi" > /dev/null; then
    echo "  ✓ Gunicorn is running"
else
    echo "  ✗ Gunicorn failed to start!"
    exit 1
fi

# Start Celery worker (listening to all queues)
echo "Starting Celery worker..."
celery -A config worker --loglevel=info \
    --logfile=logs/celery-worker.log \
    --pidfile=logs/celery-worker.pid \
    -Q default,scans,notifications,questionnaires \
    --concurrency=5 \
    --max-tasks-per-child=100 \
    --detach
echo "  Celery worker started (listening to: default, scans, notifications, questionnaires) with 5 concurrent workers"

# Start Celery beat (scheduler)
echo "Starting Celery beat..."
celery -A config beat --loglevel=info \
    --logfile=logs/celery-beat.log \
    --pidfile=logs/celery-beat.pid \
    --detach
echo "  Celery beat started"

sleep 3

echo ""
echo "=== Service Status ==="
GUNICORN_COUNT=$(pgrep -f 'gunicorn.*config.wsgi' | wc -l)
CELERY_COUNT=$(pgrep -f 'celery.*worker' | wc -l)
BEAT_COUNT=$(pgrep -f 'celery.*beat' | wc -l)

echo "  Gunicorn workers: $GUNICORN_COUNT"
echo "  Celery workers: $CELERY_COUNT"
echo "  Celery beat: $BEAT_COUNT"
echo "  Redis: $(redis-cli ping 2>/dev/null || echo 'Not running')"

# Health check
echo ""
echo "=== Health Check ==="
sleep 2
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health/ 2>/dev/null || echo "000")
if [ "$HTTP_CODE" = "200" ]; then
    echo "  ✓ Application health check passed (HTTP $HTTP_CODE)"
else
    echo "  ⚠ Application health check: HTTP $HTTP_CODE"
fi

echo ""
echo "============================================="
echo "  ✅ Server restart complete!"
echo "============================================="
echo ""
echo "To monitor logs:"
echo "  - Gunicorn: tail -f logs/gunicorn-error.log"
echo "  - Celery:   tail -f logs/celery-worker.log"
echo ""
