import requests
import time

BASE_URL = "http://localhost:8000"
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzcwMzkzOTA1LCJpYXQiOjE3NzAzOTAzMDUsImp0aSI6IjkzMzNhYWFmOGQyZTRiNjc4MzZhZTAyOTk1MzQ0NmUyIiwidXNlcl9pZCI6OH0.catND3JX7Pr9ysmK_gEDicTX1_HfYc_sOlZwwIuqIGM"
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json",
    "Accept": "application/json",
}


def test_ai_chatbot_template_generation_and_status_check():
    generate_url = f"{BASE_URL}/api/ai-chatbot/generate-template/"
    status_url_template = f"{BASE_URL}/api/ai-chatbot/template-status/{{}}/"
    save_url = f"{BASE_URL}/api/ai-chatbot/save-template/"

    # Step 1: Trigger AI-powered question template generation
    generate_payload = {
        "template_name": "Test AI Template",
        "vendor_id": 1,
        "framework": "iso27001",
        "category": "information_security"
    }
    try:
        generate_resp = requests.post(generate_url, headers=HEADERS, json=generate_payload, timeout=30)
        assert generate_resp.status_code == 202 or generate_resp.status_code == 200, \
            f"Expected 200 or 202, got {generate_resp.status_code}"
        generate_resp_json = generate_resp.json()
        assert "task_id" in generate_resp_json, "Response JSON missing 'task_id'"
        task_id = generate_resp_json["task_id"]

        # Step 2: Poll status of generation task until completion or timeout after 60 seconds
        status_url = status_url_template.format(task_id)
        timeout_seconds = 60
        poll_interval = 3
        time_elapsed = 0
        status = None
        while time_elapsed < timeout_seconds:
            status_resp = requests.get(status_url, headers=HEADERS, timeout=30)
            assert status_resp.status_code == 200, f"Status check failed with {status_resp.status_code}"
            status_json = status_resp.json()
            assert "status" in status_json, "Status response missing 'status'"
            status = status_json["status"]
            if status in ("completed", "failed"):
                break
            time.sleep(poll_interval)
            time_elapsed += poll_interval

        assert status == "completed", f"Template generation task did not complete successfully. Status: {status}"
        assert "result" in status_json, "Status response missing 'result' after completion"
        generated_template = status_json["result"]
        assert isinstance(generated_template, dict) and generated_template, "Generated template is invalid or empty"

        # Step 3: Save the generated template via API
        save_resp = requests.post(save_url, headers=HEADERS, json=generated_template, timeout=30)
        assert save_resp.status_code == 201 or save_resp.status_code == 200, \
            f"Saving template failed with status {save_resp.status_code}"
        save_resp_json = save_resp.json()
        assert "id" in save_resp_json, "Saved template response missing 'id'"
        template_id = save_resp_json["id"]

        # Verify saved template can be fetched correctly
        get_template_url = f"{BASE_URL}/api/question-templates/{template_id}/"
        get_resp = requests.get(get_template_url, headers=HEADERS, timeout=30)
        assert get_resp.status_code == 200, f"Fetching saved template failed with status {get_resp.status_code}"
        get_resp_json = get_resp.json()
        assert get_resp_json["id"] == template_id, "Fetched template ID mismatch"

    finally:
        # Cleanup: delete the created question template if created
        if 'template_id' in locals():
            delete_url = f"{BASE_URL}/api/question-templates/{template_id}/"
            try:
                delete_resp = requests.delete(delete_url, headers=HEADERS, timeout=30)
                assert delete_resp.status_code == 204, f"Failed to delete template with status {delete_resp.status_code}"
            except Exception:
                # Log or pass on errors in cleanup to avoid test failure due to cleanup
                pass


test_ai_chatbot_template_generation_and_status_check()