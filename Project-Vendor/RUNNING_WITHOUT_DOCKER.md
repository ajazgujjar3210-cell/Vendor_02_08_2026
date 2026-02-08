# Running Vendor Assessment Without Docker

Yes, you can run the Vendor Assessment application **without Docker**! The application is already configured to work with native Redis installations.

## What Docker Was Doing

Docker was only used for:
1. **Redis** - Message broker and cache (port 6379)
2. **ZAP** - Security scanner (optional, port 8080)

Everything else (Django, Celery) runs natively on your system.

## Installing Redis Without Docker (Windows)

You have several options:

### Option 1: WSL2 (Recommended for Windows)

If you have Windows Subsystem for Linux (WSL2):

```powershell
# In WSL2 terminal
sudo apt update
sudo apt install redis-server -y
sudo service redis-server start
```

Redis will be accessible from Windows at `localhost:6379`.

### Option 2: Memurai (Native Windows Redis)

Memurai is a Redis-compatible server for Windows:

1. Download from: https://www.memurai.com/get-memurai
2. Install the free developer edition
3. It runs as a Windows service automatically
4. Accessible at `localhost:6379`

### Option 3: Redis via Chocolatey

```powershell
# Install Chocolatey if you don't have it
# Then install Redis
choco install redis-64 -y

# Start Redis
redis-server
```

### Option 4: Manual Redis Build

You can compile Redis for Windows, but this is more complex. See: https://github.com/microsoftarchive/redis/releases

## Quick Setup (Automated)

**Easiest way:** Run the automated setup script:

```powershell
.\setup_redis_native.ps1
```

This script will:
- Detect your system (WSL2, Chocolatey, Memurai)
- Automatically install and configure Redis
- Set it up to start automatically

Then just run:
```powershell
.\start_services.ps1
```

The script will automatically detect that Redis is running natively and skip Docker!

## Using the Start Script Without Docker

The `start_services.ps1` script automatically detects if Redis is running natively and will skip Docker:

```powershell
# Automatic detection (recommended)
.\start_services.ps1

# Or explicitly skip Docker
.\start_services.ps1 -SkipDocker

# Skip both Docker and ZAP
.\start_services.ps1 -SkipDocker -SkipZAP
```

## Manual Redis Management

### Starting Redis Manually

**WSL2:**
```bash
sudo service redis-server start
```

**Memurai:**
- Runs automatically as a Windows service
- Or use Services panel: `services.msc` → find "Memurai"

**Chocolatey Redis:**
```powershell
redis-server
```

### Checking if Redis is Running

```powershell
# Test Redis connection
python -c "import redis; r = redis.Redis(host='localhost', port=6379); print('OK' if r.ping() else 'FAILED')"
```

Or use the Redis CLI:
```powershell
# If you have redis-cli installed
redis-cli ping
# Should return: PONG
```

### Stopping Redis

**WSL2:**
```bash
sudo service redis-server stop
```

**Memurai:**
- Use Services panel or:
```powershell
Stop-Service Memurai
```

**Chocolatey Redis:**
- Press `Ctrl+C` in the terminal where it's running

## What About ZAP?

ZAP (security scanner) is optional. If you don't need security scanning features, you can skip it entirely:

```powershell
.\start_services.ps1 -SkipDocker -SkipZAP
```

If you need ZAP without Docker, you can:
1. Install ZAP Desktop from: https://www.zaproxy.org/download/
2. Configure it to run in daemon mode
3. Update the ZAP URL in your settings if needed

## Configuration

The application is already configured to use `localhost:6379` for Redis on Windows, so no configuration changes are needed!

Your `.env` file can stay the same:
```env
REDIS_HOST=localhost
REDIS_PORT=6379
```

## Benefits of Running Without Docker

✅ **Simpler setup** - No need to install Docker Desktop  
✅ **Lower resource usage** - No Docker daemon overhead  
✅ **Faster startup** - Native services start faster  
✅ **Easier debugging** - Direct access to Redis logs  
✅ **Better Windows integration** - Native Windows services  

## Troubleshooting

### Redis Connection Failed

1. **Check if Redis is running:**
   ```powershell
   # Test connection
   python -c "import redis; r = redis.Redis(host='localhost', port=6379, socket_connect_timeout=2); r.ping()"
   ```

2. **Check if port 6379 is in use:**
   ```powershell
   netstat -ano | findstr :6379
   ```

3. **Check Redis logs:**
   - WSL2: `/var/log/redis/redis-server.log`
   - Memurai: Windows Event Viewer → Applications

### Celery Can't Connect to Redis

Make sure Redis is running **before** starting Celery:
```powershell
# 1. Start Redis first
# 2. Then start services
.\start_services.ps1 -SkipDocker
```

## Summary

**To run without Docker:**
1. Install Redis natively (WSL2, Memurai, or Chocolatey)
2. Start Redis manually or as a service
3. Run: `.\start_services.ps1 -SkipDocker`

That's it! Everything else works the same way.

