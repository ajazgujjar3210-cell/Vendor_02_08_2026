#!/bin/bash
# Script to start ZAP in daemon mode without Docker
# This script expects ZAP to be installed at /opt/zap or ~/zap

ZAP_DIR=""
ZAP_PID_FILE="/tmp/zap.pid"
ZAP_LOG_FILE="/tmp/zap.log"

# Check if ZAP is already running and healthy
if [ -f "$ZAP_PID_FILE" ]; then
    OLD_PID=$(cat "$ZAP_PID_FILE" 2>/dev/null)
    if ps -p "$OLD_PID" > /dev/null 2>&1; then
        # Check if ZAP is actually responding (not just process exists)
        if curl -s --max-time 3 "http://localhost:8080/JSON/core/view/version/" > /dev/null 2>&1; then
            echo "ZAP is already running and healthy (PID: $OLD_PID)"
            echo "To stop it, run: kill $OLD_PID"
            exit 0
        else
            # Process exists but not responding - kill it
            echo "ZAP process exists but not responding. Cleaning up..."
            kill -9 "$OLD_PID" 2>/dev/null || true
            rm -f "$ZAP_PID_FILE"
        fi
    else
        rm -f "$ZAP_PID_FILE"
    fi
fi

# Clean up any processes using port 8080 that might be hung
EXISTING_PIDS=$(ss -tlnp 2>/dev/null | grep :8080 | grep -oP 'pid=\K[0-9]+' | head -1 || true)
if [ -n "$EXISTING_PIDS" ]; then
    for pid in $EXISTING_PIDS; do
        # Check if it's a ZAP/java process
        if ps -p "$pid" > /dev/null 2>&1; then
            CMD=$(ps -p "$pid" -o cmd= 2>/dev/null | grep -iE "(zap|java.*zap)" || true)
            if [ -n "$CMD" ]; then
                # Check if it's actually responding
                if ! curl -s --max-time 2 "http://localhost:8080/JSON/core/view/version/" > /dev/null 2>&1; then
                    echo "Found hung ZAP process on port 8080 (PID: $pid). Cleaning up..."
                    kill -9 "$pid" 2>/dev/null || true
                    sleep 1
                fi
            fi
        fi
    done
fi

# Try to find ZAP installation
if [ -d "/opt/zap" ] && [ -f "/opt/zap/zap.sh" ]; then
    ZAP_DIR="/opt/zap"
elif [ -d "$HOME/zap" ] && [ -f "$HOME/zap/zap.sh" ]; then
    ZAP_DIR="$HOME/zap"
elif [ -d "/usr/local/zap" ] && [ -f "/usr/local/zap/zap.sh" ]; then
    ZAP_DIR="/usr/local/zap"
else
    echo "ERROR: ZAP not found!"
    echo ""
    echo "Please install ZAP first:"
    echo "1. Download from: https://www.zaproxy.org/download/"
    echo "2. Extract to /opt/zap or ~/zap"
    echo "3. Make sure zap.sh is executable: chmod +x zap.sh"
    echo ""
    echo "Or set ZAP_DIR environment variable:"
    echo "  export ZAP_DIR=/path/to/zap"
    echo "  $0"
    exit 1
fi

# Check if ZAP_DIR is set via environment
if [ -n "$ZAP_DIR" ] && [ -z "$ZAP_DIR" ]; then
    if [ -d "$ZAP_DIR" ] && [ -f "$ZAP_DIR/zap.sh" ]; then
        # Use environment variable
        :
    else
        echo "ERROR: ZAP_DIR environment variable points to invalid location: $ZAP_DIR"
        exit 1
    fi
fi

echo "Starting ZAP from: $ZAP_DIR"
echo "Log file: $ZAP_LOG_FILE"
echo ""

# Start ZAP in daemon mode
cd "$ZAP_DIR" || exit 1

nohup ./zap.sh -daemon \
    -host 0.0.0.0 \
    -port 8080 \
    -config api.disablekey=true \
    -config api.addrs.addr.name=.* \
    -config api.addrs.addr.regex=true \
    > "$ZAP_LOG_FILE" 2>&1 &

ZAP_PID=$!
echo $ZAP_PID > "$ZAP_PID_FILE"

echo "ZAP started with PID: $ZAP_PID"
echo "Waiting 5 seconds for ZAP to initialize..."

sleep 5

# Check if ZAP is accessible
if curl -s http://localhost:8080/JSON/core/view/version/ > /dev/null 2>&1; then
    echo "✓ ZAP is running and accessible at http://localhost:8080"
    echo ""
    echo "To stop ZAP, run:"
    echo "  kill $ZAP_PID"
    echo "  rm -f $ZAP_PID_FILE"
    echo ""
    echo "To view logs:"
    echo "  tail -f $ZAP_LOG_FILE"
else
    echo "⚠ ZAP process started but not yet accessible"
    echo "Check logs: tail -f $ZAP_LOG_FILE"
    echo "It may need a few more seconds to fully start"
fi
