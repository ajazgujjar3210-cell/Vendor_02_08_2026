#!/bin/bash
# Script to setup systemd service for Gunicorn auto-restart
# This will ensure Gunicorn automatically restarts if it crashes

echo "============================================="
echo "  Setting up Gunicorn Systemd Service"
echo "============================================="
echo ""

PROJECT_ROOT="/home/ubuntu/Vendor-Assessment/Project-Vendor"
SERVICE_FILE="$PROJECT_ROOT/config/systemd/vendor-gunicorn.service"
SYSTEMD_FILE="/etc/systemd/system/vendor-gunicorn.service"

# Check if service file exists
if [ ! -f "$SERVICE_FILE" ]; then
    echo "ERROR: Service file not found at $SERVICE_FILE"
    exit 1
fi

echo "[1/4] Copying service file to systemd..."
sudo cp "$SERVICE_FILE" "$SYSTEMD_FILE"
if [ $? -ne 0 ]; then
    echo "  ✗ Failed to copy service file. Need sudo access."
    echo ""
    echo "Please run manually:"
    echo "  sudo cp $SERVICE_FILE $SYSTEMD_FILE"
    exit 1
fi
echo "  ✓ Service file copied"

echo "[2/4] Reloading systemd daemon..."
sudo systemctl daemon-reload
if [ $? -ne 0 ]; then
    echo "  ✗ Failed to reload systemd"
    exit 1
fi
echo "  ✓ Systemd daemon reloaded"

echo "[3/4] Enabling service (auto-start on boot)..."
sudo systemctl enable vendor-gunicorn
if [ $? -ne 0 ]; then
    echo "  ✗ Failed to enable service"
    exit 1
fi
echo "  ✓ Service enabled (will start on boot)"

echo "[4/4] Starting service..."
sudo systemctl start vendor-gunicorn
if [ $? -ne 0 ]; then
    echo "  ✗ Failed to start service"
    echo ""
    echo "Check status: sudo systemctl status vendor-gunicorn"
    exit 1
fi
echo "  ✓ Service started"

echo ""
echo "============================================="
echo "  ✅ Systemd Service Setup Complete!"
echo "============================================="
echo ""
echo "Service Status:"
sudo systemctl status vendor-gunicorn --no-pager -l | head -15

echo ""
echo "Useful commands:"
echo "  - Check status: sudo systemctl status vendor-gunicorn"
echo "  - View logs:    sudo journalctl -u vendor-gunicorn -f"
echo "  - Restart:      sudo systemctl restart vendor-gunicorn"
echo "  - Stop:         sudo systemctl stop vendor-gunicorn"
echo ""
echo "The service will now automatically restart if Gunicorn crashes!"
echo ""
