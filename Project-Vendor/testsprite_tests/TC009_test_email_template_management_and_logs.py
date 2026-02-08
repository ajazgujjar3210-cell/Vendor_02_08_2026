import requests
import uuid

BASE_URL = "http://localhost:8000"
LOGIN_URL = f"{BASE_URL}/api/auth/login/"
EMAIL_TEMPLATES_URL = f"{BASE_URL}/api/notifications/templates/"
EMAIL_LOGS_URL = f"{BASE_URL}/api/notifications/logs/"

USERNAME = "testsuperadmin"
PASSWORD = "testsuperadmin123"
TIMEOUT = 30

def test_email_template_management_and_logs():
    # Authenticate and get token
    login_payload = {"username": USERNAME, "password": PASSWORD}
    login_resp = requests.post(LOGIN_URL, json=login_payload, timeout=TIMEOUT)
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    access_token = login_resp.json().get("access")
    assert access_token, "No access token received"
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}

    email_template_id = None
    # Create a new email template
    unique_suffix = str(uuid.uuid4())
    email_template_payload = {
        "name": f"Test Template {unique_suffix}",
        "subject": "Welcome to Ocean Vendor Assessment Platform",
        "body_html": "<p>Hello, this is a test email template.</p>",
        "body_text": "Hello, this is a test email template.",
        "email_type": "notification"  # Changed to a valid 'email_type' value
    }
    create_resp = requests.post(EMAIL_TEMPLATES_URL, json=email_template_payload, headers=headers, timeout=TIMEOUT)
    try:
        assert create_resp.status_code == 201, f"Failed to create email template: {create_resp.text}"
        email_template_id = create_resp.json().get("id")
        assert email_template_id is not None, "Email template ID not returned on creation"

        # Retrieve the created email template
        get_resp = requests.get(f"{EMAIL_TEMPLATES_URL}{email_template_id}/", headers=headers, timeout=TIMEOUT)
        assert get_resp.status_code == 200, f"Failed to retrieve email template: {get_resp.text}"
        get_data = get_resp.json()
        assert get_data["name"] == email_template_payload["name"]
        assert get_data["subject"] == email_template_payload["subject"]
        assert get_data["body_html"] == email_template_payload["body_html"]
        assert get_data["body_text"] == email_template_payload["body_text"]
        assert get_data["email_type"] == email_template_payload["email_type"]

        # Update the email template
        updated_payload = {
            "name": f"Updated Test Template {unique_suffix}",
            "subject": "Updated Subject for Email Template",
            "body_html": "<p>This is the updated HTML body.</p>",
            "body_text": "This is the updated text body.",
            "email_type": "alert"  # Changed to another valid 'email_type' value
        }
        update_resp = requests.put(f"{EMAIL_TEMPLATES_URL}{email_template_id}/", json=updated_payload, headers=headers, timeout=TIMEOUT)
        assert update_resp.status_code == 200, f"Failed to update email template: {update_resp.text}"
        update_data = update_resp.json()
        assert update_data["name"] == updated_payload["name"]
        assert update_data["subject"] == updated_payload["subject"]
        assert update_data["body_html"] == updated_payload["body_html"]
        assert update_data["body_text"] == updated_payload["body_text"]
        assert update_data["email_type"] == updated_payload["email_type"]

        # Retrieve email templates list and confirm presence of updated template
        list_resp = requests.get(EMAIL_TEMPLATES_URL, headers=headers, timeout=TIMEOUT)
        assert list_resp.status_code == 200, f"Failed to list email templates: {list_resp.text}"
        templates = list_resp.json()
        if isinstance(templates, dict) and "results" in templates:
            templates = templates["results"]
        matching_templates = [t for t in templates if t.get("id") == email_template_id]
        assert len(matching_templates) == 1, "Updated email template not found in list"

        # Retrieve email logs and validate that the response is structured properly
        logs_resp = requests.get(EMAIL_LOGS_URL, headers=headers, timeout=TIMEOUT)
        assert logs_resp.status_code == 200, f"Failed to retrieve email logs: {logs_resp.text}"
        logs = logs_resp.json()
        if isinstance(logs, dict) and "results" in logs:
            logs = logs["results"]
        assert isinstance(logs, list), "Email logs should be a list or a dict with 'results' key"

    finally:
        # Delete created email template if it exists
        if email_template_id:
            del_resp = requests.delete(f"{EMAIL_TEMPLATES_URL}{email_template_id}/", headers=headers, timeout=TIMEOUT)
            # Allow 204 No Content or 200 OK as valid delete response
            assert del_resp.status_code in (200, 204), f"Failed to delete email template: {del_resp.text}"

test_email_template_management_and_logs()
