#!/bin/bash
# Monitor Ollama service and provide status information

set -e

echo "=== Ollama Service Monitor ==="
echo "Timestamp: $(date)"
echo ""

# Check service status
echo "1. Service Status:"
if systemctl is-active --quiet ollama 2>/dev/null; then
    echo "   ✓ Ollama service is RUNNING"
    STATUS="running"
elif systemctl is-enabled --quiet ollama 2>/dev/null; then
    echo "   ✗ Ollama service is STOPPED (but enabled)"
    STATUS="stopped"
else
    echo "   ⚠ Ollama service is NOT INSTALLED"
    STATUS="not_installed"
fi

# Check API accessibility
echo ""
echo "2. API Accessibility:"
if curl -s --max-time 2 http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "   ✓ Ollama API is ACCESSIBLE"
    API_ACCESSIBLE=true
else
    echo "   ✗ Ollama API is NOT ACCESSIBLE"
    API_ACCESSIBLE=false
fi

# List models
echo ""
echo "3. Installed Models:"
if [ "$API_ACCESSIBLE" = true ]; then
    MODELS=$(ollama list 2>/dev/null | tail -n +2 | awk '{print $1}' || echo "")
    if [ -z "$MODELS" ]; then
        echo "   ⚠ No models installed"
    else
        echo "$MODELS" | while read model; do
            if [ ! -z "$model" ]; then
                echo "   ✓ $model"
            fi
        done
    fi
else
    echo "   (Cannot check - API not accessible)"
fi

# Check resource usage
echo ""
echo "4. Resource Usage:"
if pgrep -x ollama > /dev/null; then
    PID=$(pgrep -x ollama | head -n 1)
    if [ ! -z "$PID" ]; then
        MEM=$(ps -p $PID -o rss= 2>/dev/null | awk '{printf "%.1f", $1/1024}')
        CPU=$(ps -p $PID -o %cpu= 2>/dev/null | awk '{printf "%.1f", $1}')
        echo "   Memory: ${MEM} MB"
        echo "   CPU: ${CPU}%"
    fi
else
    echo "   (Ollama process not found)"
fi

# Check disk space for models
echo ""
echo "5. Disk Space:"
if [ -d "$HOME/.ollama/models" ]; then
    MODELS_SIZE=$(du -sh "$HOME/.ollama/models" 2>/dev/null | awk '{print $1}' || echo "Unknown")
    echo "   Models directory: $MODELS_SIZE"
elif [ -d "/usr/share/ollama/models" ]; then
    MODELS_SIZE=$(sudo du -sh "/usr/share/ollama/models" 2>/dev/null | awk '{print $1}' || echo "Unknown")
    echo "   Models directory: $MODELS_SIZE"
else
    echo "   Models directory: Not found"
fi

# Check recent logs for errors
echo ""
echo "6. Recent Errors (last 10 lines):"
if command -v journalctl > /dev/null && systemctl list-unit-files | grep -q ollama; then
    ERRORS=$(sudo journalctl -u ollama -n 10 --no-pager 2>/dev/null | grep -i "error\|fail" || echo "   (No recent errors found)")
    if [ ! -z "$ERRORS" ] && [ "$ERRORS" != "   (No recent errors found)" ]; then
        echo "$ERRORS" | sed 's/^/   /'
    else
        echo "   ✓ No recent errors"
    fi
else
    echo "   (Cannot check logs - journalctl not available)"
fi

echo ""
echo "=== End of Monitor Report ==="

# Exit with appropriate code
if [ "$STATUS" = "running" ] && [ "$API_ACCESSIBLE" = true ]; then
    exit 0
else
    exit 1
fi

