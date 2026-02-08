#!/bin/bash
# Simple script to add favicon location to Nginx

NGINX_CONFIG="/etc/nginx/sites-available/vendor-assessment"
BACKUP_FILE="${NGINX_CONFIG}.backup.$(date +%Y%m%d_%H%M%S)"

echo "=========================================="
echo "  Adding Favicon Location to Nginx"
echo "=========================================="
echo ""

# Check if config exists
if [ ! -f "$NGINX_CONFIG" ]; then
    echo "❌ Nginx config not found: $NGINX_CONFIG"
    exit 1
fi

# Check if already exists
if sudo grep -q "location = /favicon.ico" "$NGINX_CONFIG"; then
    echo "✅ Favicon location already exists"
    exit 0
fi

# Create backup
echo "Step 1: Creating backup..."
sudo cp "$NGINX_CONFIG" "$BACKUP_FILE"
echo "✅ Backup: $BACKUP_FILE"

# Find line number of "location /static/"
STATIC_LINE=$(sudo grep -n "location /static/" "$NGINX_CONFIG" | head -1 | cut -d: -f1)

if [ -z "$STATIC_LINE" ]; then
    echo "❌ Could not find 'location /static/' block"
    exit 1
fi

echo "Step 2: Adding favicon location before line $STATIC_LINE..."

# Create the favicon block to insert
FAVICON_BLOCK="    # Favicon
    location = /favicon.ico {
        alias /home/ubuntu/Vendor-Assessment/Project-Vendor/staticfiles/images/favicon.ico;
        access_log off;
        log_not_found off;
        expires 1d;
        add_header Cache-Control \"public, immutable\";
    }
"

# Use Python to insert the block (more reliable than sed for multi-line)
sudo python3 << EOF
with open('$NGINX_CONFIG', 'r') as f:
    lines = f.readlines()

# Insert before static location block
insert_line = $STATIC_LINE - 1  # Python is 0-indexed, but we want to insert before the line
favicon_lines = '''$FAVICON_BLOCK'''.split('\n')

# Insert the favicon block
for i, line in enumerate(favicon_lines):
    if line.strip():  # Skip empty lines
        lines.insert(insert_line + i, line + '\n')

with open('$NGINX_CONFIG', 'w') as f:
    f.writelines(lines)
EOF

if [ $? -eq 0 ]; then
    echo "✅ Favicon location block added"
else
    echo "❌ Failed to add favicon block"
    sudo mv "$BACKUP_FILE" "$NGINX_CONFIG"
    exit 1
fi

# Test and reload
echo ""
echo "Step 3: Testing Nginx configuration..."
if sudo nginx -t 2>&1; then
    echo ""
    echo "Step 4: Reloading Nginx..."
    sudo systemctl reload nginx
    echo "✅ Nginx reloaded"
    echo ""
    echo "=========================================="
    echo "  ✅ Done! Test with:"
    echo "  curl -I https://www.cxoc-vendor.com/favicon.ico"
    echo "=========================================="
else
    echo "❌ Nginx config test failed! Restoring backup..."
    sudo mv "$BACKUP_FILE" "$NGINX_CONFIG"
    exit 1
fi

