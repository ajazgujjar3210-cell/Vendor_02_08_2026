#!/bin/bash
# Live monitoring of AI generation with detailed logs
# Shows all steps: database queries, reference questions, prompt building, AI response

cd /home/ubuntu/Vendor-Assessment/Project-Vendor

echo "=========================================="
echo "  AI Generation - Live Detailed Logs"
echo "=========================================="
echo "Watching for:"
echo "  🔍 Starting generation"
echo "  📋 Parameters"
echo "  📊 Vendor history"
echo "  🔎 Reference questions from database"
echo "  📚 Question priorities"
echo "  📝 Reference question details"
echo "  📤 Prompt building"
echo "  🤖 Ollama API calls"
echo "  ✅ Success messages"
echo ""
echo "Press Ctrl+C to stop"
echo "=========================================="
echo ""

tail -f logs/django.log 2>/dev/null | \
    grep --line-buffered -E "\[AI Generation\]|\[Reference Questions\]|\[Reference Question|\[Prompt|\[Ollama API\]|✅|🔍|📋|📊|🔎|📚|📝|📤|🤖|⏱️|📏|📊" | \
    while IFS= read -r line; do
        echo "[$(date '+%H:%M:%S')] $line"
    done

