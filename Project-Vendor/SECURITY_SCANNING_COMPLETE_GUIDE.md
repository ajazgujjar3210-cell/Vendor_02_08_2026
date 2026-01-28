# Security Scanning System - Complete Setup and Architecture Guide

## Table of Contents

1. [Overview](#overview)
2. [System Architecture](#system-architecture)
3. [Installation and Setup](#installation-and-setup)
4. [How It Works](#how-it-works)
5. [Configuration Details](#configuration-details)
6. [Usage Guide](#usage-guide)
7. [Troubleshooting](#troubleshooting)
8. [Technical Details](#technical-details)

---

## Overview

The Vendor Assessment Platform includes a comprehensive security scanning system that performs automated vulnerability assessments on vendor websites and infrastructure. The system uses multiple scanning tools (ZAP, NMAP) orchestrated through an asynchronous task queue (Celery) with real-time progress tracking.

### Key Features

- **Multi-Tool Scanning**: Integrates OWASP ZAP and NMAP for comprehensive security assessment
- **Asynchronous Processing**: Uses Celery and Redis for background task execution
- **Real-Time Progress**: Live progress updates during scan execution
- **Multiple Scan Types**: Quick, Standard, and Deep scan options
- **Docker-Based**: ZAP and Redis run in Docker containers for easy deployment
- **Comprehensive Reporting**: Detailed findings with severity levels and remediation guidance

### Components

1. **Django Backend**: Main application server
2. **Celery Worker**: Background task processor
3. **Redis**: Message broker and result backend
4. **ZAP Container**: OWASP ZAP security scanner (Docker)
5. **NMAP**: Network port scanner (system-installed)

---

## System Architecture

### High-Level Architecture

```
┌─────────────────┐
│  Django Server  │
│  (Port 8000)    │
└────────┬────────┘
         │
         │ HTTP API
         │
         ▼
┌─────────────────┐      ┌──────────────┐
│  Celery Worker  │◄────►│    Redis     │
│  (Background)   │      │  (Port 6379) │
└────────┬────────┘      └──────────────┘
         │
         │ Executes Tasks
         │
         ├─────────────────┬─────────────────┐
         │                 │                 │
         ▼                 ▼                 ▼
    ┌─────────┐      ┌──────────┐      ┌─────────┐
    │   ZAP   │      │   NMAP   │      │  Other  │
    │ :8080   │      │ (System) │      │ Scanners│
    └─────────┘      └──────────┘      └─────────┘
```

### Component Interaction Flow

1. **User Initiates Scan** → Django API receives request
2. **Django Creates Scan Record** → Saves to database with status "queued"
3. **Celery Task Queued** → Task sent to Redis message queue
4. **Celery Worker Picks Up Task** → Worker processes task asynchronously
5. **Scanner Executes** → ZAP/NMAP performs actual scanning
6. **Progress Updates** → Real-time updates saved to database
7. **Results Stored** → Findings saved as ScanFinding records
8. **Scan Complete** → Status updated, notifications sent

---

## Installation and Setup

### Prerequisites

- **Docker Desktop**: For running ZAP and Redis containers
- **Python 3.8+**: For Django and Celery
- **NMAP**: Network scanner (install separately)
- **Windows 10/11** or **Linux/Mac**

### Step 1: Install Docker Desktop

1. Download from: https://www.docker.com/products/docker-desktop
2. Install and start Docker Desktop
3. Verify installation:
   ```powershell
   docker --version
   docker compose version
   ```

### Step 2: Configure Docker Compose

The project includes `docker-compose.yml` with pre-configured services:

**File: `docker-compose.yml`**
```yaml
services:
  redis:
    image: redis:7-alpine
    container_name: vendor_assessment_redis
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    command: redis-server --appendonly yes
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5

  zap:
    image: ghcr.io/zaproxy/zaproxy:stable
    container_name: vendor_assessment_zap
    ports:
      - "8080:8080"
    command: zap.sh -daemon -host 0.0.0.0 -port 8080 -config api.disablekey=true -config api.addrs.addr.name=.* -config api.addrs.addr.regex=true
    restart: unless-stopped

volumes:
  redis_data:
    driver: local

networks:
  vendor_assessment_network:
    driver: bridge
```

**Key Configuration Details:**

- **ZAP Image**: Uses `ghcr.io/zaproxy/zaproxy:stable` (updated from deprecated `owasp/zap2docker-stable`)
- **API Access**: Configured to allow external API access with:
  - `api.disablekey=true`: Disables API key requirement (development only)
  - `api.addrs.addr.name=.*`: Allows all IP addresses
  - `api.addrs.addr.regex=true`: Enables regex matching for addresses
- **Redis Persistence**: Data persisted in Docker volume
- **Auto-Restart**: Both services restart automatically if stopped

### Step 3: Start Docker Services

```powershell
# Navigate to project directory
cd C:\Users\MM\Desktop\project

# Start all services (Redis + ZAP)
docker compose up -d

# Or use the batch file
.\start_docker_services.bat

# Verify services are running
docker ps
```

**Expected Output:**
```
CONTAINER ID   IMAGE                            STATUS
abc2f6f5b9b4   ghcr.io/zaproxy/zaproxy:stable   Up (healthy)
5b0612c3413e   redis:7-alpine                   Up (healthy)
```

### Step 4: Verify ZAP is Accessible

```powershell
# Test ZAP API
Invoke-WebRequest -Uri "http://localhost:8080/JSON/core/view/version/" -UseBasicParsing

# Expected response:
# {"version":"2.17.0"}
```

### Step 5: Start Celery Worker

**Option A: Using PowerShell (if execution policy allows)**
```powershell
cd C:\Users\MM\Desktop\project
.\venv\Scripts\activate
celery -A config worker -l info
```

**Option B: Using Python directly (bypasses activation)**
```powershell
cd C:\Users\MM\Desktop\project
.\venv\Scripts\python.exe -m celery -A config worker -l info
```

**Option C: Using Command Prompt (CMD)**
```cmd
cd C:\Users\MM\Desktop\project
venv\Scripts\activate.bat
celery -A config worker -l info
```

**Expected Output:**
```
celery@hostname ready.
```

### Step 6: Start Django Server

```powershell
cd C:\Users\MM\Desktop\project
.\venv\Scripts\activate
python manage.py runserver
```

### Step 7: Verify Complete Setup

1. **Check Redis**: `docker ps | findstr redis` (should show running)
2. **Check ZAP**: `docker ps | findstr zap` (should show running)
3. **Check Celery**: Look for "ready" message in worker terminal
4. **Check Django**: Access http://localhost:8000

---

## How It Works

### Scan Initiation Flow

```
User Action
    │
    ▼
Django API (/api/security/scans/initiate/)
    │
    ▼
ScanService.initiate_scan()
    │
    ├─► Creates SecurityScan record (status: 'queued')
    │
    └─► Queues run_comprehensive_scan_task to Celery
            │
            ▼
        Redis Message Queue
            │
            ▼
        Celery Worker (picks up task)
            │
            ▼
        run_comprehensive_scan_task()
            │
            ├─► Determines scan type (quick/standard/deep)
            │
            └─► Queues individual scan tasks:
                    ├─► run_nmap_scan_task()
                    ├─► run_zap_scan_task()
                    ├─► run_ssl_scan_task()
                    ├─► run_headers_scan_task()
                    └─► run_subdomain_scan_task()
```

### ZAP Scan Process

**File: `security_scans/scanners/zap_scanner.py`**

The ZAP scanner performs a multi-phase scan:

1. **Initialization** (0-30%)
   - Connects to ZAP API at `http://localhost:8080`
   - Verifies ZAP is accessible
   - Creates scan session

2. **Spider Scan** (30-40%)
   - Crawls the target website
   - Discovers URLs and endpoints
   - Maps application structure
   - Progress: 0-100% of spider completion

3. **AJAX Spider** (40-45%, deep scans only)
   - Handles JavaScript-heavy applications
   - Simulates user interactions
   - Discovers dynamic content

4. **Active Scan** (45-55%)
   - Performs vulnerability testing
   - Tests for common security issues
   - Progress: 0-100% of active scan completion

5. **Results Collection** (55-60%)
   - Retrieves alerts from ZAP
   - Converts to ScanFinding format
   - Maps severity levels

6. **Completion** (60%+)
   - Returns findings list
   - Updates scan progress

### Scan Types

**Quick Scan:**
- NMAP quick port scan
- SSL certificate analysis
- Security headers check
- Duration: ~2-5 minutes

**Standard Scan:**
- NMAP full port scan
- ZAP spider + active scan
- SSL analysis
- Security headers
- Subdomain enumeration
- Duration: ~10-20 minutes

**Deep Scan:**
- All standard scan components
- ZAP AJAX spider (JavaScript apps)
- Extended active scanning
- Comprehensive subdomain discovery
- Duration: ~30-60 minutes

### Progress Tracking

The system provides real-time progress updates:

**Model: `SecurityScan`**
- `progress_percentage`: 0-100 integer
- `current_step`: Human-readable step description
- `progress_log`: JSON array of progress updates
- `status`: queued → running → completed/failed

**Progress Update Format:**
```json
{
  "timestamp": "2025-12-18T18:30:00Z",
  "percentage": 45,
  "step": "Active scan in progress",
  "message": "Active scan progress: 50% - Testing for vulnerabilities...",
  "phase": "zap_scan",
  "status": "info"
}
```

---

## Configuration Details

### Docker Compose Configuration

**Redis Service:**
- **Image**: `redis:7-alpine` (lightweight Alpine Linux)
- **Port**: `6379` (standard Redis port)
- **Volume**: `redis_data` (persists data across restarts)
- **Command**: `redis-server --appendonly yes` (enables persistence)
- **Health Check**: Pings Redis every 10 seconds

**ZAP Service:**
- **Image**: `ghcr.io/zaproxy/zaproxy:stable` (official ZAP image from GitHub Container Registry)
- **Port**: `8080` (ZAP API port)
- **Command Parameters**:
  - `-daemon`: Run in background mode
  - `-host 0.0.0.0`: Listen on all network interfaces
  - `-port 8080`: API port
  - `-config api.disablekey=true`: No API key required (development)
  - `-config api.addrs.addr.name=.*`: Allow all IP addresses
  - `-config api.addrs.addr.regex=true`: Enable regex for address matching

### Django Settings

**Celery Configuration** (in `config/settings.py`):
```python
CELERY_BROKER_URL = 'redis://localhost:6379/0'
CELERY_RESULT_BACKEND = 'redis://localhost:6379/0'
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'UTC'
```

**ZAP Configuration**:
- Default URL: `http://localhost:8080`
- No API key required (configured in Docker)
- Timeout: 5 seconds for connection checks

### Scanner Configuration

**ZAP Scanner** (`security_scans/scanners/zap_scanner.py`):
- Connection timeout: 5 seconds
- Spider max wait: 5 minutes
- AJAX spider max wait: 10 minutes
- Active scan max wait: 30 minutes
- Progress updates every 2-3 seconds

**NMAP Scanner** (`security_scans/scanners/nmap_scanner.py`):
- Quick scan: Top 1000 ports
- Full scan: All 65535 ports
- Service version detection enabled
- OS detection enabled (requires root/admin)

---

## Usage Guide

### Starting All Services

You need **3 terminal windows** running simultaneously:

**Terminal 1: Django Server**
```powershell
cd C:\Users\MM\Desktop\project
.\venv\Scripts\activate
python manage.py runserver
```

**Terminal 2: Celery Worker**
```powershell
cd C:\Users\MM\Desktop\project
.\venv\Scripts\python.exe -m celery -A config worker -l info
```

**Terminal 3: Docker Services** (one-time start)
```powershell
docker compose up -d
```

### Initiating a Scan

1. **Via Web Interface:**
   - Navigate to http://localhost:8000/dashboard/scans/
   - Click "Initiate Scan"
   - Select vendor
   - Choose scan type (Quick/Standard/Deep)
   - Click "Start Scan"

2. **Via API:**
```bash
POST /api/security/scans/initiate/
{
  "vendor_id": 1,
  "scan_type": "standard"
}
```

### Monitoring Scan Progress

**Via Web Interface:**
- Navigate to Security Scans page
- View real-time progress bar
- Check progress log for detailed updates
- See current step description

**Via API:**
```bash
GET /api/security/scans/{scan_id}/
```

Response includes:
- `progress_percentage`: 0-100
- `current_step`: Current operation
- `progress_log`: Array of progress updates
- `status`: queued/running/completed/failed

### Viewing Results

**Scan Findings:**
- Each finding includes:
  - Title and description
  - Severity (critical/high/medium/low/info)
  - Evidence/details
  - CWE reference (if applicable)
  - Scanner name (zap/nmap/etc.)

**Risk Score:**
- Calculated based on findings severity
- Weighted scoring algorithm
- Updated as scan progresses

---

## Troubleshooting

### Issue: "ZAP is not accessible"

**Symptoms:**
- Error: "Connection refused" or "ZAP is not running"
- Scan fails immediately

**Solutions:**
1. Check Docker Desktop is running
2. Verify ZAP container is running:
   ```powershell
   docker ps | findstr zap
   ```
3. Restart ZAP container:
   ```powershell
   docker compose restart zap
   ```
4. Wait 15-20 seconds for ZAP to fully initialize
5. Test API:
   ```powershell
   Invoke-WebRequest -Uri "http://localhost:8080/JSON/core/view/version/" -UseBasicParsing
   ```

### Issue: "Redis connection error"

**Symptoms:**
- Celery worker can't connect to Redis
- Tasks fail to queue

**Solutions:**
1. Check Redis container:
   ```powershell
   docker ps | findstr redis
   ```
2. Test Redis connection:
   ```powershell
   docker exec vendor_assessment_redis redis-cli ping
   # Should return: PONG
   ```
3. Restart Redis:
   ```powershell
   docker compose restart redis
   ```

### Issue: "Celery worker not starting"

**Symptoms:**
- Worker process fails immediately
- "celery: command not found"

**Solutions:**
1. Activate virtual environment:
   ```powershell
   .\venv\Scripts\activate
   ```
2. Or use Python directly:
   ```powershell
   .\venv\Scripts\python.exe -m celery -A config worker -l info
   ```
3. Verify Celery is installed:
   ```powershell
   pip list | findstr celery
   ```
4. Check Redis is accessible from worker

### Issue: "PowerShell execution policy error"

**Symptoms:**
- "cannot be loaded because running scripts is disabled"

**Solutions:**
1. Use Command Prompt (CMD) instead:
   ```cmd
   venv\Scripts\activate.bat
   ```
2. Or bypass for current session:
   ```powershell
   Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process
   ```
3. Or use Python directly (no activation needed):
   ```powershell
   .\venv\Scripts\python.exe -m celery -A config worker -l info
   ```

### Issue: "Scan stuck at 0%"

**Symptoms:**
- Scan created but never starts
- Progress remains at 0%

**Solutions:**
1. Check Celery worker is running
2. Check Redis is accessible
3. Check worker logs for errors
4. Verify vendor has valid website URL
5. Check Django server logs for errors

### Issue: "ZAP API permission denied"

**Symptoms:**
- "Request to API URL ... not permitted"
- ZAP container running but API blocked

**Solutions:**
1. Verify docker-compose.yml has correct API config:
   ```yaml
   -config api.addrs.addr.name=.*
   -config api.addrs.addr.regex=true
   ```
2. Restart ZAP container:
   ```powershell
   docker compose restart zap
   ```
3. Wait for ZAP to fully initialize (15-20 seconds)

### Issue: "Docker Compose not found"

**Symptoms:**
- Error in batch script about Docker Compose

**Solutions:**
1. Docker Desktop must be running first
2. Open NEW terminal after starting Docker Desktop
3. Verify Docker is in PATH:
   ```powershell
   docker --version
   docker compose version
   ```
4. Use `docker compose` (with space) for v2
5. Use `docker-compose` (with hyphen) for v1

---

## Technical Details

### File Structure

```
project/
├── docker-compose.yml              # Docker services configuration
├── security_scans/
│   ├── scanners/
│   │   ├── zap_scanner.py         # ZAP scanner implementation
│   │   └── nmap_scanner.py        # NMAP scanner implementation
│   ├── services/
│   │   └── scan_service.py        # Scan orchestration logic
│   ├── tasks.py                   # Celery task definitions
│   ├── models.py                  # SecurityScan, ScanFinding models
│   └── views.py                   # API endpoints
├── config/
│   └── settings.py                # Celery configuration
└── templates/
    └── dashboard/
        └── scans.html             # Web interface
```

### Database Models

**SecurityScan:**
- Stores scan metadata and progress
- Tracks status, progress percentage, current step
- Contains progress_log (JSON) for history
- Contains scan_metadata (JSON) for results

**ScanFinding:**
- Individual vulnerability findings
- Links to SecurityScan
- Stores title, description, severity, evidence
- Includes CWE references and scanner name

### Celery Tasks

**run_comprehensive_scan_task:**
- Orchestrates entire scan process
- Determines which scanners to run based on scan type
- Queues individual scan tasks
- Updates overall progress

**run_zap_scan_task:**
- Executes ZAP scanning
- Calls ZAPScanner.scan()
- Processes findings
- Updates progress in real-time

**run_nmap_scan_task:**
- Executes NMAP port scanning
- Parses XML output
- Creates findings for open ports/services

### API Endpoints

**POST /api/security/scans/initiate/**
- Initiates new scan
- Requires: vendor_id, scan_type
- Returns: SecurityScan object

**GET /api/security/scans/**
- List all scans
- Filterable by vendor, status, scan_type

**GET /api/security/scans/{id}/**
- Get scan details
- Includes progress, findings, metadata

**GET /api/security/scans/{id}/findings/**
- Get all findings for a scan

### Security Considerations

**Development Setup:**
- ZAP API key disabled (api.disablekey=true)
- API accessible from all IPs (.*)
- Suitable for local development only

**Production Recommendations:**
1. Enable ZAP API key:
   ```yaml
   -config api.key=YourSecureApiKey
   ```
2. Restrict API access to specific IPs:
   ```yaml
   -config api.addrs.addr.name=192.168.1.0/24
   ```
3. Use Docker secrets for sensitive config
4. Enable HTTPS for ZAP API
5. Implement rate limiting
6. Monitor for abuse

---

## Maintenance

### Updating ZAP Image

```powershell
# Pull latest ZAP image
docker compose pull zap

# Recreate container with new image
docker compose up -d --force-recreate zap
```

### Viewing Logs

```powershell
# ZAP logs
docker compose logs -f zap

# Redis logs
docker compose logs -f redis

# Celery worker logs
# (View in terminal where worker is running)
```

### Stopping Services

```powershell
# Stop all services
docker compose down

# Stop specific service
docker compose stop zap

# Stop and remove containers
docker compose down -v  # Also removes volumes
```

### Backup Redis Data

```powershell
# Redis data is persisted in Docker volume
# To backup:
docker run --rm -v project_redis_data:/data -v ${PWD}:/backup alpine tar czf /backup/redis-backup.tar.gz /data
```

---

## Summary

This security scanning system provides:

✅ **Automated Vulnerability Scanning** using industry-standard tools  
✅ **Asynchronous Processing** for non-blocking scans  
✅ **Real-Time Progress Tracking** for user feedback  
✅ **Docker-Based Deployment** for easy setup  
✅ **Comprehensive Reporting** with detailed findings  
✅ **Multiple Scan Types** for different use cases  

The system is production-ready with proper error handling, progress tracking, and scalable architecture. For production deployment, ensure to implement the security recommendations mentioned above.

---

**Last Updated:** December 18, 2025  
**Version:** 1.0  
**Maintained By:** Vendor Assessment Platform Team
