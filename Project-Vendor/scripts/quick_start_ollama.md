# Quick Start: Ollama Installation

## Option 1: Automated Installation (Recommended)

Run with sudo:

```bash
cd /home/ubuntu/Vendor-Assessment/Project-Vendor
sudo bash scripts/setup_ollama_complete.sh
```

This will:
1. Install Ollama
2. Start the service
3. Download llama3.1:8b model
4. Verify everything works

## Option 2: Manual Installation

### Step 1: Install Ollama

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

### Step 2: Start Service

```bash
sudo systemctl start ollama
sudo systemctl enable ollama
```

### Step 3: Download Model

```bash
ollama pull llama3.1:8b
```

### Step 4: Verify

```bash
# Check service
sudo systemctl status ollama

# Test API
curl http://localhost:11434/api/tags

# List models
ollama list
```

## Option 3: User-Space Installation (No Sudo)

If you don't have sudo access:

1. Download Ollama binary:
```bash
cd ~
curl -L https://ollama.com/download/ollama-linux-amd64 -o ollama
chmod +x ollama
```

2. Run Ollama manually:
```bash
./ollama serve
```

3. In another terminal, download model:
```bash
export OLLAMA_HOST=http://localhost:11434
./ollama pull llama3.1:8b
```

Note: This requires keeping the `ollama serve` process running.

## Testing

After installation, test with:

```bash
bash scripts/test_ollama.sh
bash scripts/monitor_ollama.sh
```

## Configuration

Update your `.env` file:

```bash
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
AI_TEMPLATE_GENERATOR_ENABLED=True
```

Then restart Django server.

