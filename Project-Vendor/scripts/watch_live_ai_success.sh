#!/bin/bash
# Watch for successful AI template generation logs in real-time

cd /home/ubuntu/Vendor-Assessment/Project-Vendor

echo "=========================================="
echo "  Watching for AI Generation Success"
echo "=========================================="
echo "Looking for: 'generated successfully', 'success: True', 'Ollama API call successful'"
echo ""
echo "Press Ctrl+C to stop"
echo "=========================================="
echo ""

tail -f logs/django.log 2>/dev/null | \
    grep --line-buffered -i "generated successfully\|success.*true\|ollama.*success\|template.*generated\|✅" | \
    while IFS= read -r line; do
        echo "[$(date '+%H:%M:%S')] $line"
    done

