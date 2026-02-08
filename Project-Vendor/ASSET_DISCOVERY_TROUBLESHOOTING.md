# Asset Discovery Scan Troubleshooting Guide

## Issue: Error When Initiating Asset Discovery Scan

If you encounter an error when trying to initiate an Asset Discovery scan, follow these steps:

### Step 1: Verify Migration Applied

The migration has been applied. Verify with:
```bash
python manage.py showmigrations security_scans
```

You should see `[X] 0008_alter_securityscan_scan_type` marked as applied.

### Step 2: Restart Celery Worker

**IMPORTANT**: The Celery worker must be restarted to load the new `run_asset_discovery_scan_task` function.

1. Stop the current Celery worker (Ctrl+C)
2. Restart it:
   ```bash
   celery -A config worker -l info
   ```

### Step 3: Check Browser Console

Open browser Developer Tools (F12) and check the Console tab for detailed error messages. The improved error handling will now show the actual error message instead of a generic one.

### Step 4: Check Django Server Logs

Look at the Django server console output for any error messages. The error should be logged with details.

### Step 5: Verify Scan Type is Being Sent

In the browser console, before submitting the scan form, check:
```javascript
// In browser console
console.log(scanForm.scan_type) // Should be 'asset_discovery'
```

### Step 6: Test API Endpoint Directly

Test the API endpoint directly using curl or Postman:

```bash
curl -X POST http://localhost:8000/api/security/scans/initiate/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "vendor_id": 1,
    "scan_type": "asset_discovery"
  }'
```

### Common Issues and Solutions

#### Issue 1: "Invalid scan type" Error

**Cause**: The migration wasn't applied or the database schema is out of sync.

**Solution**:
```bash
python manage.py migrate security_scans
```

#### Issue 2: Task Not Found Error

**Cause**: Celery worker wasn't restarted after code changes.

**Solution**: Restart the Celery worker (see Step 2 above).

#### Issue 3: Import Error

**Cause**: The `AssetDiscoveryScanner` class can't be imported.

**Solution**: Verify the file exists:
```bash
ls Project-Vendor/security_scans/scanners/asset_discovery_scanner.py
```

#### Issue 4: Network Error

**Cause**: The API request is failing due to network issues or authentication.

**Solution**: 
- Check if the Django server is running
- Verify your authentication token is valid
- Check browser Network tab for HTTP status codes

### Debugging Steps

1. **Check Django Logs**: Look for error messages in the Django server console
2. **Check Celery Logs**: Look for error messages in the Celery worker console
3. **Check Browser Console**: Look for JavaScript errors or network errors
4. **Verify Database**: Ensure the migration was applied correctly:
   ```python
   python manage.py shell
   >>> from security_scans.models import SecurityScan
   >>> print(SecurityScan.SCAN_TYPE_CHOICES)
   # Should include ('asset_discovery', 'Asset Discovery Scan')
   ```

### Testing the Implementation

1. **Test Scan Initiation**:
   - Navigate to Security Scans page
   - Click "Initiate Scan"
   - Select a vendor
   - Select "Asset Discovery Scan"
   - Click "Initiate Scan"
   - Check for any error messages

2. **Test Scan Execution**:
   - After scan is initiated, check Celery worker logs
   - Verify scan progress updates in the UI
   - Check if discovered assets are stored in scan_metadata

3. **Test UI Features**:
   - View scan details modal - should show discovered assets
   - Download PDF report - should include discovered assets
   - Download Excel report - should have "Discovered Assets" worksheet
   - View vendor page - dropdown should show discovered assets

### Getting More Detailed Error Information

The error handling has been improved to show more details. If you still see a generic error:

1. Check the browser console for the full error object
2. Check Django server logs for the backend error
3. Check Celery worker logs if the scan was queued but failed during execution

### Contact for Support

If the issue persists after following these steps, provide:
1. The exact error message from browser console
2. Django server log output
3. Celery worker log output (if applicable)
4. Steps to reproduce the issue

