#!/bin/bash
# Gunicorn Monitoring Script - Auto-restart if down
# Add to crontab: */1 * * * * /home/ubuntu/Vendor-Assessment/Project-Vendor/scripts/monitor_gunicorn.sh

PROJECT_ROOT="/home/ubuntu/Vendor-Assessment/Project-Vendor"
LOG_FILE="/tmp/gunicorn_monitor.log"
HEALTH_URL="http://localhost:8000/health/"

# Function to log with timestamp
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOG_FILE"
}

# Function to check if Gunicorn is healthy
check_gunicorn_health() {
    # Check if port 8000 is listening
    if ! ss -tlnp 2>/dev/null | grep -q :8000; then
        return 1
    fi
    
    # Check if process exists
    if ! pgrep -f "gunicorn.*config.wsgi" > /dev/null; then
        return 1
    fi
    
    # Check if responding to HTTP requests
    if ! curl -s --max-time 5 "$HEALTH_URL" > /dev/null 2>&1; then
        return 1
    fi
    
    return 0
}

# Function to restart Gunicorn
restart_gunicorn() {
    log "Gunicorn is down. Attempting restart..."
    
    cd "$PROJECT_ROOT" || return 1
    
    # Stop any existing Gunicorn processes
    pkill -f "gunicorn.*config.wsgi" 2>/dev/null
    sleep 2
    
    # Start Gunicorn
    source venv/bin/activate
    if [ -f config/gunicorn.conf.py ]; then
        nohup gunicorn -c config/gunicorn.conf.py config.wsgi:application > logs/gunicorn.log 2>&1 &
    else
        nohup gunicorn --workers 9 --bind 0.0.0.0:8000 --timeout 120 \
            --max-requests 1000 --max-requests-jitter 50 \
            --access-logfile logs/gunicorn-access.log \
            --error-logfile logs/gunicorn-error.log \
            --capture-output \
            config.wsgi:application > logs/gunicorn.log 2>&1 &
    fi
    
    sleep 5
    
    # Verify it started
    if check_gunicorn_health; then
        log "Gunicorn restarted successfully"
        return 0
    else
        log "Gunicorn restart failed"
        return 1
    fi
}

# Main monitoring logic
main() {
    if check_gunicorn_health; then
        # Gunicorn is healthy, nothing to do
        log "Gunicorn health check: OK"
        exit 0
    else
        # Gunicorn is down, restart it
        log "Gunicorn health check: FAILED - Attempting restart"
        if restart_gunicorn; then
            log "Gunicorn health check: RESTORED after restart"
            exit 0
        else
            log "Gunicorn health check: STILL FAILED after restart attempt"
            exit 1
        fi
    fi
}

# Run main function
main
