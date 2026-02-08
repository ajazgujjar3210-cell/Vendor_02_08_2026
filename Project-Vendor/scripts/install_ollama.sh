#!/bin/bash
# Install Ollama on Linux
# This script should be run with sudo privileges

set -e

echo "Installing Ollama..."

# Download and install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Start Ollama service
systemctl start ollama
systemctl enable ollama

# Wait for Ollama to start
sleep 3

# Check if Ollama is running
if systemctl is-active --quiet ollama; then
    echo "✓ Ollama service is running"
else
    echo "✗ Failed to start Ollama service"
    exit 1
fi

# Verify Ollama is accessible
if curl -s http://localhost:11434/api/tags > /dev/null; then
    echo "✓ Ollama API is accessible"
else
    echo "✗ Ollama API is not accessible"
    exit 1
fi

echo "Ollama installation completed successfully!"

