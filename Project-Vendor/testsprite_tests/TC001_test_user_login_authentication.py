import requests

def test_user_login_authentication():
    base_url = "http://localhost:8000"
    login_url = f"{base_url}/api/auth/login/"
    login_data = {
        "username": "testsuperadmin",
        "password": "testsuperadmin123"
    }
    headers = {
        "Content-Type": "application/json"
    }
    try:
        response = requests.post(login_url, json=login_data, headers=headers, timeout=30)
    except requests.RequestException as e:
        assert False, f"HTTP request failed: {e}"

    assert response.status_code == 200, f"Expected status code 200, got {response.status_code}"

    try:
        json_response = response.json()
    except ValueError:
        assert False, "Response is not valid JSON"

    assert "access" in json_response and isinstance(json_response["access"], str) and len(json_response["access"]) > 0, \
        "Access token missing or invalid in response"
    assert "refresh" in json_response and isinstance(json_response["refresh"], str) and len(json_response["refresh"]) > 0, \
        "Refresh token missing or invalid in response"

test_user_login_authentication()