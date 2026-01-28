#!/bin/bash
# Setup automatic log rotation using logrotate

LOG_DIR="/home/ubuntu/Vendor-Assessment/Project-Vendor/logs"
LOGROTATE_CONF="/etc/logrotate.d/vendor-assessment"

echo "=== Setting up Log Rotation ==="
echo ""

# Check if running as root or with sudo
if [ "$EUID" -ne 0 ]; then
    echo "This script needs sudo privileges to install logrotate config."
    echo "Please run: sudo $0"
    exit 1
fi

# Check if logrotate is installed
if ! command -v logrotate &> /dev/null; then
    echo "Installing logrotate..."
    apt-get update && apt-get install -y logrotate
fi

# Copy logrotate configuration
if [ -f "logrotate.conf" ]; then
    echo "Installing logrotate configuration..."
    cp logrotate.conf "$LOGROTATE_CONF"
    chmod 644 "$LOGROTATE_CONF"
    echo "✓ Logrotate configuration installed to $LOGROTATE_CONF"
else
    echo "Error: logrotate.conf not found in current directory"
    exit 1
fi

# Test logrotate configuration
echo ""
echo "Testing logrotate configuration..."
logrotate -d "$LOGROTATE_CONF"
if [ $? -eq 0 ]; then
    echo "✓ Logrotate configuration is valid"
else
    echo "✗ Logrotate configuration has errors"
    exit 1
fi

echo ""
echo "=== Log Rotation Setup Complete ==="
echo ""
echo "Log rotation will run daily and:"
echo "  - Keep 7 days of logs for most files"
echo "  - Keep 3 days of access logs (or rotate when >10MB)"
echo "  - Compress old logs"
echo ""
echo "To manually rotate logs:"
echo "  sudo logrotate -f $LOGROTATE_CONF"
echo ""
echo "To test rotation (dry-run):"
echo "  sudo logrotate -d $LOGROTATE_CONF"
echo ""
