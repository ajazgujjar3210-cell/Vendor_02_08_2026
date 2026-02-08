#!/bin/bash
# Complete Ollama setup script
# This script attempts to install and configure Ollama

set -e

echo "=== Ollama Complete Setup ==="
echo ""

# Check if running as root
if [ "$EUID" -eq 0 ]; then
    echo "Running as root - proceeding with installation..."
    RUN_AS_ROOT=true
else
    echo "Not running as root - will attempt user-space installation..."
    RUN_AS_ROOT=false
fi

# Step 1: Install Ollama
echo ""
echo "Step 1: Installing Ollama..."
if [ "$RUN_AS_ROOT" = true ]; then
    curl -fsSL https://ollama.com/install.sh | sh
else
    echo "Please run with sudo to install Ollama system-wide:"
    echo "  sudo bash scripts/setup_ollama_complete.sh"
    echo ""
    echo "Or install manually:"
    echo "  curl -fsSL https://ollama.com/install.sh | sh"
    exit 1
fi

# Step 2: Start and enable service
echo ""
echo "Step 2: Starting Ollama service..."
systemctl start ollama
systemctl enable ollama

# Wait for service to start
echo "Waiting for Ollama to start..."
sleep 5

# Step 3: Verify service is running
echo ""
echo "Step 3: Verifying installation..."
if systemctl is-active --quiet ollama; then
    echo "✓ Ollama service is running"
else
    echo "✗ Failed to start Ollama service"
    exit 1
fi

# Step 4: Test API
echo ""
echo "Step 4: Testing API..."
if curl -s http://localhost:11434/api/tags > /dev/null; then
    echo "✓ Ollama API is accessible"
else
    echo "✗ Ollama API is not accessible"
    exit 1
fi

# Step 5: Download model
echo ""
echo "Step 5: Downloading model (llama3.1:8b)..."
echo "This may take 10-30 minutes depending on your internet connection..."
ollama pull llama3.1:8b

# Step 6: Verify model
echo ""
echo "Step 6: Verifying model installation..."
if ollama list | grep -q "llama3.1:8b"; then
    echo "✓ Model llama3.1:8b is installed"
else
    echo "✗ Model installation failed"
    exit 1
fi

# Step 7: Test model
echo ""
echo "Step 7: Testing model..."
echo "Running a quick test..."
TEST_RESPONSE=$(ollama run llama3.1:8b "Say OK" 2>&1 | tail -n 1 || echo "")
if echo "$TEST_RESPONSE" | grep -qi "ok\|yes"; then
    echo "✓ Model is responding"
else
    echo "⚠ Model test completed (response may vary)"
fi

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Ollama is now installed and configured!"
echo ""
echo "Next steps:"
echo "1. Update your .env file with:"
echo "   OLLAMA_BASE_URL=http://localhost:11434"
echo "   OLLAMA_MODEL=llama3.1:8b"
echo "   AI_TEMPLATE_GENERATOR_ENABLED=True"
echo ""
echo "2. Restart your Django server"
echo ""
echo "3. Test the AI template generator in the web interface"

