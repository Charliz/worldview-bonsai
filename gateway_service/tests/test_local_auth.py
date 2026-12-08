from unittest import TestCase
from unittest.mock import patch

from app.core import security
from app.main import app
from fastapi.testclient import TestClient


class LocalAuthTests(TestCase):
    def test_missing_configuration_fails_closed(self):
        for key in (None, "", " "):
            with self.subTest(key=key), patch.object(security, "ADMIN_TOKEN", key):
                with self.assertRaisesRegex(RuntimeError, "ADMIN_KEY"):
                    security.require_admin_key()
                self.assertFalse(security.check_token(key))
                self.assertFalse(security.check_token("provided"))

    def test_configured_admin_requires_a_token(self):
        with patch.object(security, "ADMIN_TOKEN", "local-test-key"):
            with TestClient(app) as client:
                self.assertEqual(client.get("/health").status_code, 200)
                self.assertEqual(client.get("/metrics/").status_code, 403)
                self.assertEqual(
                    client.get(
                        "/metrics/", headers={"Authorization": "wrong"}
                    ).status_code,
                    403,
                )
                self.assertEqual(
                    client.get(
                        "/metrics/", headers={"Authorization": "local-test-key"}
                    ).status_code,
                    200,
                )

    def test_signup_is_not_registered(self):
        self.assertNotIn("/signup", {r.path.rstrip("/") for r in app.routes})
