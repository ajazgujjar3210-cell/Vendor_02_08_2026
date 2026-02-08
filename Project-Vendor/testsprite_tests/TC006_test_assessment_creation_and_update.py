import requests

BASE_URL = "http://localhost:8000"
TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzcwMzg3NzEwLCJpYXQiOjE3NzAzODY4MTAsImp0aSI6ImVmZjkwZWQ0YTEwOTQ3YjM4ZGU2ZDNmMjdmZDYwYTg4IiwidXNlcl9pZCI6Mn0.A9WJPy3KyXl5nDbqptIRQy7_Nid2BS8ryX31fo0vU_s"
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json",
    "Accept": "application/json",
}

def test_assessment_creation_and_update():
    project_id = None
    assessment_id = None
    try:
        # Step 1: Create Project
        project_payload = {
            "name": "Test Project for Assessment",
            "description": "Project created for testing assessment creation and update."
        }
        project_resp = requests.post(
            f"{BASE_URL}/api/assessments/projects/",
            headers=HEADERS,
            json=project_payload,
            timeout=30
        )
        assert project_resp.status_code == 201, f"Project creation failed: {project_resp.text}"
        project_data = project_resp.json()
        project_id = project_data.get("id")
        assert project_id is not None, "Project ID not returned on creation"

        # Step 2: Create Assessment
        assessment_payload = {
            "name": "Test Assessment",
            "project": project_id,
            "description": "Assessment created for testing",
        }
        assessment_resp = requests.post(
            f"{BASE_URL}/api/assessments/",
            headers=HEADERS,
            json=assessment_payload,
            timeout=30
        )
        assert assessment_resp.status_code == 201, f"Assessment creation failed: {assessment_resp.text}"
        assessment_data = assessment_resp.json()
        assessment_id = assessment_data.get("id")
        assert assessment_id is not None, "Assessment ID not returned on creation"
        assert assessment_data.get("name") == assessment_payload["name"]
        assert assessment_data.get("project") == project_id

        # Step 3: Retrieve Assessment
        get_assessment_resp = requests.get(
            f"{BASE_URL}/api/assessments/{assessment_id}/",
            headers=HEADERS,
            timeout=30
        )
        assert get_assessment_resp.status_code == 200, f"Failed to get assessment: {get_assessment_resp.text}"
        get_assessment_data = get_assessment_resp.json()
        assert get_assessment_data.get("id") == assessment_id

        # Step 4: Update Assessment
        updated_name = "Updated Test Assessment"
        update_payload = {
            "name": updated_name,
            "project": project_id,
            "description": "Updated assessment description"
        }
        update_resp = requests.put(
            f"{BASE_URL}/api/assessments/{assessment_id}/",
            headers=HEADERS,
            json=update_payload,
            timeout=30
        )
        assert update_resp.status_code == 200, f"Assessment update failed: {update_resp.text}"
        updated_data = update_resp.json()
        assert updated_data.get("name") == updated_name

        # Step 5: Delete Assessment
        delete_resp = requests.delete(
            f"{BASE_URL}/api/assessments/{assessment_id}/",
            headers=HEADERS,
            timeout=30
        )
        assert delete_resp.status_code == 204, f"Assessment deletion failed: {delete_resp.text}"
        assessment_id = None  # Mark as deleted now

    finally:
        # Cleanup assessment if still exists
        if assessment_id is not None:
            try:
                requests.delete(
                    f"{BASE_URL}/api/assessments/{assessment_id}/",
                    headers=HEADERS,
                    timeout=30
                )
            except Exception:
                pass

        # Cleanup project if created
        if project_id is not None:
            try:
                requests.delete(
                    f"{BASE_URL}/api/assessments/projects/{project_id}/",
                    headers=HEADERS,
                    timeout=30
                )
            except Exception:
                pass

test_assessment_creation_and_update()