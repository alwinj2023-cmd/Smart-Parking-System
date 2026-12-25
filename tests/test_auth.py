import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# Provide deterministic test configuration before importing app.
os.environ.setdefault("PARKING_SECRET_KEY", "test-secret-key-for-unit-tests")
os.environ.setdefault("PARKING_STAFF_PASSWORD", "test-staff-password")
os.environ["PARKING_HTTPS"] = "0"
os.environ.pop("GOOGLE_CLIENT_ID", None)
os.environ.pop("GOOGLE_CLIENT_SECRET", None)

import app as parking_app


class SmartParkingAuthTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db = parking_app.DATABASE
        parking_app.DATABASE = Path(self.temp_dir.name) / "test_parking.db"
        parking_app.initialize_database()
        parking_app.app.config["TESTING"] = True
        self.client = parking_app.app.test_client()

    def tearDown(self):
        parking_app.DATABASE = self.original_db
        self.temp_dir.cleanup()

    def _extract_csrf_token(self, html):
        match = re.search(
            r'name="csrf_token"\s+value="([^"]+)"',
            html
        )
        self.assertIsNotNone(match, "Expected csrf_token hidden input in form")
        return match.group(1)

    def test_homepage_renders_role_selection(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("Customer Portal", body)
        self.assertIn("Staff Portal", body)
        self.assertIn("Customer Login", body)
        self.assertIn("Staff Login", body)
        self.assertIn("/customer/login", body)
        self.assertIn("/staff/login", body)

    def test_unauthenticated_users_cannot_bypass_login(self):
        for path, expected_target in [
            ("/customer", "/customer/login"),
            ("/staff/dashboard", "/staff/login"),
            ("/history", "/staff/login"),
        ]:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 302)
            self.assertIn(expected_target, response.headers["Location"])

        for api_path in [
            "/api/slots",
            "/api/events",
            "/api/sessions",
            "/api/analytics",
            "/api/analytics/daily",
            "/api/analytics/peak-hours",
        ]:
            response = self.client.get(api_path)
            self.assertEqual(response.status_code, 401)

        post_resp = self.client.post(
            "/api/slots/1",
            json={"status": "occupied"}
        )
        self.assertEqual(post_resp.status_code, 401)

    def test_google_oauth_unconfigured_is_honest_and_has_no_bypass(self):
        login_page = self.client.get("/customer/login")
        self.assertEqual(login_page.status_code, 200)
        self.assertIn(
            "Google OAuth Not Configured Yet",
            login_page.get_data(as_text=True)
        )

        oauth_start = self.client.get("/customer/login/google")
        self.assertEqual(oauth_start.status_code, 503)

        oauth_callback = self.client.get("/customer/auth/callback")
        self.assertEqual(oauth_callback.status_code, 503)

        with self.client.session_transaction() as sess:
            self.assertFalse(sess.get("is_customer", False))

    def test_google_oauth_callback_authenticates_verified_customer(self):
        class FakeGoogleOAuth:
            def authorize_access_token(self):
                return {
                    "userinfo": {
                        "sub": "google-sub-123",
                        "email": "driver@example.com",
                        "name": "Test Driver",
                        "email_verified": True,
                    }
                }

        with patch.object(parking_app, "google_oauth", FakeGoogleOAuth()):
            response = self.client.get("/customer/auth/callback")
            self.assertEqual(response.status_code, 302)
            self.assertIn("/customer", response.headers["Location"])

        dashboard = self.client.get("/customer")
        self.assertEqual(dashboard.status_code, 200)
        body = dashboard.get_data(as_text=True)
        self.assertIn("Test Driver", body)
        self.assertIn("Smart Parking Assistant", body)
        self.assertIn("Visitor Information", body)

    def test_google_oauth_callback_rejects_cancelled_and_unverified_users(self):
        class UnverifiedGoogleOAuth:
            def authorize_access_token(self):
                return {
                    "userinfo": {
                        "sub": "google-sub-456",
                        "email": "unverified@example.com",
                        "email_verified": False,
                    }
                }

        with patch.object(parking_app, "google_oauth", UnverifiedGoogleOAuth()):
            cancelled = self.client.get("/customer/auth/callback?error=access_denied")
            self.assertEqual(cancelled.status_code, 302)
            self.assertIn("/customer/login", cancelled.headers["Location"])

            unverified = self.client.get("/customer/auth/callback")
            self.assertEqual(unverified.status_code, 302)
            self.assertIn("/customer/login", unverified.headers["Location"])

        with self.client.session_transaction() as sess:
            self.assertFalse(sess.get("is_customer", False))

    def test_customer_permissions_are_strictly_readonly_and_isolated(self):
        with self.client.session_transaction() as sess:
            sess["is_customer"] = True
            sess["customer_email"] = "customer@example.com"
            sess["customer_name"] = "Customer User"

        # Allowed customer endpoints
        self.assertEqual(self.client.get("/customer").status_code, 200)
        slots_resp = self.client.get("/api/slots")
        self.assertEqual(slots_resp.status_code, 200)
        self.assertEqual(len(slots_resp.get_json()), 10)

        # Homepage ALWAYS displays role-selection even when customer is signed in
        home_resp = self.client.get("/")
        self.assertEqual(home_resp.status_code, 200)
        home_body = home_resp.get_data(as_text=True)
        self.assertIn("Customer Portal", home_body)
        self.assertIn("Staff Portal", home_body)

        # Staff pages and APIs are forbidden/blocked for customers
        for staff_page in ["/staff/dashboard", "/history"]:
            resp = self.client.get(staff_page)
            self.assertEqual(resp.status_code, 302)
            self.assertIn("/staff/login", resp.headers["Location"])

        self.assertEqual(
            self.client.post("/api/slots/1", json={"status": "occupied"}).status_code,
            401
        )
        for staff_api in [
            "/api/events",
            "/api/sessions",
            "/api/analytics",
            "/api/analytics/daily",
            "/api/analytics/peak-hours",
        ]:
            self.assertEqual(self.client.get(staff_api).status_code, 401)

        # Customer logout requires valid CSRF token and redirects to /
        bad_logout = self.client.post("/customer/logout", data={})
        self.assertEqual(bad_logout.status_code, 403)

        page_html = self.client.get("/customer").get_data(as_text=True)
        csrf_token = self._extract_csrf_token(page_html)
        logout_resp = self.client.post(
            "/customer/logout",
            data={"csrf_token": csrf_token}
        )
        self.assertEqual(logout_resp.status_code, 302)
        self.assertTrue(logout_resp.headers["Location"].endswith("/"))

        self.assertEqual(self.client.get("/api/slots").status_code, 401)

    def test_staff_authentication_workflow_and_logout_redirect(self):
        bad_login = self.client.post(
            "/staff/login",
            data={"password": "wrong-password"}
        )
        self.assertEqual(bad_login.status_code, 401)

        login_resp = self.client.post(
            "/staff/login",
            data={"password": parking_app.STAFF_PASSWORD}
        )
        self.assertEqual(login_resp.status_code, 302)
        self.assertIn("/staff/dashboard", login_resp.headers["Location"])

        # Staff can access dashboard, history, slots, and update slot status
        dash_resp = self.client.get("/staff/dashboard")
        self.assertEqual(dash_resp.status_code, 200)
        self.assertEqual(self.client.get("/history").status_code, 200)
        self.assertEqual(self.client.get("/api/slots").status_code, 200)

        update_resp = self.client.post(
            "/api/slots/1",
            json={"status": "occupied"}
        )
        self.assertEqual(update_resp.status_code, 200)
        self.assertEqual(update_resp.get_json()["status"], "occupied")

        events_resp = self.client.get("/api/events")
        self.assertEqual(events_resp.status_code, 200)
        self.assertEqual(len(events_resp.get_json()), 1)

        # Homepage ALWAYS displays role-selection even when staff is signed in
        home_resp = self.client.get("/")
        self.assertEqual(home_resp.status_code, 200)
        home_body = home_resp.get_data(as_text=True)
        self.assertIn("Customer Portal", home_body)
        self.assertIn("Staff Portal", home_body)

        # Staff visiting /customer stays in staff dashboard
        cust_resp = self.client.get("/customer")
        self.assertEqual(cust_resp.status_code, 302)
        self.assertIn("/staff/dashboard", cust_resp.headers["Location"])

        # Staff logout requires CSRF and redirects to /
        csrf_token = self._extract_csrf_token(dash_resp.get_data(as_text=True))
        logout_resp = self.client.post(
            "/staff/logout",
            data={"csrf_token": csrf_token}
        )
        self.assertEqual(logout_resp.status_code, 302)
        self.assertTrue(logout_resp.headers["Location"].endswith("/"))

        self.assertEqual(self.client.get("/api/analytics").status_code, 401)


if __name__ == "__main__":
    unittest.main()
