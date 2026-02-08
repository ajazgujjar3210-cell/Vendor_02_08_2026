#!/bin/bash
# Script to add favicon location block to Nginx configuration

NGINX_CONFIG="/etc/nginx/sites-available/vendor-assessment"
BACKUP_FILE="${NGINX_CONFIG}.backup.$(date +%Y%m%d_%H%M%S)"

echo "=========================================="
echo "  Adding Favicon Location to Nginx"
echo "=========================================="
echo ""

# Check if config file exists
if [ ! -f "$NGINX_CONFIG" ]; then
    echo "❌ Nginx config file not found: $NGINX_CONFIG"
    exit 1
fi

# Check if favicon location already exists
if sudo grep -q "location = /favicon.ico" "$NGINX_CONFIG"; then
    echo "✅ Favicon location block already exists in Nginx config"
    exit 0
fi

# Create backup
echo "Step 1: Creating backup..."
sudo cp "$NGINX_CONFIG" "$BACKUP_FILE"
echo "✅ Backup created: $BACKUP_FILE"

# Find the static files location block
STATIC_LINE=$(sudo grep -n "location /static/" "$NGINX_CONFIG" | head -1 | cut -d: -f1)

if [ -z "$STATIC_LINE" ]; then
    echo "❌ Could not find 'location /static/' block in Nginx config"
    exit 1
fi

echo "Step 2: Adding favicon location block before static files block (line $STATIC_LINE)..."

# Create temporary file with favicon location
TEMP_FILE=$(mktemp)
sudo sed "${STATIC_LINE}i\\
    # Favicon\\
    location = /favicon.ico {\\
        alias /home/ubuntu/Vendor-Assessment/Project-Vendor/staticfiles/images/favicon.ico;\\
        access_log off;\\
        log_not_found off;\\
        expires 1d;\\
        add_header Cache-Control \"public, immutable\";\\
    }\\
" "$NGINX_CONFIG" > "$TEMP_FILE"

# Replace original file
sudo mv "$TEMP_FILE" "$NGINX_CONFIG"

echo "✅ Favicon location block added"

# Test Nginx configuration
echo ""
echo "Step 3: Testing Nginx configuration..."
if sudo nginx -t; then
    echo "✅ Nginx configuration is valid"
    
    # Reload Nginx
    echo ""
    echo "Step 4: Reloading Nginx..."
    sudo systemctl reload nginx
    echo "✅ Nginx reloaded successfully"
else
    echo "❌ Nginx configuration test failed!"
    echo "   Restoring backup..."
    sudo mv "$BACKUP_FILE" "$NGINX_CONFIG"
    exit 1
fi

echo ""
echo "=========================================="
echo "  ✅ Favicon Location Added!"
echo "=========================================="
echo ""
echo "Test the favicon:"
echo "  curl -I https://www.cxoc-vendor.com/favicon.ico"
echo ""

