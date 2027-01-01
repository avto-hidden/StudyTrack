import unittest
from tests.support import AuthenticatedTestCase


class SettingsTests(AuthenticatedTestCase):

    def test_settings_page(self):
        response = self.client.get("/settings")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Settings", response.data)
        self.assertIn(b"Dark", response.data)
        self.assertIn(b"Light", response.data)

    def test_settings_navigation(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'href="/settings"', response.data)

    def test_theme_script(self):
        response = self.client.get("/static/theme.js")
        self.addCleanup(response.close)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"localStorage", response.data)
        self.assertIn(b"studytrack-theme", response.data)


if __name__ == "__main__":
    unittest.main()