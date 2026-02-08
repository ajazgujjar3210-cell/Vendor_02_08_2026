import requests
import uuid
import time

BASE_URL = "http://localhost:8000"
LOGIN_URL = f"{BASE_URL}/api/auth/login/"
ORG_URL = f"{BASE_URL}/api/organizations/"
VENDOR_URL = f"{BASE_URL}/api/vendors/"
QUESTIONNAIRE_URL = f"{BASE_URL}/api/questionnaires/"
AI_GENERATE_URL = f"{BASE_URL}/api/ai-chatbot/generate-template/"
AI_STATUS_URL_TEMPLATE = f"{BASE_URL}/api/ai-chatbot/template-status/{{}}/"
AI_SAVE_URL = f"{BASE_URL}/api/ai-chatbot/save-template/"

USERNAME = "testsuperadmin"
PASSWORD = "testsuperadmin123"

TIMEOUT = 30

def test_ai_chatbot_template_generation_and_status():
    # Login to get JWT token
    login_resp = requests.post(
        LOGIN_URL,
        json={"username": USERNAME, "password": PASSWORD},
        timeout=TIMEOUT,
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    tokens = login_resp.json()
    access_token = tokens.get("access")
    assert access_token, "Access token missing in login response"
    headers = {"Authorization": f"Bearer {access_token}"}

    # Create unique organization (requirement)
    unique_org_name = f"TestOrg_{uuid.uuid4()}"
    org_payload = {
        "name": unique_org_name,
        "contact_person_email": "contact@example.com"
    }
    org_resp = requests.post(ORG_URL, json=org_payload, headers=headers, timeout=TIMEOUT)
    assert org_resp.status_code == 201, f"Organization creation failed: {org_resp.text}"
    org_id = org_resp.json().get("id")
    assert org_id, "Organization ID missing"

    # Create vendor under organization (vendor requires company_name and org reference plus required fields)
    vendor_payload = {
        "company_name": f"Vendor_{uuid.uuid4()}",
        "organization": org_id,
        "contact_person_email": "vendor_contact@example.com",
        "domain_name": "examplevendor.com",
        "company_website": "https://www.examplevendor.com",
        "contact_person_name": "Vendor Contact",
        "project_category": "IT Services",
        "country_of_operation": "USA",
        "industry_category": "Technology",
        "ownership_type": "Private"
    }
    vendor_resp = requests.post(VENDOR_URL, json=vendor_payload, headers=headers, timeout=TIMEOUT)
    assert vendor_resp.status_code == 201, f"Vendor creation failed: {vendor_resp.text}"
    vendor_id = vendor_resp.json().get("id")
    assert vendor_id, "Vendor ID missing"

    # Create questionnaire (requires vendor_id)
    questionnaire_payload = {
        "title": f"Questionnaire_{uuid.uuid4()}",
        "vendor": vendor_id,
        "description": "AI template generation test questionnaire"
    }
    questionnaire_resp = requests.post(QUESTIONNAIRE_URL, json=questionnaire_payload, headers=headers, timeout=TIMEOUT)
    assert questionnaire_resp.status_code == 201, f"Questionnaire creation failed: {questionnaire_resp.text}"
    questionnaire_id = questionnaire_resp.json().get("id")
    assert questionnaire_id, "Questionnaire ID missing"

    try:
        # Step 1: Generate AI-powered question template
        generate_payload = {
            "questionnaire_id": questionnaire_id,
            "vendor_id": vendor_id,
            "prompt": "Generate a cybersecurity vendor risk assessment question template."
        }
        generate_resp = requests.post(AI_GENERATE_URL, json=generate_payload, headers=headers, timeout=TIMEOUT)
        assert generate_resp.status_code == 202 or generate_resp.status_code == 200, f"AI generation failed: {generate_resp.text}"
        gen_data = generate_resp.json()
        task_id = gen_data.get("task_id")
        assert task_id, "task_id missing in AI generate response"

        # Step 2: Poll for template generation status until finished or timeout ~60s
        status = None
        for _ in range(12):
            status_resp = requests.get(AI_STATUS_URL_TEMPLATE.format(task_id), headers=headers, timeout=TIMEOUT)
            assert status_resp.status_code == 200, f"Status check failed: {status_resp.text}"
            status_json = status_resp.json()
            status = status_json.get("status")
            if status == "completed":
                generated_template = status_json.get("generated_template")
                assert generated_template, "Generated template missing when status completed"
                break
            elif status == "failed":
                assert False, f"AI template generation failed: {status_json}"
            time.sleep(5)
        else:
            assert False, "Timeout waiting for AI template generation to complete"

        # Step 3: Save the generated template
        save_payload = {
            "questionnaire_id": questionnaire_id,
            "template_data": generated_template
        }
        save_resp = requests.post(AI_SAVE_URL, json=save_payload, headers=headers, timeout=TIMEOUT)
        assert save_resp.status_code == 201, f"Saving AI generated template failed: {save_resp.text}"
        saved_template_resp_json = save_resp.json()
        saved_template_id = saved_template_resp_json.get("id")
        assert saved_template_id, "Saved template ID missing"

    finally:
        # Cleanup: delete created questionnaire, vendor, and organization
        if 'questionnaire_id' in locals():
            requests.delete(f"{QUESTIONNAIRE_URL}{questionnaire_id}/", headers=headers, timeout=TIMEOUT)
        if 'vendor_id' in locals():
            requests.delete(f"{VENDOR_URL}{vendor_id}/", headers=headers, timeout=TIMEOUT)
        if 'org_id' in locals():
            requests.delete(f"{ORG_URL}{org_id}/", headers=headers, timeout=TIMEOUT)

test_ai_chatbot_template_generation_and_status()
