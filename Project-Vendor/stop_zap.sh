#!/bin/bash
# Script to stop ZAP daemon

ZAP_PID_FILE="/tmp/zap.pid"

if [ ! -f "$ZAP_PID_FILE" ]; then
    echo "ZAP PID file not found. ZAP may not be running."
    exit 1
fi

ZAP_PID=$(cat "$ZAP_PID_FILE" 2>/dev/null)

if [ -z "$ZAP_PID" ]; then
    echo "Invalid PID file. Removing it."
    rm -f "$ZAP_PID_FILE"
    exit 1
fi

if ! ps -p "$ZAP_PID" > /dev/null 2>&1; then
    echo "ZAP process (PID: $ZAP_PID) is not running. Cleaning up PID file."
    rm -f "$ZAP_PID_FILE"
    exit 0
fi

echo "Stopping ZAP (PID: $ZAP_PID)..."
kill "$ZAP_PID"

# Wait a bit for graceful shutdown
sleep 2

if ps -p "$ZAP_PID" > /dev/null 2>&1; then
    echo "ZAP did not stop gracefully. Force killing..."
    kill -9 "$ZAP_PID"
    sleep 1
fi

if ! ps -p "$ZAP_PID" > /dev/null 2>&1; then
    echo "✓ ZAP stopped successfully"
    rm -f "$ZAP_PID_FILE"
else
    echo "✗ Failed to stop ZAP"
    exit 1
fi
