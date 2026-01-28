#!/bin/bash
# Fix media directory permissions using sudo
# Password: CixOcean@746405

echo "============================================="
echo "  Fixing Media Directory Permissions (Sudo)"
echo "============================================="
echo ""

MEDIA_DIR="/home/ubuntu/Vendor-Assessment/Project-Vendor/media"

# Change ownership to ubuntu user
echo "[1/2] Changing ownership to ubuntu:ubuntu..."
echo "CixOcean@746405" | sudo -S chown -R ubuntu:ubuntu "$MEDIA_DIR" 2>&1
if [ $? -eq 0 ]; then
    echo "  ✓ Ownership changed successfully"
else
    echo "  ✗ Failed to change ownership"
    exit 1
fi

# Set proper permissions
echo "[2/2] Setting permissions..."
echo "CixOcean@746405" | sudo -S find "$MEDIA_DIR" -type d -exec chmod 775 {} \; 2>&1
echo "CixOcean@746405" | sudo -S find "$MEDIA_DIR" -type f -exec chmod 664 {} \; 2>&1

# Ensure media directory itself has proper permissions
echo "CixOcean@746405" | sudo -S chmod 775 "$MEDIA_DIR" 2>&1

if [ $? -eq 0 ]; then
    echo "  ✓ Permissions set successfully"
else
    echo "  ✗ Failed to set permissions"
    exit 1
fi

echo ""
echo "============================================="
echo "  ✅ Permissions Fixed!"
echo "============================================="
echo ""
echo "Current permissions:"
ls -la "$MEDIA_DIR" | head -5
echo ""
