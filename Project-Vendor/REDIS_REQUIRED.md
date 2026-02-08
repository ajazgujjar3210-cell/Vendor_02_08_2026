# ⚠️ Redis is Required for Celery

## Current Issue

Your logs show:
```
ERROR redis on_connection_error 391 Connection to Redis lost: Retry (0/20) now.
```

**Celery requires Redis** to work. Without Redis:
- ❌ Background tasks won't work (security scans, emails, etc.)
- ❌ Task queue will fail
- ❌ Celery worker will keep retrying and logging errors

## Quick Fix Options

### Option 1: Use Docker Just for Redis (Recommended - Easiest)

Even though you want to run without Docker, Redis is essential. You can run **only Redis** in Docker:

```powershell
cd a:\Vendor-Assessment\Project-Vendor
docker compose up -d redis
```

This starts only Redis, everything else runs natively.

### Option 2: Install Memurai (Windows Native Redis)

1. Download: https://www.memurai.com/get-memurai
2. Install the free developer edition
3. It runs as a Windows service automatically
4. Restart your services: `vs`

### Option 3: Install Redis in WSL2

If you have WSL2 with a Linux distribution:

```bash
# In WSL2 terminal
sudo apt update
sudo apt install redis-server -y
sudo service redis-server start
```

Then configure it to start on boot:
```bash
sudo systemctl enable redis-server
```

### Option 4: Use Chocolatey

```powershell
choco install redis-64 -y
redis-server
```

## Verify Redis is Running

After starting Redis, verify it works:

```powershell
cd a:\Vendor-Assessment\Project-Vendor
.\venv\Scripts\python.exe -c "import redis; r = redis.Redis(host='localhost', port=6379, db=0, socket_connect_timeout=2); print('✓ Redis OK' if r.ping() else '✗ Redis FAILED')"
```

## After Starting Redis

1. **Restart Celery Worker and Beat:**
   - Stop current services: `.\stop_services.ps1`
   - Start again: `vs`

2. **Check Logs:**
   - Redis connection errors should stop
   - Celery tasks should work

## Why Redis is Required

- **Celery Broker**: Needs Redis to queue tasks
- **Celery Results**: Needs Redis to store task results
- **Caching**: Django cache uses Redis (though we added fallback)
- **Background Tasks**: Security scans, emails, notifications all use Celery

## Temporary Workaround (Not Recommended)

If you absolutely cannot run Redis, you can disable Celery tasks, but this will break:
- Security scanning
- Async email sending
- Background notifications
- Scheduled tasks

**Not recommended for production use.**



