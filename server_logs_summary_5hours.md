# Server Log History - Last 5 Hours

**Date:** January 16, 2026  
**Time Range:** 07:08 - 12:30 UTC

---

## 📊 Summary

### 1. System Logs

#### SSH Attacks
- **Multiple failed login attempts**
- **Suspicious IPs:**
  - `24.148.123.143` - Attempts for root, ubuntu, pi, test, admin, guest users
  - `84.47.134.246` - Continuous root login attempts
  - `130.12.181.23` - root, ubuntu, admin, user, oracle, test, server, postgres, git users
  - `78.128.112.74` - admin user
  - `80.94.95.116` - squid user
  - `103.42.57.158` - root user

#### ZAP (OWASP ZAP) Errors
- **Java OutOfMemoryError** - Continuous memory errors
- Memory issues in ZAP server threads
- This security scanning tool is experiencing memory problems

#### Gunicorn Service
- **Service Restarts:** Multiple restarts occurred
- **Last Restart:** 11:56:47 UTC (Process ID: 1190095)
- **Workers:** 3 workers running (PIDs: 1190097, 1190098, 1190099)

---

### 2. Application Logs (Gunicorn)

#### Errors

**ModuleNotFoundError:**
```
ModuleNotFoundError: No module named 'organizations.services.organization_service'
```
- This error is occurring continuously
- Issue on `/api/organizations/` endpoint

**Template Errors:**
- `TemplateDoesNotExist: signup.html` - 12:21:26 UTC
- `TemplateDoesNotExist: dashboard/home.html` - 12:03:49 UTC

#### HTTP Status Codes

**401 Unauthorized (Very Frequent):**
- `/api/dashboard/stats/` - Continuous unauthorized requests
- `/api/dashboard/notifications/`
- `/api/dashboard/charts/`
- `/api/dashboard/recent-vendors/`
- These requests are coming every 15-30 seconds

**500 Internal Server Error:**
- `/dashboard/questionnaires/` - Multiple occurrences
- `/signup/` - 12:21:26 UTC
- `/dashboard/` - 12:03:49 UTC
- `/dashboard/vendors/` - 11:45:17 UTC

**404 Not Found:**
- `/favicon.ico`
- `/robots.txt`
- `/sitemap.xml`
- `/config.json`
- `/security.txt`
- `/wordpress/wp-admin/setup-config.php` (WordPress scanning attempt)

**403 Forbidden:**
- `/` - Referer checking failed (12:07:44, 12:14:40, 12:29:26 UTC)
- `PROPFIND /` - WebDAV scanning attempt

#### Successful Requests
- Login successful: 11:41:52 UTC
- Dashboard access: 11:41:52 - 11:45:26 UTC
- Vendor API calls: 200 OK responses

---

### 3. Celery Logs

#### Celery Worker
- Deadline reminder task completed: 09:00:00 UTC
- Broker connection warnings: 11:55:30 UTC
- `CPendingDeprecationWarning` - broker_connection_retry setting

---

### 4. Security Concerns

#### 🔴 High Priority
1. **SSH Brute Force Attacks** - Multiple failed login attempts
2. **Missing Module** - `organizations.services.organization_service` missing
3. **Template Files Missing** - `signup.html`, `dashboard/home.html`
4. **ZAP Memory Issues** - Java heap space errors

#### 🟡 Medium Priority
1. **Unauthorized API Requests** - Continuous 401 errors
2. **WordPress Scanning** - `/wordpress/wp-admin/setup-config.php` attempts
3. **WebDAV Scanning** - PROPFIND requests

---

### 5. Recommendations

1. **SSH Security:**
   - Install fail2ban
   - Use SSH keys instead of password authentication
   - Block suspicious IPs

2. **Application Fixes:**
   - Create `organizations/services/organization_service.py` file or fix import
   - Create missing templates (`signup.html`, `dashboard/home.html`)

3. **ZAP Tool:**
   - Increase Java heap size
   - Or restart ZAP tool

4. **Monitoring:**
   - Check pattern of unauthorized requests
   - Implement rate limiting

---

## 📁 Log Files Location

- **Gunicorn Error Log:** `/home/ubuntu/Vendor-Assessment/Project-Vendor/logs/gunicorn-error.log`
- **Gunicorn Access Log:** `/home/ubuntu/Vendor-Assessment/Project-Vendor/logs/gunicorn-access.log`
- **Celery Worker Log:** `/home/ubuntu/Vendor-Assessment/Project-Vendor/logs/celery-worker.log`
- **Celery Beat Log:** `/home/ubuntu/Vendor-Assessment/Project-Vendor/logs/celery-beat.log`
- **System Logs:** `journalctl --since "5 hours ago"`

---

**Report Generated:** January 16, 2026  
**Server:** cixocean
