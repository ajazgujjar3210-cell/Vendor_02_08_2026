import requests
import uuid
import time

BASE_URL = "http://localhost:8000"
AUTH_USER = "testsuperadmin"
AUTH_PASS = "testsuperadmin123"
TIMEOUT = 30

def test_assessment_workflow():
    session = requests.Session()
    # 1. Authenticate and get Bearer token using login endpoint
    login_resp = session.post(
        f"{BASE_URL}/api/auth/login/",
        json={"username": AUTH_USER, "password": AUTH_PASS},
        timeout=TIMEOUT
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    tokens = login_resp.json()
    access_token = tokens.get("access")
    assert access_token, "Access token missing in login response"
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}

    # Helper to create vendor (needed for assessment)
    def create_vendor():
        unique_suffix = str(uuid.uuid4())
        vendor_data = {
            "company_name": f"Vendor_{unique_suffix}",
            "contact_person_email": f"contact_{unique_suffix}@example.com",
            "domain_name": f"vendor{unique_suffix}.com",
            "company_website": f"https://www.vendor{unique_suffix}.com",
            "contact_person_name": f"Contact {unique_suffix}",
            "project_category": "category_1",
            "country_of_operation": "USA",
            "industry_category": "software",
            "ownership_type": "private"
        }
        resp = session.post(f"{BASE_URL}/api/vendors/", json=vendor_data, headers=headers, timeout=TIMEOUT)
        assert resp.status_code == 201, f"Vendor creation failed: {resp.text}"
        return resp.json()["id"]

    # Helper to create questionnaire (needed for assessment)
    def create_questionnaire():
        unique_suffix = str(uuid.uuid4())
        questionnaire_data = {
            "title": f"Questionnaire_{unique_suffix}",
            "description": "Test questionnaire for assessment workflow"
        }
        resp = session.post(f"{BASE_URL}/api/questionnaires/", json=questionnaire_data, headers=headers, timeout=TIMEOUT)
        assert resp.status_code == 201, f"Questionnaire creation failed: {resp.text}"
        return resp.json()["id"]

    # Helper to create project (needed for assessment)
    def create_project():
        unique_suffix = str(uuid.uuid4())
        project_data = {
            "project_name": f"Project_{unique_suffix}",
            "description": "Test project for assessment workflow"
        }
        resp = session.post(f"{BASE_URL}/api/assessments/projects/", json=project_data, headers=headers, timeout=TIMEOUT)
        assert resp.status_code == 201, f"Project creation failed: {resp.text}"
        return resp.json()["id"]

    # Create prerequisite resources
    vendor_id = create_vendor()
    questionnaire_id = create_questionnaire()
    project_id = create_project()

    assessment_id = None
    try:
        # Step 1: Create assessment
        assessment_data = {
            "project": project_id,
            "vendor": vendor_id,
            "questionnaire": questionnaire_id,
            "status": "draft"  # Assuming "draft" is a valid enum in backend
        }
        resp = session.post(f"{BASE_URL}/api/assessments/", json=assessment_data, headers=headers, timeout=TIMEOUT)
        assert resp.status_code == 201, f"Assessment creation failed: {resp.text}"
        assessment = resp.json()
        assessment_id = assessment.get("id")
        assert assessment_id, "Assessment ID missing after creation"
        assert assessment["project"] == project_id
        assert assessment["vendor"] == vendor_id
        assert assessment["questionnaire"] == questionnaire_id
        assert assessment["status"] == "draft"

        # Step 2: Update assessment - change status to 'in_progress' (assuming valid enum)
        updated_data = assessment.copy()
        updated_data["status"] = "in_progress"
        resp = session.put(f"{BASE_URL}/api/assessments/{assessment_id}/", json=updated_data, headers=headers, timeout=TIMEOUT)
        assert resp.status_code == 200, f"Assessment update failed: {resp.text}"
        updated_assessment = resp.json()
        assert updated_assessment["status"] == "in_progress"

        # Step 3: Retrieve assessment
        resp = session.get(f"{BASE_URL}/api/assessments/{assessment_id}/", headers=headers, timeout=TIMEOUT)
        assert resp.status_code == 200, f"Assessment retrieval failed: {resp.text}"
        retrieved = resp.json()
        assert retrieved["id"] == assessment_id

    finally:
        # Step 4: Cleanup - delete assessment and created resources
        if assessment_id:
            del_resp = session.delete(f"{BASE_URL}/api/assessments/{assessment_id}/", headers=headers, timeout=TIMEOUT)
            assert del_resp.status_code in [200, 204], f"Assessment deletion failed: {del_resp.text}"
        # Delete project
        try:
            del_proj = session.delete(f"{BASE_URL}/api/assessments/projects/{project_id}/", headers=headers, timeout=TIMEOUT)
            assert del_proj.status_code in [200, 204]
        except:
            pass
        # Delete questionnaire
        try:
            del_q = session.delete(f"{BASE_URL}/api/questionnaires/{questionnaire_id}/", headers=headers, timeout=TIMEOUT)
            assert del_q.status_code in [200, 204]
        except:
            pass
        # Delete vendor
        try:
            del_vendor = session.delete(f"{BASE_URL}/api/vendors/{vendor_id}/", headers=headers, timeout=TIMEOUT)
            assert del_vendor.status_code in [200, 204]
        except:
            pass

test_assessment_workflow()
