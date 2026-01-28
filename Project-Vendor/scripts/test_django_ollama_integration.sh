#!/bin/bash
# Test Django integration with Ollama

set -e

echo "=== Django-Ollama Integration Test ==="
echo ""

# Check if Django server is running
echo "1. Checking Django server..."
if curl -s --max-time 2 http://localhost:8000/health/ > /dev/null 2>&1; then
    echo "   ✓ Django server is running"
    DJANGO_RUNNING=true
else
    echo "   ⚠ Django server may not be running on port 8000"
    DJANGO_RUNNING=false
fi

# Check Ollama
echo ""
echo "2. Checking Ollama..."
if curl -s --max-time 2 http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "   ✓ Ollama API is accessible"
    OLLAMA_ACCESSIBLE=true
else
    echo "   ✗ Ollama API is not accessible"
    OLLAMA_ACCESSIBLE=false
fi

# Check .env configuration
echo ""
echo "3. Checking .env configuration..."
if grep -q "OLLAMA_BASE_URL" .env 2>/dev/null; then
    echo "   ✓ OLLAMA_BASE_URL is configured"
    OLLAMA_URL=$(grep "OLLAMA_BASE_URL" .env | cut -d'=' -f2)
    echo "      Value: $OLLAMA_URL"
else
    echo "   ✗ OLLAMA_BASE_URL not found in .env"
fi

if grep -q "OLLAMA_MODEL" .env 2>/dev/null; then
    echo "   ✓ OLLAMA_MODEL is configured"
    OLLAMA_MODEL=$(grep "OLLAMA_MODEL" .env | cut -d'=' -f2)
    echo "      Value: $OLLAMA_MODEL"
else
    echo "   ✗ OLLAMA_MODEL not found in .env"
fi

if grep -q "AI_TEMPLATE_GENERATOR_ENABLED" .env 2>/dev/null; then
    echo "   ✓ AI_TEMPLATE_GENERATOR_ENABLED is configured"
    AI_ENABLED=$(grep "AI_TEMPLATE_GENERATOR_ENABLED" .env | cut -d'=' -f2)
    echo "      Value: $AI_ENABLED"
else
    echo "   ✗ AI_TEMPLATE_GENERATOR_ENABLED not found in .env"
fi

# Check Django settings
echo ""
echo "4. Checking Django configuration..."
if grep -q "ai_chatbot" config/settings.py; then
    echo "   ✓ ai_chatbot app is in INSTALLED_APPS"
else
    echo "   ✗ ai_chatbot app not found in INSTALLED_APPS"
fi

if grep -q "OLLAMA_BASE_URL" config/settings.py; then
    echo "   ✓ Ollama configuration found in settings.py"
else
    echo "   ⚠ Ollama configuration not found in settings.py (may use defaults)"
fi

# Test API endpoint (if Django is running)
echo ""
echo "5. Testing API endpoint..."
if [ "$DJANGO_RUNNING" = true ] && [ "$OLLAMA_ACCESSIBLE" = true ]; then
    echo "   Note: Full API test requires authentication token"
    echo "   To test manually:"
    echo "   curl -X POST http://localhost:8000/api/ai-chatbot/generate-template/ \\"
    echo "     -H 'Authorization: Bearer YOUR_TOKEN' \\"
    echo "     -H 'Content-Type: application/json' \\"
    echo "     -d '{\"vendor_id\": 1, \"framework\": \"iso27001\", \"category\": \"information_security\"}'"
else
    echo "   ⚠ Cannot test API - Django or Ollama not accessible"
fi

echo ""
echo "=== Integration Test Complete ==="
echo ""
echo "Next steps:"
echo "1. Restart Django server to load new .env configuration"
echo "2. Test the web interface at /dashboard/templates/"
echo "3. Click 'Generate with AI' button to test end-to-end"

