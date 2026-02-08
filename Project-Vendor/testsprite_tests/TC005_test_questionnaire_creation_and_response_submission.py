import requests
import uuid
import time

BASE_URL = "http://localhost:8000"
LOGIN_URL = f"{BASE_URL}/api/auth/login/"
ORGANIZATIONS_URL = f"{BASE_URL}/api/organizations/"
VENDORS_URL = f"{BASE_URL}/api/vendors/"
QUESTION_TEMPLATES_URL = f"{BASE_URL}/api/question-templates/"
QUESTIONNAIRES_URL = f"{BASE_URL}/api/questionnaires/"

USERNAME = "testsuperadmin"
PASSWORD = "testsuperadmin123"
TIMEOUT = 30

def test_questionnaire_creation_and_response_submission():
    # Login to get JWT token
    login_data = {"username": USERNAME, "password": PASSWORD}
    login_resp = requests.post(LOGIN_URL, json=login_data, timeout=TIMEOUT)
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    tokens = login_resp.json()
    assert "access" in tokens, "No access token found in login response"
    access_token = tokens["access"]
    headers = {"Authorization": f"Bearer {access_token}"}

    unique_suffix = str(uuid.uuid4())

    # Create Organization (needed to relate vendors etc.)
    org_data = {
        "name": f"TestOrg_{unique_suffix}",
        "description": "Organization created for testing",
    }
    org_resp = requests.post(ORGANIZATIONS_URL, json=org_data, headers=headers, timeout=TIMEOUT)
    assert org_resp.status_code == 201, f"Organization creation failed: {org_resp.text}"
    organization = org_resp.json()
    org_id = organization.get("id")
    assert org_id is not None, "Organization ID missing in creation response"

    # Create Vendor under org (with required fields)
    vendor_data = {
        "company_name": f"TestVendor_{unique_suffix}",
        "organization": org_id,
        "domain_name": f"testvendor{unique_suffix}.com",
        "company_website": f"https://testvendor{unique_suffix}.com",
        "contact_person_name": f"Contact Person {unique_suffix}",
        "contact_person_email": f"contact_{unique_suffix}@example.com",
        "project_category": "General",
        "country_of_operation": "USA",
        "industry_category": "Technology",
        "ownership_type": "Private"
    }
    vendor_resp = requests.post(VENDORS_URL, json=vendor_data, headers=headers, timeout=TIMEOUT)
    assert vendor_resp.status_code == 201, f"Vendor creation failed: {vendor_resp.text}"
    vendor = vendor_resp.json()
    vendor_id = vendor.get("id")
    assert vendor_id is not None, "Vendor ID missing in creation response"

    # Create Question Template
    question_template_data = {
        "title": f"TestQuestionTemplate_{unique_suffix}",
        "description": "Template for testing questionnaire creation",
        "instructions": "Please answer all questions",
        # additional required fields can be added here if any
    }
    qt_resp = requests.post(QUESTION_TEMPLATES_URL, json=question_template_data, headers=headers, timeout=TIMEOUT)
    assert qt_resp.status_code == 201, f"Question template creation failed: {qt_resp.text}"
    question_template = qt_resp.json()
    question_template_id = question_template.get("id")
    assert question_template_id is not None, "Question template ID missing"

    # To submit a response we need a questionnaire that references the template and vendor
    # Create Questionnaire
    questionnaire_data = {
        "title": f"TestQuestionnaire_{unique_suffix}",
        "description": "Questionnaire created for testing vendor response",
        "organization": org_id,
        "question_template": question_template_id,
        "vendors": [vendor_id],
        "is_public": True  # Assuming this makes questionnaire accessible publicly to vendor token
    }
    questionnaire_resp = requests.post(QUESTIONNAIRES_URL, json=questionnaire_data, headers=headers, timeout=TIMEOUT)
    assert questionnaire_resp.status_code == 201, f"Questionnaire creation failed: {questionnaire_resp.text}"
    questionnaire = questionnaire_resp.json()
    questionnaire_id = questionnaire.get("id")
    assert questionnaire_id is not None, "Questionnaire ID missing"

    # Get vendor accessible token or public token for the questionnaire
    vendor_token = None
    if "vendor_tokens" in questionnaire and questionnaire["vendor_tokens"]:
        vendor_token = questionnaire["vendor_tokens"][0]
    if not vendor_token:
        vendor_token = str(questionnaire_id)

    # Get questions from public JSON endpoint: GET /api/questionnaires/vendor/{token}/api/
    vendor_questionnaire_api_url = f"{QUESTIONNAIRES_URL}vendor/{vendor_token}/api/"
    resp = requests.get(vendor_questionnaire_api_url, timeout=TIMEOUT)
    assert resp.status_code == 200, f"Vendor questionnaire JSON retrieval failed: {resp.text}"
    questionnaire_data_public = resp.json()
    questions = questionnaire_data_public.get("questions")
    assert questions and isinstance(questions, list), "No questions found in questionnaire data"

    # Submit responses for questions; POST to /api/questionnaires/{questionnaire_id}/questions/{question_id}/response/
    try:
        for question in questions:
            question_id = question.get("id")
            assert question_id is not None, "Question ID missing"
            response_data = {"response": "Test answer"}

            response_url = f"{QUESTIONNAIRES_URL}{questionnaire_id}/questions/{question_id}/response/"
            post_resp = requests.post(response_url, json=response_data, timeout=TIMEOUT)
            assert post_resp.status_code in (200, 201), f"Response submission failed for question {question_id}: {post_resp.text}"
    finally:
        # Cleanup: Delete questionnaire
        delete_q_resp = requests.delete(f"{QUESTIONNAIRES_URL}{questionnaire_id}/", headers=headers, timeout=TIMEOUT)
        assert delete_q_resp.status_code in (204, 200), f"Questionnaire deletion failed: {delete_q_resp.text}"
        # Delete question template
        del_qt_resp = requests.delete(f"{QUESTION_TEMPLATES_URL}{question_template_id}/", headers=headers, timeout=TIMEOUT)
        assert del_qt_resp.status_code in (204, 200), f"Question template deletion failed: {del_qt_resp.text}"
        # Delete vendor
        del_vendor_resp = requests.delete(f"{VENDORS_URL}{vendor_id}/", headers=headers, timeout=TIMEOUT)
        assert del_vendor_resp.status_code in (204, 200), f"Vendor deletion failed: {del_vendor_resp.text}"
        # Delete organization
        del_org_resp = requests.delete(f"{ORGANIZATIONS_URL}{org_id}/", headers=headers, timeout=TIMEOUT)
        assert del_org_resp.status_code in (204, 200), f"Organization deletion failed: {del_org_resp.text}"

test_questionnaire_creation_and_response_submission()
