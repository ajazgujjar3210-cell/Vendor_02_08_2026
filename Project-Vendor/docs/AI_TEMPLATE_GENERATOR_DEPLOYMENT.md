# AI Template Generator - Deployment Checklist

This document provides a step-by-step checklist for deploying the AI Template Generator feature.

## Pre-Deployment Checklist

- [ ] Server has at least 8GB RAM (16GB recommended)
- [ ] At least 10GB free disk space for models
- [ ] Root/sudo access available
- [ ] Django application is running
- [ ] Database has vendors and reference questions

## Deployment Steps

### 1. Install Ollama

**Option A: Automated (Recommended)**
```bash
cd /home/ubuntu/Vendor-Assessment/Project-Vendor
sudo bash scripts/setup_ollama_complete.sh
```

**Option B: Manual**
```bash
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl start ollama
sudo systemctl enable ollama
```

**Verification:**
```bash
sudo systemctl status ollama
curl http://localhost:11434/api/tags
```

### 2. Download Model

Choose one model:

**Llama 3.1 8B (Recommended - Better quality)**
```bash
ollama pull llama3.1:8b
```

**Mistral 7B (Faster, smaller)**
```bash
ollama pull mistral:7b
```

**Verification:**
```bash
ollama list
```

### 3. Configure Django Settings

Update `.env` file:

```bash
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
AI_TEMPLATE_GENERATOR_ENABLED=True
```

Or verify `config/settings.py` has:
```python
OLLAMA_BASE_URL = config('OLLAMA_BASE_URL', default='http://localhost:11434')
OLLAMA_MODEL = config('OLLAMA_MODEL', default='llama3.1:8b')
AI_TEMPLATE_GENERATOR_ENABLED = config('AI_TEMPLATE_GENERATOR_ENABLED', default=True, cast=bool)
```

### 4. Restart Django Server

```bash
# If using systemd
sudo systemctl restart gunicorn  # or your Django service name

# If running manually
# Stop and restart your Django process
```

### 5. Test Installation

**Test Ollama:**
```bash
bash scripts/test_ollama.sh
```

**Test API Endpoint:**
```bash
# Get authentication token first, then:
curl -X POST http://localhost:8000/api/ai-chatbot/generate-template/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "vendor_id": 1,
    "framework": "iso27001",
    "category": "information_security"
  }'
```

**Test Web Interface:**
1. Navigate to `/dashboard/templates/`
2. Click "Generate with AI" button
3. Fill form and generate template

### 6. Monitor Service

**Check Status:**
```bash
bash scripts/monitor_ollama.sh
```

**View Logs:**
```bash
# Ollama logs
sudo journalctl -u ollama -f

# Django logs
tail -f logs/django.log | grep ai_chatbot
```

## Post-Deployment Verification

- [ ] Ollama service is running
- [ ] Model is downloaded and accessible
- [ ] Django can connect to Ollama API
- [ ] Web interface shows "Generate with AI" button
- [ ] Template generation works end-to-end
- [ ] Generated templates can be saved
- [ ] Error handling works (test with Ollama stopped)

## Troubleshooting

### Issue: Ollama service won't start

**Solution:**
```bash
# Check logs
sudo journalctl -u ollama -n 50

# Check if port is in use
sudo netstat -tulpn | grep 11434

# Restart service
sudo systemctl restart ollama
```

### Issue: Model not found

**Solution:**
```bash
# List models
ollama list

# Re-download
ollama pull llama3.1:8b
```

### Issue: Django can't connect to Ollama

**Solution:**
1. Verify Ollama is running: `curl http://localhost:11434/api/tags`
2. Check `OLLAMA_BASE_URL` in settings
3. Check Django logs for connection errors
4. Verify firewall isn't blocking localhost

### Issue: Slow generation times

**Expected:** 30-60 seconds is normal for template generation

**Optimization:**
- Use smaller model (mistral:7b)
- Ensure adequate RAM
- Close other resource-intensive processes

### Issue: Out of memory

**Solution:**
- Use smaller model (mistral:7b instead of llama3.1:8b)
- Increase server RAM
- Close other applications

## Maintenance

### Update Ollama

```bash
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl restart ollama
```

### Update Model

```bash
ollama pull llama3.1:8b  # Re-downloads if newer version available
```

### Backup Models

```bash
tar -czf ollama-models-backup.tar.gz ~/.ollama/models/
```

### Monitor Resource Usage

```bash
# CPU and Memory
htop

# Ollama process
ps aux | grep ollama
```

## Security Notes

- Ollama runs on localhost only (not exposed externally)
- No external API keys required
- All data stays on-premise
- Django connects via localhost

## Performance Expectations

- **Model Download:** 5-15 minutes (depending on connection)
- **Template Generation:** 30-60 seconds per template
- **Memory Usage:** 4-8GB for llama3.1:8b, 3-6GB for mistral:7b
- **Disk Space:** ~4.7GB for llama3.1:8b, ~4.1GB for mistral:7b

## Support Resources

- **Ollama Documentation:** https://ollama.com
- **Setup Guide:** `docs/OLLAMA_SETUP.md`
- **Test Scripts:** `scripts/test_ollama.sh`, `scripts/monitor_ollama.sh`
- **Logs:** `sudo journalctl -u ollama -f`

## Quick Reference Commands

```bash
# Service management
sudo systemctl start ollama
sudo systemctl stop ollama
sudo systemctl restart ollama
sudo systemctl status ollama

# Model management
ollama list
ollama pull llama3.1:8b
ollama run llama3.1:8b "Test message"

# Monitoring
bash scripts/monitor_ollama.sh
bash scripts/test_ollama.sh
sudo journalctl -u ollama -f
```

