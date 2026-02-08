#!/bin/bash
# Live log watcher - shows AI generation logs in real-time
# Most recent logs appear at the bottom (moving forward)

cd /home/ubuntu/Vendor-Assessment/Project-Vendor

echo "=========================================="
echo "  AI Generation - Live Log Monitor"
echo "=========================================="
echo "Watching: django.log, gunicorn-error.log"
echo "Filter: AI/Ollama/Generate/Error/Timeout"
echo ""
echo "Press Ctrl+C to stop"
echo "=========================================="
echo ""

# Function to show timestamp
show_time() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')]"
}

# Tail multiple log files and filter for AI-related content
tail -f logs/django.log logs/gunicorn-error.log 2>/dev/null | \
    grep --line-buffered -i "ai_chatbot\|ollama\|generate-template\|generate.*template\|timeout\|error.*ai\|error.*ollama" | \
    while IFS= read -r line; do
        echo "$(show_time) $line"
    done

