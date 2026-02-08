#!/bin/bash

# Fix Static Files Permissions for Nginx
# This script fixes file ownership and permissions for static files

set -e

echo "=========================================="
echo "  Fixing Static Files Permissions"
echo "=========================================="
echo ""

cd /home/ubuntu/Vendor-Assessment/Project-Vendor

# Collect static files first
echo "Step 1: Collecting static files..."
source venv/bin/activate
python3 manage.py collectstatic --noinput

# Fix ownership (nginx runs as www-data)
echo ""
echo "Step 2: Fixing file ownership (requires sudo password)..."
sudo chown -R www-data:www-data /home/ubuntu/Vendor-Assessment/Project-Vendor/staticfiles/
sudo chown -R www-data:www-data /home/ubuntu/Vendor-Assessment/Project-Vendor/media/

# Fix permissions
echo ""
echo "Step 3: Setting proper permissions..."
sudo chmod -R 755 /home/ubuntu/Vendor-Assessment/Project-Vendor/staticfiles/
sudo chmod -R 755 /home/ubuntu/Vendor-Assessment/Project-Vendor/media/

# Also fix source static directory permissions
echo ""
echo "Step 4: Fixing source static directory permissions..."
sudo chmod -R 755 /home/ubuntu/Vendor-Assessment/Project-Vendor/static/
sudo chmod 644 /home/ubuntu/Vendor-Assessment/Project-Vendor/static/css/output.css

# Test nginx config
echo ""
echo "Step 5: Testing nginx configuration..."
if sudo nginx -t; then
    echo "✅ Nginx configuration is valid"
    
    # Reload nginx
    echo ""
    echo "Step 6: Reloading nginx..."
    sudo systemctl reload nginx
    echo "✅ Nginx reloaded successfully"
else
    echo "❌ Nginx configuration test failed!"
    exit 1
fi

# Verify ownership
echo ""
echo "Step 7: Verifying file ownership and permissions..."
echo "Staticfiles directory:"
ls -ld /home/ubuntu/Vendor-Assessment/Project-Vendor/staticfiles/
echo ""
echo "CSS file:"
ls -la /home/ubuntu/Vendor-Assessment/Project-Vendor/staticfiles/css/output.css

echo ""
echo "=========================================="
echo "  ✅ Permissions Fixed!"
echo "=========================================="
echo ""
echo "Static files should now be accessible by nginx."
echo "Please test your application in the browser."
