import requests
import uuid
import time

BASE_URL = "http://localhost:8000"
LOGIN_URL = f"{BASE_URL}/api/auth/login/"
QUESTION_TEMPLATES_URL = f"{BASE_URL}/api/question-templates/"

USERNAME = "testsuperadmin"
PASSWORD = "testsuperadmin123"
TIMEOUT = 30


def test_question_template_management():
    session = requests.Session()
    # Login to get Bearer token
    login_payload = {"username": USERNAME, "password": PASSWORD}
    login_resp = session.post(LOGIN_URL, json=login_payload, timeout=TIMEOUT)
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    tokens = login_resp.json()
    access_token = tokens.get("access")
    assert access_token, "No access token received"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }

    # Prepare unique question template data
    unique_suffix = str(uuid.uuid4())

    create_payload = {
        "name": f"Security Assessment Template {unique_suffix}",
        "description": "Template for vendor security assessment questions",
        "questions": [
            {
                "question_text": "Is your vendor compliant with security policies?",
                "type": "boolean"
            }
        ]
    }

    # Create question template
    create_resp = session.post(QUESTION_TEMPLATES_URL, json=create_payload, headers=headers, timeout=TIMEOUT)
    assert create_resp.status_code == 201, f"Create question template failed: {create_resp.text}"
    created_template = create_resp.json()
    template_id = created_template.get("id")
    assert template_id, "Created template has no ID"

    try:
        # Retrieve the question template by ID
        get_resp = session.get(f"{QUESTION_TEMPLATES_URL}{template_id}/", headers=headers, timeout=TIMEOUT)
        assert get_resp.status_code == 200, f"Get question template failed: {get_resp.text}"
        retrieved_template = get_resp.json()
        assert retrieved_template["name"] == create_payload["name"], "Name mismatch on retrieval"
        assert retrieved_template["description"] == create_payload["description"], "Description mismatch on retrieval"

        # Update the question template
        update_payload = {
            "name": f"Updated Security Template {unique_suffix}",
            "description": "Updated template description",
            "questions": [
                {
                    "question_text": "Has the vendor updated their security policy this year?",
                    "type": "boolean"
                }
            ]
        }
        update_resp = session.put(f"{QUESTION_TEMPLATES_URL}{template_id}/", json=update_payload, headers=headers, timeout=TIMEOUT)
        assert update_resp.status_code == 200, f"Update question template failed: {update_resp.text}"
        updated_template = update_resp.json()
        assert updated_template["name"] == update_payload["name"], "Name mismatch after update"
        assert updated_template["description"] == update_payload["description"], "Description mismatch after update"

        # List all question templates and verify the updated template is included
        list_resp = session.get(QUESTION_TEMPLATES_URL, headers=headers, timeout=TIMEOUT)
        assert list_resp.status_code == 200, f"List question templates failed: {list_resp.text}"
        templates_list = list_resp.json()
        # Handle paginated or direct list response
        templates = templates_list.get("results", templates_list) if isinstance(templates_list, dict) else templates_list
        found = any(t.get("id") == template_id for t in templates)
        assert found, "Updated template not found in list"

    finally:
        # Clean up by deleting the created question template
        delete_resp = session.delete(f"{QUESTION_TEMPLATES_URL}{template_id}/", headers=headers, timeout=TIMEOUT)
        assert delete_resp.status_code in (204, 200), f"Delete question template failed: {delete_resp.text}"


test_question_template_management()
