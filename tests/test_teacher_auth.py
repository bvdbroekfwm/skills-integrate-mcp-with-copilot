import copy
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from src import app as app_module
from src import manage_teachers


class TeacherAuthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.teacher_hash = app_module.password_hash.hash("a test password")

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.original_file = app_module.teachers_file
        self.original_activities = copy.deepcopy(app_module.activities)
        self.addCleanup(self.restore_state)
        app_module.teachers_file = Path(self.directory.name) / "teachers.json"
        app_module.teachers_file.write_text(
            json.dumps({"teacher": self.teacher_hash}), encoding="utf-8"
        )
        app_module.sessions.clear()
        self.client = TestClient(app_module.app)
        self.addCleanup(self.client.close)

    def restore_state(self):
        app_module.teachers_file = self.original_file
        app_module.activities.clear()
        app_module.activities.update(self.original_activities)
        app_module.sessions.clear()

    def login(self, password="a test password"):
        return self.client.post(
            "/auth/login", json={"username": "teacher", "password": password}
        )

    def test_visitors_can_view_but_not_change_registrations(self):
        self.assertEqual(self.client.get("/activities").status_code, 200)
        original = copy.deepcopy(app_module.activities)
        self.assertEqual(
            self.client.post(
                "/activities/Chess%20Club/signup", params={"email": "new@example.com"}
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.delete(
                "/activities/Chess%20Club/unregister",
                params={"email": "michael@mergington.edu"},
            ).status_code,
            401,
        )
        self.assertEqual(app_module.activities, original)

    def test_login_registration_logout_and_session_expiry(self):
        self.assertEqual(self.login("incorrect").status_code, 401)
        self.assertEqual(
            self.client.post(
                "/auth/login", json={"username": "unknown", "password": "a test password"}
            ).status_code,
            401,
        )
        self.assertEqual(self.client.get("/auth/session").json(), {"authenticated": False})
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertIn("SameSite=strict", response.headers["set-cookie"])
        self.assertEqual(self.client.get("/auth/session").json(), {"authenticated": True})

        url = "/activities/Chess%20Club"
        params = {"email": "new@example.com"}
        self.assertEqual(self.client.post(f"{url}/signup", params=params).status_code, 200)
        self.assertEqual(self.client.post(f"{url}/signup", params=params).status_code, 400)
        self.assertEqual(self.client.delete(f"{url}/unregister", params=params).status_code, 200)
        self.assertEqual(self.client.delete(f"{url}/unregister", params=params).status_code, 400)

        token = self.client.cookies.get(app_module.session_cookie)
        app_module.sessions[token] = time.monotonic() - 1
        self.assertEqual(self.client.post(f"{url}/signup", params=params).status_code, 401)
        self.assertEqual(self.client.get("/auth/session").json(), {"authenticated": False})
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.client.post("/auth/logout").status_code, 200)
        self.assertEqual(self.client.post(f"{url}/signup", params=params).status_code, 401)

    def test_https_login_uses_secure_cookie(self):
        response = self.client.post(
            "https://testserver/auth/login",
            json={"username": "teacher", "password": "a test password"},
        )
        self.assertIn("Secure", response.headers["set-cookie"])

    def test_missing_and_invalid_credentials_fail_closed(self):
        app_module.teachers_file.unlink()
        self.assertEqual(self.login().status_code, 503)
        app_module.teachers_file.write_text("invalid json", encoding="utf-8")
        self.assertEqual(self.login().status_code, 503)
        app_module.teachers_file.write_text(
            json.dumps({"teacher": "not a password hash"}), encoding="utf-8"
        )
        self.assertEqual(self.login().status_code, 503)
        self.assertEqual(self.client.get("/activities").status_code, 200)

    def test_manage_teacher_stores_hash_and_preserves_existing_accounts(self):
        with patch.object(manage_teachers, "TEACHERS_FILE", app_module.teachers_file):
            with patch("sys.argv", ["manage_teachers", "second"]):
                with patch("getpass.getpass", side_effect=["new password", "new password"]):
                    manage_teachers.main()
        data = json.loads(app_module.teachers_file.read_text(encoding="utf-8"))
        self.assertEqual(data["teacher"], self.teacher_hash)
        self.assertNotEqual(data["second"], "new password")
        self.assertTrue(app_module.password_hash.verify("new password", data["second"]))
        self.assertEqual(
            self.client.post("/auth/login", json={"username": "second", "password": "new password"}).status_code,
            200,
        )


if __name__ == "__main__":
    unittest.main()
