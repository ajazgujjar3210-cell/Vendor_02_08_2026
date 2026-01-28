# ZAP Auto-Restart & Monitoring Setup

## Overview

This solution ensures ZAP is always running and accessible for security scans. It includes:

1. **Automatic Health Checks** - Before every scan
2. **Auto-Restart** - If ZAP is down or hung
3. **Hung Process Cleanup** - Removes stuck processes
4. **Monitoring Script** - Optional cron job for continuous monitoring

## How It Works

### 1. Pre-Scan Health Check
When a scan starts, the system automatically:
- Checks if ZAP is accessible
- Cleans up any hung processes
- Starts ZAP if it's not running
- Waits for ZAP to become ready before scanning

### 2. Robust Start Script (`start_zap.sh`)
- Checks if ZAP is already running and healthy
- Cleans up hung processes on port 8080
- Starts ZAP with proper configuration
- Verifies ZAP is accessible before completing

### 3. Health Check Script (`ensure_zap_running.sh`)
- Comprehensive health check
- Automatic cleanup of hung processes
- Smart restart logic
- Can be called manually or by the scanner

### 4. Monitoring Script (`monitor_zap.sh`) - Optional
- Runs periodically (via cron)
- Checks ZAP health every 5 minutes
- Auto-restarts if ZAP is down
- Logs all actions

## Setup Instructions

### Automatic (Recommended)
No setup needed! The system automatically ensures ZAP is running before each scan.

### Optional: Enable Continuous Monitoring

Add to crontab for automatic monitoring every 5 minutes:

```bash
crontab -e
```

Add this line:
```
*/5 * * * * /home/ubuntu/Vendor-Assessment/Project-Vendor/scripts/monitor_zap.sh
```

Or for every 10 minutes:
```
*/10 * * * * /home/ubuntu/Vendor-Assessment/Project-Vendor/scripts/monitor_zap.sh
```

## Manual Commands

### Check ZAP Status
```bash
cd /home/ubuntu/Vendor-Assessment/Project-Vendor
bash scripts/ensure_zap_running.sh
```

### Start ZAP Manually
```bash
cd /home/ubuntu/Vendor-Assessment/Project-Vendor
bash start_zap.sh
```

### Check ZAP Health
```bash
curl http://localhost:8080/JSON/core/view/version/
```

### View Monitoring Logs
```bash
tail -f /tmp/zap_monitor.log
```

### View ZAP Logs
```bash
tail -f /tmp/zap.log
```

## Troubleshooting

### ZAP Not Starting
1. Check if port 8080 is free:
   ```bash
   ss -tlnp | grep :8080
   ```

2. Check ZAP installation:
   ```bash
   ls -la ~/zap/zap.sh
   # or
   ls -la /opt/zap/zap.sh
   ```

3. Check logs:
   ```bash
   tail -50 /tmp/zap.log
   ```

### ZAP Keeps Crashing
1. Check system resources:
   ```bash
   free -h
   df -h
   ```

2. Check Java version:
   ```bash
   java -version
   ```

3. Increase ZAP memory (edit start_zap.sh):
   ```bash
   -Xmx3072m  # Instead of 1977m
   ```

### Hung Processes
The system automatically cleans up hung processes, but you can manually kill them:

```bash
# Find processes on port 8080
ss -tlnp | grep :8080

# Kill specific PID
kill -9 <PID>

# Or use the cleanup script
cd /home/ubuntu/Vendor-Assessment/Project-Vendor
bash scripts/ensure_zap_running.sh
```

## Features

✅ **Automatic Health Checks** - Before every scan
✅ **Auto-Restart** - If ZAP is down
✅ **Hung Process Cleanup** - Removes stuck processes  
✅ **Smart Detection** - Checks if process exists AND is responding
✅ **Retry Logic** - Multiple attempts with delays
✅ **Silent Failures** - Doesn't break scans if ZAP unavailable
✅ **Comprehensive Logging** - All actions logged

## Files

- `start_zap.sh` - Enhanced start script with hung process cleanup
- `scripts/ensure_zap_running.sh` - Robust health check and restart script
- `scripts/monitor_zap.sh` - Cron monitoring script
- `security_scans/scanners/zap_scanner.py` - Updated scanner with auto-restart

## Notes

- ZAP will automatically start before each scan if it's not running
- Hung processes are automatically cleaned up
- The system waits up to 30 seconds for ZAP to become ready
- If ZAP can't start, the scan continues with other tools (NMAP, SSL, etc.)
- No ZAP errors appear in reports if ZAP fails (silent failure)
