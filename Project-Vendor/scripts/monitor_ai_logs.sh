#!/bin/bash
# Live monitoring script for AI generation logs
# Shows logs in real-time with most recent at top

echo "=========================================="
echo "  AI Generation Live Log Monitor"
echo "=========================================="
echo ""
echo "Monitoring logs for AI/ Ollama activity..."
echo "Press Ctrl+C to stop"
echo ""
echo "=========================================="
echo ""

# Function to show recent logs
show_recent() {
    echo "=== Recent Django Logs (AI/Ollama) ==="
    tail -50 /home/ubuntu/Vendor-Assessment/Project-Vendor/logs/django.log 2>/dev/null | \
        grep -i "ai_chatbot\|ollama\|generate\|error\|timeout" | \
        tail -20
    echo ""
}

# Function to show gunicorn errors
show_gunicorn() {
    echo "=== Recent Gunicorn Errors ==="
    tail -20 /home/ubuntu/Vendor-Assessment/Project-Vendor/logs/gunicorn-error.log 2>/dev/null | \
        grep -i "timeout\|error\|worker" | \
        tail -10
    echo ""
}

# Initial display
show_recent
show_gunicorn

# Monitor in real-time
echo "=== Live Monitoring (updates every 2 seconds) ==="
echo ""

while true; do
    # Get latest log entries
    LATEST=$(tail -100 /home/ubuntu/Vendor-Assessment/Project-Vendor/logs/django.log 2>/dev/null | \
        grep -i "ai_chatbot\|ollama\|generate" | \
        tail -5)
    
    if [ ! -z "$LATEST" ]; then
        echo "[$(date '+%H:%M:%S')] New activity:"
        echo "$LATEST"
        echo "---"
    fi
    
    sleep 2
done

