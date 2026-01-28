#!/bin/bash
# Log Cleanup Script
# This script cleans old log files to free up disk space

LOG_DIR="/home/ubuntu/Vendor-Assessment/Project-Vendor/logs"
DAYS_TO_KEEP=7  # Keep logs for 7 days
MAX_LOG_SIZE_MB=10  # Maximum size for individual log files (MB)

echo "=== Log Cleanup Script ==="
echo "Log directory: $LOG_DIR"
echo ""

# Check if log directory exists
if [ ! -d "$LOG_DIR" ]; then
    echo "Error: Log directory not found: $LOG_DIR"
    exit 1
fi

# Show current log sizes
echo "Current log file sizes:"
du -sh "$LOG_DIR"/* 2>/dev/null | sort -h
echo ""

# Function to truncate large log files
truncate_large_logs() {
    local file="$1"
    local max_size_mb="$2"
    local max_size_bytes=$((max_size_mb * 1024 * 1024))
    
    if [ -f "$file" ]; then
        local file_size=$(stat -f%z "$file" 2>/dev/null || stat -c%s "$file" 2>/dev/null)
        if [ "$file_size" -gt "$max_size_mb" ]; then
            echo "  Truncating $file (size: $((file_size / 1024 / 1024))MB)"
            # Keep last 10MB of the file
            tail -c $((10 * 1024 * 1024)) "$file" > "${file}.tmp" && mv "${file}.tmp" "$file"
        fi
    fi
}

# Option 1: Clean old log files (older than X days)
if [ "$1" = "--clean-old" ] || [ "$1" = "-o" ]; then
    echo "Cleaning log files older than $DAYS_TO_KEEP days..."
    find "$LOG_DIR" -name "*.log" -type f -mtime +$DAYS_TO_KEEP -exec rm -v {} \;
    find "$LOG_DIR" -name "*.log.*" -type f -mtime +$DAYS_TO_KEEP -exec rm -v {} \;
    echo "✓ Old log files cleaned"
    echo ""
fi

# Option 2: Truncate large log files
if [ "$1" = "--truncate" ] || [ "$1" = "-t" ]; then
    echo "Truncating large log files (keeping last 10MB)..."
    for log_file in "$LOG_DIR"/*.log; do
        if [ -f "$log_file" ]; then
            truncate_large_logs "$log_file" "$MAX_LOG_SIZE_MB"
        fi
    done
    echo "✓ Large log files truncated"
    echo ""
fi

# Option 3: Archive and compress old logs
if [ "$1" = "--archive" ] || [ "$1" = "-a" ]; then
    echo "Archiving old log files..."
    ARCHIVE_DIR="$LOG_DIR/archive"
    mkdir -p "$ARCHIVE_DIR"
    
    # Move old logs to archive and compress
    find "$LOG_DIR" -maxdepth 1 -name "*.log" -type f -mtime +$DAYS_TO_KEEP | while read -r log_file; do
        if [ -f "$log_file" ]; then
            filename=$(basename "$log_file")
            archive_name="${ARCHIVE_DIR}/${filename}.$(date +%Y%m%d).gz"
            echo "  Archiving: $filename"
            gzip -c "$log_file" > "$archive_name" && rm "$log_file"
        fi
    done
    echo "✓ Logs archived to $ARCHIVE_DIR"
    echo ""
fi

# Option 4: Quick cleanup (truncate access logs only)
if [ "$1" = "--quick" ] || [ "$1" = "-q" ]; then
    echo "Quick cleanup: Truncating access logs..."
    if [ -f "$LOG_DIR/gunicorn-access.log" ]; then
        file_size=$(stat -f%z "$LOG_DIR/gunicorn-access.log" 2>/dev/null || stat -c%s "$LOG_DIR/gunicorn-access.log" 2>/dev/null)
        if [ "$file_size" -gt $((5 * 1024 * 1024)) ]; then
            echo "  Truncating gunicorn-access.log (size: $((file_size / 1024 / 1024))MB)"
            tail -c $((5 * 1024 * 1024)) "$LOG_DIR/gunicorn-access.log" > "${LOG_DIR}/gunicorn-access.log.tmp" && \
            mv "${LOG_DIR}/gunicorn-access.log.tmp" "$LOG_DIR/gunicorn-access.log"
            echo "✓ Access log truncated"
        else
            echo "  Access log size is OK ($((file_size / 1024 / 1024))MB)"
        fi
    fi
    echo ""
fi

# Default: Show options
if [ -z "$1" ]; then
    echo "Usage: $0 [OPTION]"
    echo ""
    echo "Options:"
    echo "  --quick, -q      Quick cleanup: Truncate large access logs (keeps last 5MB)"
    echo "  --truncate, -t   Truncate all large log files (keeps last 10MB each)"
    echo "  --clean-old, -o  Remove log files older than $DAYS_TO_KEEP days"
    echo "  --archive, -a    Archive old logs (compress and move)"
    echo "  --all             Run all cleanup operations"
    echo ""
    echo "Current disk usage:"
    df -h "$LOG_DIR" | tail -1
    echo ""
    exit 0
fi

# Option 5: Run all cleanup operations
if [ "$1" = "--all" ]; then
    echo "Running all cleanup operations..."
    "$0" --quick
    "$0" --truncate
    "$0" --clean-old
    echo "✓ All cleanup operations completed"
    echo ""
fi

# Show final log sizes
echo "Final log file sizes:"
du -sh "$LOG_DIR"/* 2>/dev/null | sort -h
echo ""
echo "Total log directory size:"
du -sh "$LOG_DIR"
echo ""
