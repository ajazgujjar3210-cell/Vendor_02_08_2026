import requests

BASE_URL = "http://localhost:8000"
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzcwMzg3NzEwLCJpYXQiOjE3NzAzODY4MTAsImp0aSI6ImVmZjkwZWQ0YTEwOTQ3YjM4ZGU2ZDNmMjdmZDYwYTg4IiwidXNlcl9pZCI6Mn0.A9WJPy3KyXl5nDbqptIRQy7_Nid2BS8ryX31fo0vU_s"
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json",
    "Accept": "application/json"
}
TIMEOUT = 30

def test_question_template_creation_and_deletion():
    template_id = None
    try:
        # Create a new question template
        create_payload = {
            "name": "Test Template",
            "description": "Template created for testing purposes",
            "questions": [
                {
                    "text": "What is your security program?",
                    "type": "text",
                    "options": []
                }
            ]
        }
        create_resp = requests.post(
            f"{BASE_URL}/api/question-templates/",
            json=create_payload,
            headers=HEADERS,
            timeout=TIMEOUT,
        )
        assert create_resp.status_code == 201, f"Unexpected status code on create: {create_resp.status_code}"
        created_template = create_resp.json()
        template_id = created_template.get("id")
        assert template_id is not None, "Created template has no id"

        # Retrieve the created question template
        get_resp = requests.get(
            f"{BASE_URL}/api/question-templates/{template_id}/",
            headers=HEADERS,
            timeout=TIMEOUT,
        )
        assert get_resp.status_code == 200, f"Unexpected status code on get: {get_resp.status_code}"
        get_data = get_resp.json()
        assert get_data.get("id") == template_id, "Retrieved template id does not match"

        # Update the question template
        update_payload = {
            "name": "Updated Test Template",
            "description": "Template updated for testing purposes",
            "questions": [
                {
                    "text": "What is your updated security program?",
                    "type": "text",
                    "options": []
                }
            ]
        }
        update_resp = requests.put(
            f"{BASE_URL}/api/question-templates/{template_id}/",
            json=update_payload,
            headers=HEADERS,
            timeout=TIMEOUT,
        )
        assert update_resp.status_code == 200, f"Unexpected status code on update: {update_resp.status_code}"
        updated_data = update_resp.json()
        assert updated_data.get("name") == update_payload["name"], "Template name not updated correctly"
        assert updated_data.get("description") == update_payload["description"], "Template description not updated correctly"

    finally:
        # Delete the created question template
        if template_id:
            delete_resp = requests.delete(
                f"{BASE_URL}/api/question-templates/{template_id}/",
                headers=HEADERS,
                timeout=TIMEOUT,
            )
            assert delete_resp.status_code == 204 or delete_resp.status_code == 200, \
                f"Unexpected status code on delete: {delete_resp.status_code}"

test_question_template_creation_and_deletion()