#!/bin/bash
# Download and configure Ollama model
# This script should be run after Ollama is installed

set -e

MODEL=${1:-"llama3.1:8b"}  # Default to llama3.1:8b, can pass mistral:7b as argument

echo "Setting up Ollama model: $MODEL"

# Check if Ollama is running
if ! curl -s http://localhost:11434/api/tags > /dev/null; then
    echo "Error: Ollama is not running. Please start it first:"
    echo "  sudo systemctl start ollama"
    exit 1
fi

echo "Downloading model: $MODEL"
echo "This may take several minutes depending on your internet connection..."

# Pull the model
ollama pull $MODEL

# Verify model is available
if ollama list | grep -q "$MODEL"; then
    echo "✓ Model $MODEL is installed and ready"
    echo ""
    echo "Available models:"
    ollama list
else
    echo "✗ Failed to install model $MODEL"
    exit 1
fi

echo ""
echo "Model setup completed successfully!"
echo "You can now use the AI template generator feature."

