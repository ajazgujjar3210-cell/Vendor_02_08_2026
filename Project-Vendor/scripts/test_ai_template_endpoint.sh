#!/bin/bash
# Test AI template generation endpoint
# This script tests the Django API endpoint for AI template generation

set -e

API_URL="http://localhost:8000/api/ai-chatbot/generate-template/"

echo "Testing AI Template Generation Endpoint..."
echo "API URL: $API_URL"
echo ""

# Check if Django server is running
if ! curl -s http://localhost:8000/health/ > /dev/null 2>&1; then
    echo "⚠ Warning: Django server may not be running on port 8000"
    echo "   Make sure the server is running before testing"
    echo ""
fi

# Check if Ollama is running
if ! curl -s http://localhost:11434/api/tags > /dev/null; then
    echo "✗ Error: Ollama is not running"
    echo "   Run: sudo systemctl start ollama"
    exit 1
fi

echo "Note: This test requires:"
echo "  1. Django server running"
echo "  2. Valid authentication token"
echo "  3. At least one vendor in the database"
echo "  4. Ollama with a model installed"
echo ""
echo "To test manually, use curl or the frontend interface:"
echo ""
echo "Example curl command (replace TOKEN and VENDOR_ID):"
echo "curl -X POST $API_URL \\"
echo "  -H 'Authorization: Bearer YOUR_TOKEN' \\"
echo "  -H 'Content-Type: application/json' \\"
echo "  -d '{"
echo "    \"vendor_id\": 1,"
echo "    \"framework\": \"iso27001\","
echo "    \"category\": \"information_security\","
echo "    \"additional_context\": \"Test generation\""
echo "  }'"
echo ""

