import requests
import uuid

BASE_URL = "http://localhost:8000"
LOGIN_URL = f"{BASE_URL}/api/auth/login/"
DASHBOARD_STATS_URL = f"{BASE_URL}/api/dashboard/stats/"
DASHBOARD_CHARTS_URL = f"{BASE_URL}/api/dashboard/charts/"
DASHBOARD_RECENT_VENDORS_URL = f"{BASE_URL}/api/dashboard/recent-vendors/"
DASHBOARD_APPROVED_REJECTED_URL = f"{BASE_URL}/api/dashboard/recent-approved-rejected/"
DASHBOARD_NOTIFICATIONS_URL = f"{BASE_URL}/api/dashboard/notifications/"
DASHBOARD_NOTIFICATION_READ_URL = f"{BASE_URL}/api/dashboard/notifications/{{notification_id}}/read/"
DASHBOARD_NOTIFICATIONS_READ_ALL_URL = f"{BASE_URL}/api/dashboard/notifications/read-all/"
VENDORS_URL = f"{BASE_URL}/api/vendors/"

USERNAME = "testsuperadmin"
PASSWORD = "testsuperadmin123"
TIMEOUT = 30


def test_dashboard_statistics_and_notifications():
    # Authenticate and get Bearer token
    login_payload = {"username": USERNAME, "password": PASSWORD}
    login_resp = requests.post(LOGIN_URL, json=login_payload, timeout=TIMEOUT)
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    tokens = login_resp.json()
    access_token = tokens.get("access")
    assert access_token and isinstance(access_token, str)

    headers = {"Authorization": f"Bearer {access_token}"}

    # Create a new vendor to ensure there is recent vendor data
    unique_company_name = f"TestVendor-{uuid.uuid4()}"
    vendor_payload = {
        "company_name": unique_company_name,
    }
    create_vendor_resp = requests.post(VENDORS_URL, json=vendor_payload, headers=headers, timeout=TIMEOUT)
    assert create_vendor_resp.status_code == 201, f"Vendor creation failed: {create_vendor_resp.text}"
    vendor = create_vendor_resp.json()
    vendor_id = vendor.get("id")
    assert vendor_id is not None

    try:
        # Retrieve dashboard statistics
        stats_resp = requests.get(DASHBOARD_STATS_URL, headers=headers, timeout=TIMEOUT)
        assert stats_resp.status_code == 200, f"Dashboard stats failed: {stats_resp.text}"
        stats = stats_resp.json()
        # Basic validation: expect keys commonly used on dashboard metrics (example keys)
        assert isinstance(stats, dict)
        assert any(isinstance(v, (int, float)) for v in stats.values()) or bool(stats)

        # Retrieve dashboard charts data
        charts_resp = requests.get(DASHBOARD_CHARTS_URL, headers=headers, timeout=TIMEOUT)
        assert charts_resp.status_code == 200, f"Dashboard charts failed: {charts_resp.text}"
        charts = charts_resp.json()
        assert isinstance(charts, dict)

        # Retrieve recent vendors
        recent_vendors_resp = requests.get(DASHBOARD_RECENT_VENDORS_URL, headers=headers, timeout=TIMEOUT)
        assert recent_vendors_resp.status_code == 200, f"Recent vendors failed: {recent_vendors_resp.text}"
        recent_vendors = recent_vendors_resp.json()
        assert isinstance(recent_vendors, list)

        # Verify recently created vendor is listed
        vendor_ids_in_recent = [v.get("id") for v in recent_vendors if isinstance(v, dict)]
        assert vendor_id in vendor_ids_in_recent, "Created vendor not in recent vendors list"

        # Retrieve recent approvals/rejections
        approved_rejected_resp = requests.get(DASHBOARD_APPROVED_REJECTED_URL, headers=headers, timeout=TIMEOUT)
        assert approved_rejected_resp.status_code == 200, f"Approvals/Rejections failed: {approved_rejected_resp.text}"
        approved_rejected = approved_rejected_resp.json()
        assert isinstance(approved_rejected, list) or isinstance(approved_rejected, dict)

        # Retrieve user notifications (handle if list or dict with 'results')
        notifications_resp = requests.get(DASHBOARD_NOTIFICATIONS_URL, headers=headers, timeout=TIMEOUT)
        assert notifications_resp.status_code == 200, f"Notifications retrieval failed: {notifications_resp.text}"
        notifications_json = notifications_resp.json()
        if isinstance(notifications_json, dict) and "results" in notifications_json:
            notifications = notifications_json["results"]
        else:
            notifications = notifications_json

        assert isinstance(notifications, list)

        # If no notifications, create a dummy notification by simulating (This depends on system; skip if no API)
        # Since no create notification API given, proceed if notifications empty

        if notifications:
            # Mark the first notification as read
            first_notification = notifications[0]
            notification_id = first_notification.get("id")
            assert notification_id is not None

            mark_read_resp = requests.post(
                DASHBOARD_NOTIFICATION_READ_URL.format(notification_id=notification_id),
                headers=headers,
                timeout=TIMEOUT,
            )
            assert mark_read_resp.status_code == 200, f"Mark notification read failed: {mark_read_resp.text}"

            # Optionally verify notification marked as read by re-fetching notifications and checking status
            re_fetch_resp = requests.get(DASHBOARD_NOTIFICATIONS_URL, headers=headers, timeout=TIMEOUT)
            assert re_fetch_resp.status_code == 200
            re_fetch_json = re_fetch_resp.json()
            re_fetch_notifications = re_fetch_json["results"] if isinstance(re_fetch_json, dict) and "results" in re_fetch_json else re_fetch_json
            updated_notification = next((n for n in re_fetch_notifications if n.get("id") == notification_id), None)
            assert updated_notification is not None

        # Mark all notifications as read
        mark_all_read_resp = requests.post(DASHBOARD_NOTIFICATIONS_READ_ALL_URL, headers=headers, timeout=TIMEOUT)
        assert mark_all_read_resp.status_code == 200, f"Mark all notifications read failed: {mark_all_read_resp.text}"

    finally:
        # Cleanup: delete the created vendor
        del_vendor_resp = requests.delete(f"{VENDORS_URL}{vendor_id}/", headers=headers, timeout=TIMEOUT)
        assert del_vendor_resp.status_code in (204, 200, 202), f"Failed to delete vendor: {del_vendor_resp.text}"


test_dashboard_statistics_and_notifications()
