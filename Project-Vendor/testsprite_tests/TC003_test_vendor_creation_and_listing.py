import requests
import uuid
import time

BASE_URL = "http://localhost:8000"
LOGIN_URL = f"{BASE_URL}/api/auth/login/"
VENDOR_URL = f"{BASE_URL}/api/vendors/"
QUESTIONS_TEMPLATES_URL = f"{BASE_URL}/api/question-templates/"
QUESTIONNAIRES_URL = f"{BASE_URL}/api/questionnaires/"

USERNAME = "testsuperadmin"
PASSWORD = "testsuperadmin123"
TIMEOUT = 30

def test_vendor_creation_and_listing():
    # Authenticate and get JWT token
    login_payload = {"username": USERNAME, "password": PASSWORD}
    login_resp = requests.post(LOGIN_URL, json=login_payload, timeout=TIMEOUT)
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    tokens = login_resp.json()
    access_token = tokens.get("access")
    assert access_token, "No access token received"

    headers = {"Authorization": f"Bearer {access_token}"}

    # Step 1: Create a question template (mandatory to have an existing questionnaire)
    # Added required 'category' field to question template payload

    unique_question_template_name = f"Test Question Template {uuid.uuid4()}"
    question_template_payload = {
        "name": unique_question_template_name,
        "description": "Template for testing vendor creation",
        "category": "security",
        "questions": []
    }
    create_template_resp = requests.post(
        QUESTIONS_TEMPLATES_URL, json=question_template_payload, headers=headers, timeout=TIMEOUT)
    assert create_template_resp.status_code == 201, f"Failed to create question template: {create_template_resp.text}"
    question_template_id = create_template_resp.json().get('id')
    assert question_template_id, "No question_template id returned"

    # Step 2: Create a questionnaire referencing this question template
    unique_questionnaire_name = f"Test Questionnaire {uuid.uuid4()}"
    questionnaire_payload = {
        "name": unique_questionnaire_name,
        "question_template": question_template_id
    }
    create_questionnaire_resp = requests.post(
        QUESTIONNAIRES_URL, json=questionnaire_payload, headers=headers, timeout=TIMEOUT)
    assert create_questionnaire_resp.status_code == 201, f"Failed to create questionnaire: {create_questionnaire_resp.text}"
    questionnaire_id = create_questionnaire_resp.json().get('id')
    assert questionnaire_id, "No questionnaire id returned"

    # Step 3: Create the vendor with unique company name and contact email, referencing the org (via auth user) and questionnaire.
    unique_company_name = f"Test Vendor {uuid.uuid4()}"
    unique_contact_email = f"contact_{uuid.uuid4().hex[:8]}@example.com"
    vendor_payload = {
        "company_name": unique_company_name,
        "contact_person_email": unique_contact_email,
        "questionnaire": questionnaire_id  # refer existing questionnaire id per instructions
    }

    created_vendor_id = None

    try:
        create_vendor_resp = requests.post(
            VENDOR_URL, json=vendor_payload, headers=headers, timeout=TIMEOUT)
        assert create_vendor_resp.status_code == 201, f"Failed to create vendor: {create_vendor_resp.text}"
        vendor_data = create_vendor_resp.json()
        created_vendor_id = vendor_data.get("id")
        assert created_vendor_id, "Created vendor id missing"

        # Step 4: List vendors with filtering and search capabilities
        # Test filtering by company_name (exact or partial)
        params = {"search": unique_company_name[:8]}  # partial search to test search capability
        list_vendors_resp = requests.get(VENDOR_URL, headers=headers, params=params, timeout=TIMEOUT)
        assert list_vendors_resp.status_code == 200, f"Failed to list vendors: {list_vendors_resp.text}"
        list_data = list_vendors_resp.json()

        # Handle paginated response or plain list
        vendors_list = None
        if isinstance(list_data, dict) and "results" in list_data:
            vendors_list = list_data["results"]
        elif isinstance(list_data, list):
            vendors_list = list_data
        else:
            assert False, f"Unexpected vendor list response format: {list_data}"

        assert any(v.get("id") == created_vendor_id for v in vendors_list), "Created vendor not found in vendor list with search/filter"

    finally:
        # Cleanup created resources
        if created_vendor_id:
            del_resp = requests.delete(f"{VENDOR_URL}{created_vendor_id}/", headers=headers, timeout=TIMEOUT)
            assert del_resp.status_code in (204, 200, 202), f"Failed to delete vendor: {del_resp.text}"

        if questionnaire_id:
            del_q_resp = requests.delete(f"{QUESTIONNAIRES_URL}{questionnaire_id}/", headers=headers, timeout=TIMEOUT)
            assert del_q_resp.status_code in (204, 200, 202), f"Failed to delete questionnaire: {del_q_resp.text}"

        if question_template_id:
            del_t_resp = requests.delete(f"{QUESTIONS_TEMPLATES_URL}{question_template_id}/", headers=headers, timeout=TIMEOUT)
            assert del_t_resp.status_code in (204, 200, 202), f"Failed to delete question template: {del_t_resp.text}"

test_vendor_creation_and_listing()
