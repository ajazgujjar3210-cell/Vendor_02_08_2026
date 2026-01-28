# Ollama Timeout Issue - Resolution

## Issue
AI template generation was timing out with:
```
ERROR: Ollama request timed out
Gateway Timeout: /api/ai-chatbot/generate-template/
```

## Root Cause
- Prompt was too long (vendor info, history, 10+ reference questions)
- Generation taking longer than 120 second timeout
- Model (llama3.2:3b) processing large prompts slowly

## Solution Applied

### 1. Increased Timeout
- Changed from 120 seconds to 180 seconds (3 minutes)
- Gives model more time to process

### 2. Optimized Prompt Size
- **Vendor Info**: Condensed from multi-line to single line
- **History**: Condensed to one line with only top 3 assessments
- **Reference Questions**: Reduced from 10 to 5 examples
- **Question Text**: Truncated to 100 characters max
- **Prompt Text**: Shortened instructions

### 3. Reduced Generation Length
- `num_predict`: Reduced from 3000 to 2000 tokens
- Faster generation, still sufficient for 15-20 questions

### 4. Better Error Messages
- More descriptive timeout error messages
- Guidance on what to do if timeout occurs

## Changes Made

**Before:**
- Timeout: 120 seconds
- Reference questions: 10
- Vendor info: Multi-line format
- num_predict: 3000

**After:**
- Timeout: 180 seconds
- Reference questions: 5
- Vendor info: Single line
- num_predict: 2000

## Testing

After restart, test generation:
1. Go to `/dashboard/templates/`
2. Click "Generate with AI"
3. Fill form (keep additional context short if possible)
4. Generate template

Generation should complete within 2-3 minutes now.

## If Timeout Still Occurs

1. **Reduce Additional Context**: Keep it brief
2. **Check System Load**: Ensure server isn't overloaded
3. **Monitor Ollama**: Check if model is processing
4. **Consider Smaller Model**: Already using llama3.2:3b (smallest recommended)

## Monitoring

Check for timeouts:
```bash
tail -f logs/django.log | grep -i timeout
tail -f logs/gunicorn-error.log | grep -i timeout
```

Check Ollama status:
```bash
ps aux | grep ollama
curl http://localhost:11434/api/tags
```

