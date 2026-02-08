#!/bin/bash
# ZAP Monitoring Script - Runs as cron job to ensure ZAP stays healthy
# Add to crontab: */5 * * * * /home/ubuntu/Vendor-Assessment/Project-Vendor/scripts/monitor_zap.sh

PROJECT_ROOT="/home/ubuntu/Vendor-Assessment/Project-Vendor"
LOG_FILE="/tmp/zap_monitor.log"
ZAP_URL="http://localhost:8080"

# Function to log with timestamp
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOG_FILE"
}

# Check if ZAP is healthy
check_zap_health() {
    if curl -s --max-time 5 "$ZAP_URL/JSON/core/view/version/" > /dev/null 2>&1; then
        return 0
    else
        return 1
    fi
}

# Main monitoring logic
main() {
    if check_zap_health; then
        # ZAP is healthy, nothing to do
        log "ZAP health check: OK"
        exit 0
    else
        # ZAP is not responding, try to restart
        log "ZAP health check: FAILED - Attempting restart"
        
        # Use ensure_zap_running script
        if [ -f "$PROJECT_ROOT/scripts/ensure_zap_running.sh" ]; then
            bash "$PROJECT_ROOT/scripts/ensure_zap_running.sh" >> "$LOG_FILE" 2>&1
            
            # Wait a moment and check again
            sleep 5
            if check_zap_health; then
                log "ZAP health check: RESTORED after restart"
                exit 0
            else
                log "ZAP health check: STILL FAILED after restart attempt"
                exit 1
            fi
        else
            log "ERROR: ensure_zap_running.sh not found"
            exit 1
        fi
    fi
}

# Run main function
main
