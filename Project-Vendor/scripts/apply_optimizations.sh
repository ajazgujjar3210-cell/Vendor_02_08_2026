#!/bin/bash
# ============================================
# Vendor Assessment - Apply Performance Optimizations
# Run with: sudo bash scripts/apply_optimizations.sh
# ============================================

set -e

echo "============================================="
echo "  Applying Performance Optimizations"
echo "============================================="
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "Please run with sudo: sudo bash scripts/apply_optimizations.sh"
    exit 1
fi

BASE_DIR="/home/ubuntu/Vendor-Assessment/Project-Vendor"
cd "$BASE_DIR"

# 1. Backup existing Nginx config
echo "[1/6] Backing up Nginx configuration..."
if [ -f /etc/nginx/sites-available/vendor-assessment ]; then
    cp /etc/nginx/sites-available/vendor-assessment /etc/nginx/sites-available/vendor-assessment.backup.$(date +%Y%m%d_%H%M%S)
    echo "  ✓ Backup created"
else
    echo "  ⚠ No existing config found"
fi

# 2. Apply optimized Nginx configuration
echo "[2/6] Applying optimized Nginx configuration..."
cp "$BASE_DIR/config/nginx-optimized.conf" /etc/nginx/sites-available/vendor-assessment

# Test Nginx configuration
if nginx -t; then
    echo "  ✓ Nginx configuration is valid"
    systemctl reload nginx
    echo "  ✓ Nginx reloaded"
else
    echo "  ✗ Nginx configuration test failed! Restoring backup..."
    cp /etc/nginx/sites-available/vendor-assessment.backup.* /etc/nginx/sites-available/vendor-assessment 2>/dev/null
    exit 1
fi

# 3. Install systemd services (optional - for auto-restart on boot)
echo "[3/6] Installing systemd services..."
mkdir -p /etc/systemd/system

if [ -f "$BASE_DIR/config/systemd/vendor-gunicorn.service" ]; then
    cp "$BASE_DIR/config/systemd/vendor-gunicorn.service" /etc/systemd/system/
    echo "  ✓ vendor-gunicorn.service installed"
fi

if [ -f "$BASE_DIR/config/systemd/vendor-celery.service" ]; then
    cp "$BASE_DIR/config/systemd/vendor-celery.service" /etc/systemd/system/
    echo "  ✓ vendor-celery.service installed"
fi

if [ -f "$BASE_DIR/config/systemd/vendor-celery-beat.service" ]; then
    cp "$BASE_DIR/config/systemd/vendor-celery-beat.service" /etc/systemd/system/
    echo "  ✓ vendor-celery-beat.service installed"
fi

systemctl daemon-reload
echo "  ✓ Systemd daemon reloaded"

# 4. Enable services for auto-start
echo "[4/6] Enabling services for auto-start on boot..."
systemctl enable vendor-gunicorn 2>/dev/null || echo "  ⚠ vendor-gunicorn service not found"
systemctl enable vendor-celery 2>/dev/null || echo "  ⚠ vendor-celery service not found"
systemctl enable vendor-celery-beat 2>/dev/null || echo "  ⚠ vendor-celery-beat service not found"
echo "  ✓ Services enabled"

# 5. Optimize system limits
echo "[5/6] Optimizing system limits..."
cat >> /etc/security/limits.conf << 'EOF'

# Vendor Assessment - Performance limits
ubuntu soft nofile 65536
ubuntu hard nofile 65536
ubuntu soft nproc 4096
ubuntu hard nproc 4096
www-data soft nofile 65536
www-data hard nofile 65536
EOF
echo "  ✓ System limits configured"

# 6. Restart all services
echo "[6/6] Restarting services..."
su - ubuntu -c "cd $BASE_DIR && bash restart_server.sh"

echo ""
echo "============================================="
echo "  ✅ Optimizations Applied Successfully!"
echo "============================================="
echo ""
echo "Summary of changes:"
echo "  - Nginx: Gzip compression, rate limiting, connection pooling"
echo "  - Gunicorn: Optimized workers, max-requests, keepalive"
echo "  - Systemd: Auto-restart services on failure/reboot"
echo "  - Health: /health/ and /ready/ endpoints added"
echo ""
echo "To verify:"
echo "  curl -s https://cxoc-vendor.com/health/ | python3 -m json.tool"
echo ""

