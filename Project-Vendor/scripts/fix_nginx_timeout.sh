#!/bin/bash
# Fix Nginx timeout for AI generation endpoint

echo "Updating Nginx configuration for AI generation timeout..."

# Copy updated config
sudo cp /home/ubuntu/Vendor-Assessment/Project-Vendor/config/nginx-optimized.conf /etc/nginx/sites-available/vendor-assessment

# Test nginx config
if sudo nginx -t; then
    echo "✅ Nginx configuration is valid"
    # Reload nginx
    sudo systemctl reload nginx
    echo "✅ Nginx reloaded successfully"
    echo ""
    echo "Nginx timeout for /api/ai-chatbot/ is now set to 360 seconds (6 minutes)"
else
    echo "❌ Nginx configuration test failed!"
    exit 1
fi

