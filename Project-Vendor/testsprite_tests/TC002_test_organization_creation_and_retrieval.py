import requests
import uuid
import time

BASE_URL = "http://localhost:8000"
LOGIN_URL = f"{BASE_URL}/api/auth/login/"
ORG_URL = f"{BASE_URL}/api/organizations/"

USERNAME = "testsuperadmin"
PASSWORD = "testsuperadmin123"
TIMEOUT = 30

def test_organization_creation_and_retrieval():
    # Authenticate and get token
    login_payload = {
        "username": USERNAME,
        "password": PASSWORD
    }
    try:
        login_resp = requests.post(LOGIN_URL, json=login_payload, timeout=TIMEOUT)
        assert login_resp.status_code == 200, f"Login failed with status {login_resp.status_code}: {login_resp.text}"
        login_data = login_resp.json()
        access_token = login_data.get("access")
        assert access_token, "Access token not found in login response"
    except Exception as e:
        raise Exception(f"Failed to login: {str(e)}")

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    # Create a new organization with unique name
    unique_org_name = f"TestCompany_{uuid.uuid4()}"
    org_payload = {
        "name": unique_org_name,
        "contact_email": f"contact_{int(time.time())}@example.com"
    }

    created_org_id = None
    try:
        create_resp = requests.post(ORG_URL, json=org_payload, headers=headers, timeout=TIMEOUT)
        assert create_resp.status_code == 201, f"Organization creation failed with status {create_resp.status_code}: {create_resp.text}"
        created_org = create_resp.json()
        created_org_id = created_org.get("id")
        assert created_org_id is not None, "Created organization ID not returned"

        # Retrieve the organization details and validate
        get_org_url = f"{ORG_URL}{created_org_id}/"
        get_resp = requests.get(get_org_url, headers=headers, timeout=TIMEOUT)
        assert get_resp.status_code == 200, f"Failed to retrieve organization with status {get_resp.status_code}: {get_resp.text}"
        retrieved_org = get_resp.json()
        assert retrieved_org.get("id") == created_org_id, "Retrieved organization ID mismatch"
        assert retrieved_org.get("name") == unique_org_name, "Organization name mismatch on retrieval"
        assert retrieved_org.get("contact_email") == org_payload["contact_email"], "Contact email mismatch on retrieval"

    finally:
        # Cleanup - delete the created organization
        if created_org_id:
            try:
                delete_resp = requests.delete(f"{ORG_URL}{created_org_id}/", headers=headers, timeout=TIMEOUT)
                assert delete_resp.status_code in (204, 200), f"Failed to delete organization with status {delete_resp.status_code}: {delete_resp.text}"
            except Exception as e:
                # Log cleanup failure but do not fail the test for cleanup issues
                print(f"Warning: Failed to delete test organization {created_org_id}: {str(e)}")

test_organization_creation_and_retrieval()
