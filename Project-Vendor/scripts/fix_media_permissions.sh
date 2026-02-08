#!/bin/bash
# Fix media directory permissions for questionnaire file uploads
# This ensures ubuntu user can write to media directories

PROJECT_ROOT="/home/ubuntu/Vendor-Assessment/Project-Vendor"
MEDIA_DIR="$PROJECT_ROOT/media"

echo "============================================="
echo "  Fixing Media Directory Permissions"
echo "============================================="
echo ""

# Check if media directory exists
if [ ! -d "$MEDIA_DIR" ]; then
    echo "Creating media directory..."
    mkdir -p "$MEDIA_DIR"
fi

echo "[1/3] Setting ownership to ubuntu:ubuntu..."
# Change ownership to ubuntu user
chown -R ubuntu:ubuntu "$MEDIA_DIR"
if [ $? -eq 0 ]; then
    echo "  ✓ Ownership changed to ubuntu:ubuntu"
else
    echo "  ✗ Failed to change ownership (may need sudo)"
    echo "  Run manually: sudo chown -R ubuntu:ubuntu $MEDIA_DIR"
fi

echo "[2/3] Setting directory permissions..."
# Set proper directory permissions (755 = rwxr-xr-x)
find "$MEDIA_DIR" -type d -exec chmod 755 {} \;
if [ $? -eq 0 ]; then
    echo "  ✓ Directory permissions set to 755"
else
    echo "  ✗ Failed to set directory permissions"
fi

echo "[3/3] Setting file permissions..."
# Set proper file permissions (644 = rw-r--r--)
find "$MEDIA_DIR" -type f -exec chmod 644 {} \;
if [ $? -eq 0 ]; then
    echo "  ✓ File permissions set to 644"
else
    echo "  ✗ Failed to set file permissions"
fi

# Ensure questionnaires subdirectory exists with proper permissions
QUESTIONNAIRES_DIR="$MEDIA_DIR/questionnaires"
if [ ! -d "$QUESTIONNAIRES_DIR" ]; then
    echo "Creating questionnaires directory..."
    mkdir -p "$QUESTIONNAIRES_DIR"
    chown ubuntu:ubuntu "$QUESTIONNAIRES_DIR"
    chmod 755 "$QUESTIONNAIRES_DIR"
    echo "  ✓ Questionnaires directory created"
fi

echo ""
echo "============================================="
echo "  ✅ Permissions Fixed!"
echo "============================================="
echo ""
echo "Current permissions:"
ls -la "$MEDIA_DIR" | head -5
echo ""
echo "You can now upload questionnaire files without permission errors."
echo ""
