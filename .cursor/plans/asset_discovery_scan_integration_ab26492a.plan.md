---
name: Asset Discovery Scan Integration
overview: Add Asset Discovery scan type using subfinder, integrate it with the existing scan system, and add UI to display discovered assets on the vendor page with a dropdown.
todos:
  - id: "1"
    content: Update SecurityScan model to add asset_discovery scan type choice and create migration
    status: pending
  - id: "2"
    content: Create AssetDiscoveryScanner class that integrates subfinder binary execution
    status: pending
  - id: "3"
    content: Create run_asset_discovery_scan_task Celery task following existing scan task patterns
    status: pending
    dependencies:
      - "2"
  - id: "4"
    content: Update run_comprehensive_scan_task to handle asset_discovery scan type orchestration
    status: pending
    dependencies:
      - "3"
  - id: "5"
    content: Update ScanService to validate asset_discovery as a valid scan type
    status: pending
    dependencies:
      - "1"
  - id: "6"
    content: Add discovered_assets API endpoint to VendorViewSet to retrieve aggregated assets
    status: pending
    dependencies:
      - "1"
  - id: "7"
    content: Update scans.html to add Asset Discovery scan option in UI and filters
    status: pending
    dependencies:
      - "1"
  - id: "8"
    content: Update report service to generate PDF and Excel reports with discovered assets for asset_discovery scans
    status: pending
    dependencies:
      - "3"
  - id: "9"
    content: Update scan details modal in scans.html to display discovered assets section for asset_discovery scans
    status: pending
    dependencies:
      - "3"
  - id: "10"
    content: Add dropdown icon and functionality to vendors.html to display discovered assets
    status: pending
    dependencies:
      - "6"
  - id: "11"
    content: Document subfinder installation requirements and verify integration
    status: pending
    dependencies:
      - "2"
---

# Asset Discovery

Scan Integration Plan

## Overview

Add a new "Asset Discovery" scan type that uses subfinder to discover assets (subdomains, domains) for vendors. The scan will follow the same pattern as Quick and Standard scans, with full details, reporting, and progress tracking. Additionally, add a dropdown on the vendor page to display discovered assets.

## Architecture Flow

```mermaid
flowchart TD
    A[User Initiates Asset Discovery Scan] --> B[Create SecurityScan with scan_type='asset_discovery']
    B --> C[run_comprehensive_scan_task orchestrates]
    C --> D[run_asset_discovery_scan_task]
    D --> E[AssetDiscoveryScanner uses subfinder]
    E --> F[Store discovered assets in scan_metadata]
    F --> G[Complete scan with findings]
    G --> H[User views assets on vendor page dropdown]
```



## Implementation Steps

### 1. Database Model Updates

- **File**: `Project-Vendor/security_scans/models.py`
- Add `'asset_discovery', 'Asset Discovery Scan'` to `SCAN_TYPE_CHOICES` in `SecurityScan` model
- Create and run migration to update database schema

### 2. Subfinder Installation & Scanner Implementation

- **File**: `Project-Vendor/security_scans/scanners/asset_discovery_scanner.py` (new)
- Create `AssetDiscoveryScanner` class similar to `SubdomainScanner`
- Integrate subfinder binary execution (check if installed, install if needed)
- Parse subfinder output to extract discovered domains/subdomains
- Store results in a structured format
- Handle errors gracefully (subfinder not available, execution failures)

### 3. Celery Task Implementation

- **File**: `Project-Vendor/security_scans/tasks.py`
- Create `run_asset_discovery_scan_task` function
- Follow pattern of `run_subdomain_scan_task`
- Update progress tracking, store results in `scan_metadata`
- Mark task as completed and trigger scan completion check

### 4. Scan Orchestration Updates

- **File**: `Project-Vendor/security_scans/tasks.py` (function: `run_comprehensive_scan_task`)
- Add `elif scan_type == 'asset_discovery':` branch
- Set expected_tasks to `['asset_discovery_scan']`
- Queue `run_asset_discovery_scan_task.delay(scan_id)`
- Add expected duration for asset discovery scan (e.g., 10 minutes)

### 5. Service Layer Updates

- **File**: `Project-Vendor/security_scans/services/scan_service.py`
- Update `initiate_scan` to accept `'asset_discovery'` as valid scan_type
- Ensure validation allows asset_discovery scan type

### 6. API Endpoint for Discovered Assets

- **File**: `Project-Vendor/vendors/views.py`
- Add `@action(detail=True, methods=['get']) `to `VendorViewSet`
- Endpoint: `GET /api/vendors/{id}/discovered_assets/`
- Query all completed asset_discovery scans for the vendor
- Aggregate discovered assets from `scan_metadata` across all scans
- Return unique list of discovered assets

### 7. Frontend - Security Scans Page

- **File**: `Project-Vendor/templates/dashboard/scans.html`
- Add "Asset Discovery Scan" option in scan type selection modal
- Add filter option for "asset_discovery" in scan type dropdown
- Update scan statistics to include asset discovery scans

### 8. Report Generation Support

- **File**: `Project-Vendor/security_scans/services/report_service.py`
- Update `generate_pdf_report` to include discovered assets section for asset_discovery scans
- Update `generate_excel_report` to include discovered assets worksheet/tab for asset_discovery scans
- Format discovered assets similar to how subdomains are displayed in reports
- Include asset count and discovery timestamp in report metadata

### 9. Frontend - Scan Details Modal

- **File**: `Project-Vendor/templates/dashboard/scans.html`
- Add discovered assets display section in scan details modal (similar to subdomains section)
- Show discovered assets from `scan_metadata.discovered_assets` when viewing asset_discovery scan details
- Display asset count and list of discovered domains/subdomains
- Ensure all existing buttons work (Download PDF, Download Excel, Delete, Stop) - these should work automatically as they're scan-type agnostic

### 10. Frontend - Vendor Page

- **File**: `Project-Vendor/templates/dashboard/vendors.html`
- Add dropdown icon/button in Actions column (or new column) for each vendor row
- Implement Alpine.js dropdown component to show/hide discovered assets
- Fetch discovered assets via API when dropdown is opened
- Display list of discovered assets (domains/subdomains)
- Show loading state while fetching
- Handle empty state (no assets discovered yet)

### 11. Subfinder Installation

- **Documentation**: Add instructions for installing subfinder
- Windows: Download binary or use package manager
- Add subfinder to PATH or specify full path in scanner
- Verify installation in scanner initialization

### 12. Migration

- Create Django migration for model changes
- Run migration to update database

## Scan Details & Actions Support

Asset Discovery scans will automatically support all existing scan actions since the UI is scan-type agnostic:

- **Details Button**: Works automatically - shows scan details modal with discovered assets section
- **Download PDF Report**: Requires report service update to include discovered assets (see step 8)
- **Download Excel Report**: Requires report service update to include discovered assets (see step 8)
- **Stop Button**: Works automatically for running/queued scans (uses existing stop endpoint)
- **Delete Button**: Works automatically for completed/failed scans (admin only, uses existing delete endpoint)

## Key Files to Modify

1. `Project-Vendor/security_scans/models.py` - Add scan type choice
2. `Project-Vendor/security_scans/scanners/asset_discovery_scanner.py` - New scanner class
3. `Project-Vendor/security_scans/tasks.py` - Add task and orchestration
4. `Project-Vendor/security_scans/services/scan_service.py` - Update validation
5. `Project-Vendor/vendors/views.py` - Add discovered assets endpoint
6. `Project-Vendor/templates/dashboard/scans.html` - UI for scan initiation and details modal
7. `Project-Vendor/templates/dashboard/vendors.html` - Dropdown for assets
8. `Project-Vendor/security_scans/services/report_service.py` - Report generation for asset_discovery scans
9. `Project-Vendor/security_scans/migrations/` - Database migration

## Data Storage

- Discovered assets stored in `SecurityScan.scan_metadata` as JSON:
  ```json
        {
          "discovered_assets": ["subdomain1.example.com", "subdomain2.example.com", ...],
          "asset_count": 10,
          "scan_timestamp": "2024-01-01T12:00:00Z"
        }
  ```




## Error Handling

- Handle subfinder not installed (log warning, skip scan or fail gracefully)
- Handle subfinder execution errors
- Handle timeout scenarios
- Provide user-friendly error messages in UI

## Testing Considerations

- Test subfinder installation detection
- Test asset discovery scan execution
- Test API endpoint for discovered assets