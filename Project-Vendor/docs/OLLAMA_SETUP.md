# Ollama Setup Guide for AI Template Generator

This guide explains how to set up Ollama on the production server for the AI Template Generator feature.

## Prerequisites

- Linux server (Ubuntu/Debian recommended)
- Root/sudo access
- At least 8GB RAM (16GB recommended for llama3.1:8b)
- At least 10GB free disk space for models

## Installation Steps

### Step 1: Install Ollama

Run the installation script with sudo:

```bash
cd /home/ubuntu/Vendor-Assessment/Project-Vendor
sudo bash scripts/install_ollama.sh
```

Or install manually:

```bash
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl start ollama
sudo systemctl enable ollama
```

### Step 2: Download and Configure Model

Choose one of these models:

**Option A: Llama 3.1 8B (Recommended - Good balance of quality and speed)**
```bash
ollama pull llama3.1:8b
```

**Option B: Mistral 7B (Faster, smaller)**
```bash
ollama pull mistral:7b
```

Or use the setup script:

```bash
bash scripts/setup_ollama_model.sh llama3.1:8b
# or
bash scripts/setup_ollama_model.sh mistral:7b
```

### Step 3: Verify Installation

Test that Ollama is working:

```bash
bash scripts/test_ollama.sh
```

Or test manually:

```bash
# Check service status
sudo systemctl status ollama

# Test API
curl http://localhost:11434/api/tags

# List models
ollama list

# Test model (optional)
ollama run llama3.1:8b "Hello, are you working?"
```

## Systemd Service Management

The official Ollama installer should create a systemd service automatically. If not, you can create one manually.

### Service Commands

```bash
# Start Ollama
sudo systemctl start ollama

# Stop Ollama
sudo systemctl stop ollama

# Restart Ollama
sudo systemctl restart ollama

# Enable auto-start on boot
sudo systemctl enable ollama

# Check status
sudo systemctl status ollama

# View logs
sudo journalctl -u ollama -f
```

## Configuration

### Environment Variables

Ollama can be configured via environment variables in the systemd service file:

- `OLLAMA_HOST`: Host and port (default: `0.0.0.0:11434`)
- `OLLAMA_MODELS`: Path to models directory (default: `~/.ollama/models`)

### Django Settings

The Django application is configured via `config/settings.py`:

```python
OLLAMA_BASE_URL = 'http://localhost:11434'
OLLAMA_MODEL = 'llama3.1:8b'  # or 'mistral:7b'
AI_TEMPLATE_GENERATOR_ENABLED = True
```

You can override these in your `.env` file:

```bash
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
AI_TEMPLATE_GENERATOR_ENABLED=True
```

## Testing the AI Template Generator

### 1. Test Ollama Connection

```bash
bash scripts/test_ollama.sh
```

### 2. Test Django API Endpoint

Make sure:
- Django server is running
- You have a valid authentication token
- At least one vendor exists in the database

Then test via curl:

```bash
curl -X POST http://localhost:8000/api/ai-chatbot/generate-template/ \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "vendor_id": 1,
    "framework": "iso27001",
    "category": "information_security",
    "additional_context": "Test generation"
  }'
```

Or use the web interface:
1. Navigate to `/dashboard/templates/`
2. Click "Generate with AI" button
3. Fill in the form and generate

## Monitoring and Logs

### Ollama Logs

```bash
# View real-time logs
sudo journalctl -u ollama -f

# View recent logs
sudo journalctl -u ollama -n 100

# View logs from today
sudo journalctl -u ollama --since today
```

### Django Logs

Django logs for AI chatbot are in:
- Console output (if running in terminal)
- `logs/django.log` (if file logging is enabled)

Check for errors:

```bash
tail -f logs/django.log | grep ai_chatbot
```

### Health Checks

Check if Ollama is responding:

```bash
# Check API
curl http://localhost:11434/api/tags

# Check service
systemctl is-active ollama
```

## Troubleshooting

### Ollama Service Won't Start

1. Check logs:
   ```bash
   sudo journalctl -u ollama -n 50
   ```

2. Check if port 11434 is in use:
   ```bash
   sudo netstat -tulpn | grep 11434
   ```

3. Restart service:
   ```bash
   sudo systemctl restart ollama
   ```

### Model Not Found

1. List installed models:
   ```bash
   ollama list
   ```

2. Pull the model again:
   ```bash
   ollama pull llama3.1:8b
   ```

3. Check disk space:
   ```bash
   df -h
   ```

### Connection Errors from Django

1. Verify Ollama is running:
   ```bash
   curl http://localhost:11434/api/tags
   ```

2. Check Django settings:
   - `OLLAMA_BASE_URL` should be `http://localhost:11434`
   - `AI_TEMPLATE_GENERATOR_ENABLED` should be `True`

3. Check Django logs for connection errors

### Slow Generation Times

- Model size: Larger models (8B+) take longer but produce better results
- Server resources: Ensure adequate RAM and CPU
- Expected time: 30-60 seconds for template generation is normal

### Out of Memory Errors

- Reduce model size (use mistral:7b instead of llama3.1:8b)
- Increase server RAM
- Close other applications using memory

## Performance Optimization

### For Production

1. **Use a smaller model** if speed is critical:
   ```bash
   ollama pull mistral:7b
   ```
   Then update `OLLAMA_MODEL=mistral:7b` in `.env`

2. **Monitor resource usage**:
   ```bash
   # Monitor CPU and memory
   htop
   
   # Monitor Ollama specifically
   ps aux | grep ollama
   ```

3. **Set up log rotation** for Ollama logs (already configured in systemd)

## Security Considerations

- Ollama runs on localhost by default (not exposed externally)
- The Django app connects to Ollama via localhost
- No external API keys or credentials needed
- All data stays on-premise

## Maintenance

### Update Ollama

```bash
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl restart ollama
```

### Update Models

```bash
ollama pull llama3.1:8b  # Re-downloads if newer version available
```

### Backup Models

Models are stored in `~/.ollama/models/` (or `/usr/share/ollama/models/`)

```bash
# Backup models directory
tar -czf ollama-models-backup.tar.gz ~/.ollama/models/
```

## Support

For issues:
1. Check logs (Ollama and Django)
2. Verify service status
3. Test Ollama API directly
4. Check Django settings configuration

