#!/bin/bash
# Clear old AI error logs to see only new activity
# This creates a backup and then shows only logs after a certain time

cd /home/ubuntu/Vendor-Assessment/Project-Vendor

CUTOFF_TIME="2026-01-24 01:55"

echo "=========================================="
echo "  AI Logs After Fixes Applied"
echo "=========================================="
echo "Showing logs after: $CUTOFF_TIME"
echo ""

tail -2000 logs/django.log 2>/dev/null | \
    awk -v cutoff="$CUTOFF_TIME" '
    BEGIN { 
        found=0
        print "=== Logs after fixes (most recent first) ==="
        print ""
    }
    {
        # Check if line contains timestamp after cutoff
        if ($0 ~ /^[A-Z]+ [0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:/) {
            timestamp = $1 " " $2 " " $3
            if (timestamp >= cutoff) {
                found=1
            }
        }
        if (found && /ai_chatbot|ollama|generate|template.*generated|success.*template/i) {
            print
        }
    }
    END {
        if (!found) {
            print "No new logs found after $CUTOFF_TIME"
            print "This means no AI generation has been attempted since fixes were applied."
            print ""
            print "To test and see new logs:"
            print "1. Apply Nginx fix: sudo bash scripts/fix_nginx_timeout.sh"
            print "2. Try generating a template in the browser"
            print "3. Watch logs: bash scripts/watch_live_ai_success.sh"
        }
    }' | tac

echo ""
echo "=========================================="

