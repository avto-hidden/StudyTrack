import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

import database
from app import app


class SettingsTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        db_path = Path(self.temp_dir.name) / "test.db"

        self.patcher = patch.object(
            database, "DB_PATH", db_path
        )

        self.patcher.start()
        self.addCleanup(self.patcher.stop)

        database.init_db()

        self.client = app.test_client()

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