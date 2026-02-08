#!/bin/bash
# Script to copy favicon to staticfiles directory

cd /home/ubuntu/Vendor-Assessment/Project-Vendor

# Create directory if it doesn't exist
sudo mkdir -p staticfiles/images

# Copy favicon
sudo cp static/images/favicon.ico staticfiles/images/favicon.ico

# Set proper ownership
sudo chown www-data:www-data staticfiles/images/favicon.ico

# Verify
if [ -f staticfiles/images/favicon.ico ]; then
    echo "✅ Favicon copied successfully!"
    ls -lh staticfiles/images/favicon.ico
else
    echo "❌ Failed to copy favicon"
    exit 1
fi

