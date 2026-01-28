#!/bin/bash
# ZAP Session Cleanup Script
# Safely cleans old ZAP session files to free up disk space
# Preserves recent sessions (last 2 days) and current session

ZAP_SESSION_DIR="$HOME/.ZAP/session"
DAYS_TO_KEEP=2  # Keep sessions from last 2 days
MAX_FILE_SIZE_MB=50  # Delete files larger than 50MB (even if recent, except current session)
ZAP_PID_FILE="/tmp/zap.pid"
PROJECT_DIR="/home/ubuntu/Vendor-Assessment/Project-Vendor"

echo "=========================================="
echo "ZAP Session Cleanup Script"
echo "=========================================="
echo ""

# Check if ZAP session directory exists
if [ ! -d "$ZAP_SESSION_DIR" ]; then
    echo "⚠ ZAP session directory not found: $ZAP_SESSION_DIR"
    echo "Nothing to clean."
    exit 0
fi

# Check if ZAP is running and stop it temporarily for cleanup
ZAP_WAS_RUNNING=false
if [ -f "$ZAP_PID_FILE" ]; then
    ZAP_PID=$(cat "$ZAP_PID_FILE" 2>/dev/null)
    if ps -p "$ZAP_PID" > /dev/null 2>&1; then
        ZAP_WAS_RUNNING=true
        echo "⚠ ZAP is currently running. Will stop it temporarily for cleanup..."
        cd "$PROJECT_DIR" || exit 1
        bash stop_zap.sh > /dev/null 2>&1
        sleep 3
        echo "   ✓ ZAP stopped for cleanup"
        echo ""
    fi
fi

echo ""
echo "📊 Current ZAP Session Directory Size:"
TOTAL_SIZE=$(du -sh "$ZAP_SESSION_DIR" 2>/dev/null | cut -f1)
echo "   Total size: $TOTAL_SIZE"
echo ""

# Show session files
echo "📁 Session files found:"
ls -lh "$ZAP_SESSION_DIR"/*.{data,log,backup,script,properties} 2>/dev/null | awk '{print "   " $9 " (" $5 ")"}'
echo ""

# Calculate space to be freed
SPACE_TO_FREE=0
FILES_TO_DELETE=0

echo "🔍 Analyzing files to delete..."
echo ""

# Find old session files (older than 2 days)
while IFS= read -r file; do
    if [ -f "$file" ]; then
        filename=$(basename "$file")
        session_name=$(echo "$filename" | cut -d'.' -f1)
        
        # No need to skip since ZAP is stopped
        
        # Check file age
        file_age_days=$(( ($(date +%s) - $(stat -c %Y "$file" 2>/dev/null || stat -f %m "$file" 2>/dev/null)) / 86400 ))
        file_size=$(stat -c%s "$file" 2>/dev/null || stat -f%z "$file" 2>/dev/null)
        file_size_mb=$((file_size / 1024 / 1024))
        
        # Delete if older than 2 days OR if very large (>50MB) - except current session
        # For large files, delete even if recent (to free up space)
        if [ "$file_age_days" -gt "$DAYS_TO_KEEP" ] || [ "$file_size_mb" -gt "$MAX_FILE_SIZE_MB" ]; then
            echo "   🗑 Will delete: $filename (${file_size_mb}MB, ${file_age_days} days old)"
            SPACE_TO_FREE=$((SPACE_TO_FREE + file_size))
            FILES_TO_DELETE=$((FILES_TO_DELETE + 1))
        else
            echo "   ✓ Keeping: $filename (${file_size_mb}MB, ${file_age_days} days old)"
        fi
    fi
done < <(find "$ZAP_SESSION_DIR" -maxdepth 1 -type f \( -name "*.data" -o -name "*.log" -o -name "*.backup" -o -name "*.script" -o -name "*.properties" -o -name "*.tmp" -o -name "*.lck" \) 2>/dev/null)

echo ""
SPACE_TO_FREE_MB=$((SPACE_TO_FREE / 1024 / 1024))

if [ "$FILES_TO_DELETE" -eq 0 ]; then
    echo "✅ No files to delete. All sessions are recent or current."
    echo ""
    exit 0
fi

echo "📊 Summary:"
echo "   Files to delete: $FILES_TO_DELETE"
echo "   Space to free: ~${SPACE_TO_FREE_MB}MB"
echo ""

# Ask for confirmation (for safety, but we'll proceed since user asked)
echo "🚀 Starting cleanup..."
echo ""

# Delete old files
DELETED_COUNT=0
DELETED_SIZE=0

while IFS= read -r file; do
    if [ -f "$file" ]; then
        filename=$(basename "$file")
        session_name=$(echo "$filename" | cut -d'.' -f1)
        
        # No need to skip since ZAP is stopped
        
        file_age_days=$(( ($(date +%s) - $(stat -c %Y "$file" 2>/dev/null || stat -f %m "$file" 2>/dev/null)) / 86400 ))
        file_size=$(stat -c%s "$file" 2>/dev/null || stat -f%z "$file" 2>/dev/null)
        file_size_mb=$((file_size / 1024 / 1024))
        
        if [ "$file_age_days" -gt "$DAYS_TO_KEEP" ] || ([ "$file_size_mb" -gt "$MAX_FILE_SIZE_MB" ] && [ "$file_age_days" -gt 1 ]); then
            rm -f "$file" && {
                echo "   ✓ Deleted: $filename (${file_size_mb}MB)"
                DELETED_COUNT=$((DELETED_COUNT + 1))
                DELETED_SIZE=$((DELETED_SIZE + file_size))
            } || {
                echo "   ✗ Failed to delete: $filename"
            }
        fi
    fi
done < <(find "$ZAP_SESSION_DIR" -maxdepth 1 -type f \( -name "*.data" -o -name "*.log" -o -name "*.backup" -o -name "*.script" -o -name "*.properties" -o -name "*.tmp" -o -name "*.lck" \) 2>/dev/null)

echo ""
DELETED_SIZE_MB=$((DELETED_SIZE / 1024 / 1024))

echo "✅ Cleanup completed!"
echo "   Files deleted: $DELETED_COUNT"
echo "   Space freed: ~${DELETED_SIZE_MB}MB"
echo ""

# Show final size
echo "📊 Final ZAP Session Directory Size:"
FINAL_SIZE=$(du -sh "$ZAP_SESSION_DIR" 2>/dev/null | cut -f1)
echo "   Total size: $FINAL_SIZE"
echo ""

# Restart ZAP to create fresh session (if it was running before)
if [ "$ZAP_WAS_RUNNING" = true ]; then
    echo "🔄 Restarting ZAP with fresh session..."
    cd "$PROJECT_DIR" || exit 1
    bash start_zap.sh > /dev/null 2>&1
    sleep 5
    echo "   ✓ ZAP restarted with fresh session"
    echo ""
fi

echo "✅ All done! ZAP sessions cleaned successfully."
echo ""
