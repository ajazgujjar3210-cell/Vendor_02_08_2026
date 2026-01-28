#!/bin/bash
# Show recent AI generation logs (last 50 entries, most recent first)

cd /home/ubuntu/Vendor-Assessment/Project-Vendor

echo "=========================================="
echo "  Recent AI Generation Logs"
echo "  (Most recent at top)"
echo "=========================================="
echo ""

# Get recent logs and reverse them (most recent first)
tail -100 logs/django.log 2>/dev/null | \
    grep -i "ai_chatbot\|ollama\|generate-template\|generate.*template\|timeout\|error.*ai\|error.*ollama" | \
    tail -30 | \
    tac

echo ""
echo "=========================================="
echo "Current time: $(date)"
echo ""
echo "To watch live logs, run:"
echo "  bash scripts/watch_ai_logs_live.sh"
echo ""

