import requests

BASE_URL = "http://localhost:8000"
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzcwMzkzOTA1LCJpYXQiOjE3NzAzOTAzMDUsImp0aSI6IjkzMzNhYWFmOGQyZTRiNjc4MzZhZTAyOTk1MzQ0NmUyIiwidXNlcl9pZCI6OH0.catND3JX7Pr9ysmK_gEDicTX1_HfYc_sOlZwwIuqIGM"
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json",
    "Accept": "application/json",
}

def test_email_template_management_and_log_retrieval():
    template_url = f"{BASE_URL}/api/notifications/templates/"
    logs_url = f"{BASE_URL}/api/notifications/logs/"
    timeout = 30

    # Sample payload for email template creation
    create_payload = {
        "name": "Test Email Template",
        "email_type": "custom",
        "subject": "Welcome to Ocean Vendor Assessment Platform",
        "body_html": "<p>Hello, this is a test email template.</p>",
        "body_text": "Hello, this is a test email template."
    }
    # Some basic payload fields assumed, as exact schema not detailed.

    template_id = None
    try:
        # Create email template
        create_resp = requests.post(template_url, json=create_payload, headers=HEADERS, timeout=timeout)
        assert create_resp.status_code == 201 or create_resp.status_code == 200, f"Create failed: {create_resp.text}"
        resp_data = create_resp.json()
        assert "id" in resp_data, "Created template response missing 'id'"
        template_id = resp_data["id"]
        assert resp_data.get("name") == create_payload["name"]
        assert resp_data.get("subject") == create_payload["subject"]
        assert resp_data.get("body") == create_payload["body"]

        # Retrieve created template
        get_template_resp = requests.get(f"{template_url}{template_id}/", headers=HEADERS, timeout=timeout)
        assert get_template_resp.status_code == 200, f"Get template failed: {get_template_resp.text}"
        get_data = get_template_resp.json()
        assert get_data["id"] == template_id
        assert get_data["name"] == create_payload["name"]

        # Update email template
        update_payload = {
            "name": "Updated Test Email Template",
            "subject": "Updated Subject",
            "body_html": "<p>This is an updated test email template.</p>",
        "body_text": "This is an updated test email template."
        }
        update_resp = requests.put(f"{template_url}{template_id}/", json=update_payload, headers=HEADERS, timeout=timeout)
        assert update_resp.status_code == 200, f"Update failed: {update_resp.text}"
        update_data = update_resp.json()
        assert update_data["name"] == update_payload["name"]
        assert update_data["subject"] == update_payload["subject"]
        assert update_data["body"] == update_payload["body"]

        # Retrieve email logs
        logs_resp = requests.get(logs_url, headers=HEADERS, timeout=timeout)
        assert logs_resp.status_code == 200, f"Get logs failed: {logs_resp.text}"
        logs_data = logs_resp.json()
        assert isinstance(logs_data, (list, dict)), "Email logs response expected to be list or dict"

    finally:
        # Delete the created template if exists
        if template_id is not None:
            del_resp = requests.delete(f"{template_url}{template_id}/", headers=HEADERS, timeout=timeout)
            # Allow 204 No Content or 200 OK on deletion
            assert del_resp.status_code in (200, 204), f"Delete failed: {del_resp.text}"

test_email_template_management_and_log_retrieval()