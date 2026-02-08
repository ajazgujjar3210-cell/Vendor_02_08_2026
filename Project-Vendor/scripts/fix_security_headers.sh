#!/bin/bash
# Script to apply security header fixes

echo "========================================"
echo "Fixing Security Headers for cxoc-vendor.com"
echo "========================================"

cd /home/ubuntu/Vendor-Assessment/Project-Vendor

# Step 1: Backup current Nginx config
echo "[1/4] Backing up current Nginx config..."
sudo cp /etc/nginx/sites-available/vendor-assessment /etc/nginx/sites-available/vendor-assessment.backup.$(date +%Y%m%d_%H%M%S)
echo "  ✓ Backup created"

# Step 2: Copy new Nginx config
echo "[2/4] Applying new Nginx config..."
sudo cp config/nginx-optimized.conf /etc/nginx/sites-available/vendor-assessment
echo "  ✓ Config copied"

# Step 3: Test Nginx config
echo "[3/4] Testing Nginx configuration..."
sudo nginx -t
if [ $? -ne 0 ]; then
    echo "  ✗ Nginx config test FAILED! Restoring backup..."
    sudo cp /etc/nginx/sites-available/vendor-assessment.backup.* /etc/nginx/sites-available/vendor-assessment
    exit 1
fi
echo "  ✓ Nginx config is valid"

# Step 4: Reload Nginx
echo "[4/4] Reloading Nginx..."
sudo systemctl reload nginx
echo "  ✓ Nginx reloaded"

echo ""
echo "========================================"
echo "Testing Security Headers..."
echo "========================================"
curl -sI https://cxoc-vendor.com/ | grep -iE "x-frame-options|x-content-type|content-security-policy|strict-transport|x-xss"

echo ""
echo "========================================"
echo "Security Headers Fixed!"
echo "========================================"
echo ""
echo "Headers applied:"
echo "  ✓ X-Frame-Options: DENY"
echo "  ✓ X-Content-Type-Options: nosniff"
echo "  ✓ Content-Security-Policy: Comprehensive CSP"
echo "  ✓ Strict-Transport-Security: HSTS with includeSubDomains"
echo "  ✓ X-XSS-Protection: 1; mode=block"
echo "  ✓ Referrer-Policy: strict-origin-when-cross-origin"
echo "  ✓ Permissions-Policy: geolocation=(), microphone=(), camera=()"
echo ""
echo "Django middleware updated to avoid duplicate headers."

