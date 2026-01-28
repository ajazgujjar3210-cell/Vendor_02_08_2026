#!/bin/bash
# Robust ZAP health check and auto-restart script
# This script ensures ZAP is running and accessible before scans

ZAP_URL="http://localhost:8080"
ZAP_PID_FILE="/tmp/zap.pid"
ZAP_LOG_FILE="/tmp/zap.log"
MAX_WAIT=30  # Maximum seconds to wait for ZAP to start
CHECK_INTERVAL=2  # Check every 2 seconds

# Function to check if ZAP is accessible
check_zap_health() {
    local timeout=${1:-5}
    if curl -s --max-time $timeout "$ZAP_URL/JSON/core/view/version/" > /dev/null 2>&1; then
        return 0  # ZAP is healthy
    else
        return 1  # ZAP is not accessible
    fi
}

# Function to kill hung ZAP processes on port 8080
cleanup_hung_zap() {
    echo "Cleaning up hung ZAP processes on port 8080..."
    
    # Find processes using port 8080
    local pids=$(ss -tlnp 2>/dev/null | grep :8080 | grep -oP 'pid=\K[0-9]+' | head -1)
    
    if [ -n "$pids" ]; then
        for pid in $pids; do
            # Check if it's actually a ZAP/java process
            if ps -p "$pid" > /dev/null 2>&1; then
                local cmd=$(ps -p "$pid" -o cmd= 2>/dev/null | grep -i zap || true)
                if [ -n "$cmd" ]; then
                    echo "Killing hung ZAP process (PID: $pid)"
                    kill -9 "$pid" 2>/dev/null || true
                    sleep 1
                fi
            fi
        done
    fi
    
    # Also check PID file and kill if process exists but not responding
    if [ -f "$ZAP_PID_FILE" ]; then
        local stored_pid=$(cat "$ZAP_PID_FILE" 2>/dev/null)
        if [ -n "$stored_pid" ] && ps -p "$stored_pid" > /dev/null 2>&1; then
            # Check if process is actually responding
            if ! check_zap_health 2; then
                echo "PID file exists but ZAP not responding. Killing process $stored_pid"
                kill -9 "$stored_pid" 2>/dev/null || true
            fi
        fi
        rm -f "$ZAP_PID_FILE"
    fi
    
    # Clean up any stale lock files
    rm -f /tmp/zap*.lock 2>/dev/null || true
    
    # Wait a moment for cleanup
    sleep 2
}

# Function to start ZAP
start_zap() {
    local project_root="$1"
    local start_script="${project_root}/start_zap.sh"
    
    if [ ! -f "$start_script" ]; then
        echo "ERROR: ZAP start script not found at $start_script"
        return 1
    fi
    
    if [ ! -x "$start_script" ]; then
        chmod +x "$start_script"
    fi
    
    echo "Starting ZAP..."
    bash "$start_script" > /dev/null 2>&1
    
    # Wait for ZAP to become accessible
    local waited=0
    while [ $waited -lt $MAX_WAIT ]; do
        if check_zap_health 3; then
            echo "ZAP started successfully and is accessible"
            return 0
        fi
        sleep $CHECK_INTERVAL
        waited=$((waited + CHECK_INTERVAL))
    done
    
    echo "WARNING: ZAP started but not accessible after ${MAX_WAIT}s"
    return 1
}

# Main function
ensure_zap_running() {
    local project_root="${1:-/home/ubuntu/Vendor-Assessment/Project-Vendor}"
    
    # First, check if ZAP is already healthy
    if check_zap_health 5; then
        echo "ZAP is already running and healthy"
        return 0
    fi
    
    echo "ZAP is not accessible. Checking for hung processes..."
    
    # Clean up any hung processes
    cleanup_hung_zap
    
    # Try to start ZAP
    if start_zap "$project_root"; then
        return 0
    else
        echo "ERROR: Failed to start ZAP"
        return 1
    fi
}

# If script is run directly (not sourced), execute main function
if [ "${BASH_SOURCE[0]}" == "${0}" ]; then
    ensure_zap_running "$@"
    exit $?
fi
