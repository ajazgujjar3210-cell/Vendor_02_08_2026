#!/bin/bash
# Fix duplicate location /static/ blocks in Nginx config

NGINX_CONFIG="/etc/nginx/sites-available/vendor-assessment"
BACKUP_FILE="${NGINX_CONFIG}.backup.$(date +%Y%m%d_%H%M%S)"

echo "=========================================="
echo "  Fixing Duplicate location /static/ Block"
echo "=========================================="
echo ""

# Create backup
echo "Step 1: Creating backup..."
sudo cp "$NGINX_CONFIG" "$BACKUP_FILE"
echo "✅ Backup: $BACKUP_FILE"

# Use Python to fix duplicates
sudo python3 << 'PYTHON_SCRIPT'
import re

config_file = '/etc/nginx/sites-available/vendor-assessment'

with open(config_file, 'r') as f:
    content = f.read()
    lines = content.split('\n')

# Find all location /static/ blocks
static_blocks = []
in_static_block = False
block_start = -1
block_end = -1
indent_level = 0

for i, line in enumerate(lines):
    # Check if this is a location /static/ line
    if re.match(r'\s*location\s+/static/', line):
        if block_start != -1:
            # Found a duplicate - mark the previous one for removal
            static_blocks.append((block_start, block_end))
        block_start = i
        block_end = i
        in_static_block = True
        # Get indent level
        indent_level = len(line) - len(line.lstrip())
    elif in_static_block:
        # Check if we're still in the block (same or less indent)
        current_indent = len(line) - len(line.lstrip()) if line.strip() else indent_level + 1
        if line.strip() and current_indent <= indent_level and not line.strip().startswith('#'):
            # End of block
            block_end = i - 1
            in_static_block = False
        else:
            block_end = i

# If we ended in a block, add it
if in_static_block:
    static_blocks.append((block_start, block_end))

print(f"Found {len(static_blocks)} location /static/ block(s)")

# If we have duplicates, keep only the first one
if len(static_blocks) > 1:
    print(f"⚠️  Found {len(static_blocks)} duplicate blocks!")
    print("Removing duplicates, keeping the first one...")
    
    # Remove duplicates (in reverse order to maintain line numbers)
    for start, end in reversed(static_blocks[1:]):
        print(f"Removing duplicate block at lines {start+1}-{end+1}")
        # Remove the block (including the blank line after if exists)
        del lines[start:end+1]
        # Remove trailing blank line if exists
        if start < len(lines) and not lines[start].strip():
            del lines[start]
    
    # Write back
    with open(config_file, 'w') as f:
        f.write('\n'.join(lines))
    
    print("✅ Duplicates removed")
else:
    print("✅ No duplicates found")

PYTHON_SCRIPT

if [ $? -eq 0 ]; then
    echo ""
    echo "Step 2: Testing Nginx configuration..."
    if sudo nginx -t 2>&1; then
        echo ""
        echo "Step 3: Reloading Nginx..."
        sudo systemctl reload nginx
        echo ""
        echo "=========================================="
        echo "  ✅ Fixed! Nginx reloaded successfully"
        echo "=========================================="
    else
        echo ""
        echo "❌ Nginx config still has errors!"
        echo "Restoring backup..."
        sudo mv "$BACKUP_FILE" "$NGINX_CONFIG"
        echo "Please check the config manually"
        exit 1
    fi
else
    echo "❌ Script failed"
    exit 1
fi

