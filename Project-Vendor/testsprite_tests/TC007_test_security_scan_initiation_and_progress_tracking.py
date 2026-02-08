import requests
import uuid

BASE_URL = "http://localhost:8000"
LOGIN_URL = f"{BASE_URL}/api/auth/login/"
ORG_URL = f"{BASE_URL}/api/organizations/"
SECURITY_SCAN_INIT_URL = f"{BASE_URL}/api/security/scans/"
SECURITY_SCAN_DETAIL_URL_TEMPLATE = f"{BASE_URL}/api/security/scans/{{}}/"

USERNAME = "testsuperadmin"
PASSWORD = "testsuperadmin123"
TIMEOUT = 30


def test_security_scan_initiation_and_progress_tracking():
    # Authenticate and get token
    login_payload = {"username": USERNAME, "password": PASSWORD}
    login_resp = requests.post(LOGIN_URL, json=login_payload, timeout=TIMEOUT)
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    tokens = login_resp.json()
    assert "access" in tokens, "Access token missing in login response"
    access_token = tokens["access"]
    headers = {"Authorization": f"Bearer {access_token}"}

    # Create unique organization to associate with to ensure isolation (required by instructions)
    unique_org_name = f"TestOrg-{uuid.uuid4()}"
    org_payload = {"name": unique_org_name}
    org_resp = requests.post(ORG_URL, json=org_payload, headers=headers, timeout=TIMEOUT)
    assert org_resp.status_code == 201, f"Organization creation failed: {org_resp.text}"
    org_data = org_resp.json()
    org_id = org_data.get("id")
    assert org_id is not None, "Organization ID missing after creation"

    created_scan_ids = []

    try:
        # Initiate security scans for allowed scan_types: quick, standard, deep, asset_discovery
        scan_types = ["quick", "standard", "deep", "asset_discovery"]
        for scan_type in scan_types:
            scan_payload = {"scan_type": scan_type}
            initiate_resp = requests.post(SECURITY_SCAN_INIT_URL, json=scan_payload, headers=headers, timeout=TIMEOUT)
            assert initiate_resp.status_code == 201, f"Failed to initiate scan '{scan_type}': {initiate_resp.text}"
            scan_info = initiate_resp.json()
            scan_id = scan_info.get("id")
            assert scan_id is not None, f"Scan ID missing for scan_type '{scan_type}'"
            created_scan_ids.append(scan_id)

            # Retrieve the security scan details, possibly immediately after initiation (scan may be async)
            detail_resp = requests.get(SECURITY_SCAN_DETAIL_URL_TEMPLATE.format(scan_id), headers=headers, timeout=TIMEOUT)
            assert detail_resp.status_code == 200, f"Failed to get scan details for ID {scan_id}: {detail_resp.text}"
            detail_data = detail_resp.json()
            # Validate some expected fields in scan detail
            assert "scan_type" in detail_data and detail_data["scan_type"] == scan_type, "Scan type mismatch in detail"
            # Progress tracking: expect progress field or similar numeric/percentage indicator
            assert "progress_percent" in detail_data or "progress" in detail_data or "status" in detail_data, \
                "Missing progress or status field in scan detail"

        # Additionally test list scans endpoint (paginated) to verify scans exist
        list_resp = requests.get(SECURITY_SCAN_INIT_URL, headers=headers, timeout=TIMEOUT)
        assert list_resp.status_code == 200, f"Failed to list scans: {list_resp.text}"
        list_data = list_resp.json()
        # Expect a list or dict with 'results'
        if isinstance(list_data, dict) and "results" in list_data:
            scans_list = list_data["results"]
        elif isinstance(list_data, list):
            scans_list = list_data
        else:
            scans_list = []
        # Confirm our created scan IDs are in the listing
        listed_ids = {scan.get("id") for scan in scans_list if "id" in scan}
        for sid in created_scan_ids:
            assert sid in listed_ids, f"Scan ID {sid} not found in scans list"

    finally:
        # Cleanup: no deletion of organization as it is not allowed, skipping.
        pass


test_security_scan_initiation_and_progress_tracking()