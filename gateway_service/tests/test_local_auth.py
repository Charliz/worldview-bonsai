from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from app.core import security
from app.main import app


class LocalAuthTests(IsolatedAsyncioTestCase):
    async def test_missing_configuration_fails_closed(self):
        for key in (None, "", " "):
            with self.subTest(key=key), patch.object(security, "ADMIN_TOKEN", key):
                with self.assertRaisesRegex(RuntimeError, "ADMIN_KEY"):
                    security.require_admin_key()
                self.assertFalse(await security.check_token(key))
                self.assertFalse(await security.check_token("provided"))

    async def test_configured_admin_requires_a_token(self):
        with patch.object(security, "ADMIN_TOKEN", "local-test-key"):
            security.require_admin_key()
            self.assertFalse(await security.check_token(None))
            self.assertTrue(await security.check_token("local-test-key"))

    def test_signup_is_not_registered(self):
        self.assertNotIn("/signup", {r.path.rstrip("/") for r in app.routes})
