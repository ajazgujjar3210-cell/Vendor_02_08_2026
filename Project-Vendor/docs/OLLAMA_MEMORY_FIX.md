# Ollama Memory Issue - Resolution

## Issue
AI template generation was failing with:
```
500 Server Error: Internal Server Error for url: http://localhost:11434/api/generate
Error: model requires more system memory (4.8 GiB) than is available (4.0 GiB)
```

## Root Cause
- System has 7.7GB total RAM
- Only 4.0GB available (other processes using memory)
- llama3.1:8b model requires 4.8GB
- mistral:7b model requires 4.5GB
- Both exceed available memory

## Solution Applied

### 1. Switched to Smaller Model
- Changed from `llama3.1:8b` to `llama3.2:3b`
- llama3.2:3b requires ~2GB RAM (fits in available memory)
- Updated `.env`: `OLLAMA_MODEL=llama3.2:3b`

### 2. Optimized Prompt
- Reduced reference questions from 20 to 10
- Reduced `num_predict` from 4000 to 3000
- This reduces memory usage during generation

### 3. Improved Error Handling
- Added specific error message for memory issues
- Better user feedback when memory problems occur

## Current Configuration

```bash
# .env file
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
AI_TEMPLATE_GENERATOR_ENABLED=True
```

## Model Comparison

| Model | Size | RAM Required | Quality | Speed |
|-------|------|--------------|---------|-------|
| llama3.1:8b | 4.9GB | 4.8GB | High | Medium |
| mistral:7b | 4.4GB | 4.5GB | High | Fast |
| llama3.2:3b | 2.0GB | ~2GB | Good | Fast |

## If You Need Better Quality

If you have more RAM available in the future:

1. **Free up memory:**
   ```bash
   # Check what's using memory
   ps aux --sort=-%mem | head -10
   
   # Stop unnecessary services
   # Restart with more available memory
   ```

2. **Switch back to larger model:**
   ```bash
   # Update .env
   OLLAMA_MODEL=llama3.1:8b  # or mistral:7b
   
   # Restart Django
   bash restart_server.sh
   ```

## Testing

Test the AI generation:
1. Go to `/dashboard/templates/`
2. Click "Generate with AI"
3. Fill the form and generate

The generation should now work with llama3.2:3b.

## Monitoring

Check memory usage:
```bash
free -h
ps aux --sort=-%mem | head -10
```

Check Ollama status:
```bash
sudo systemctl status ollama
ollama list
```

