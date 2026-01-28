#!/bin/bash
# Test Ollama connection and model

set -e

echo "Testing Ollama installation..."

# Test 1: Check if Ollama service is running
echo "1. Checking Ollama service status..."
if systemctl is-active --quiet ollama; then
    echo "   ✓ Ollama service is running"
else
    echo "   ✗ Ollama service is not running"
    echo "   Run: sudo systemctl start ollama"
    exit 1
fi

# Test 2: Check if API is accessible
echo "2. Testing Ollama API..."
if curl -s http://localhost:11434/api/tags > /dev/null; then
    echo "   ✓ Ollama API is accessible"
else
    echo "   ✗ Ollama API is not accessible"
    exit 1
fi

# Test 3: List available models
echo "3. Checking available models..."
MODELS=$(ollama list 2>/dev/null | tail -n +2 | awk '{print $1}' || echo "")
if [ -z "$MODELS" ]; then
    echo "   ⚠ No models installed"
    echo "   Run: ./scripts/setup_ollama_model.sh llama3.1:8b"
else
    echo "   ✓ Available models:"
    echo "$MODELS" | sed 's/^/      - /'
fi

# Test 4: Test model generation (if model is available)
if [ ! -z "$MODELS" ]; then
    MODEL=$(echo "$MODELS" | head -n 1)
    echo "4. Testing model generation with $MODEL..."
    echo "   This may take 10-30 seconds..."
    
    RESPONSE=$(ollama run $MODEL "Say 'OK' if you can read this." 2>&1 | tail -n 1)
    if echo "$RESPONSE" | grep -qi "ok\|yes\|ready"; then
        echo "   ✓ Model is responding correctly"
    else
        echo "   ⚠ Model response: $RESPONSE"
        echo "   (This might be normal - model may need more context)"
    fi
fi

echo ""
echo "Ollama test completed!"

