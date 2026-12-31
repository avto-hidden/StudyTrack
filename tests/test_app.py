import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from app import app
import database


class StudyTrackTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(
            database, "DB_PATH",
            Path(self.temp_dir.name) / "test.db"
        )
        self.db_patch.start()
        database.init_db()
        self.client = app.test_client()

    def tearDown(self):
        self.db_patch.stop()
        self.temp_dir.cleanup()

    def test_home_page(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)

    def test_save_result(self):
        self.client.post("/", data={
            "Listening": "8",
            "Reading": "8",
            "Writing": "7.5",
            "Speaking": "7.5"
        })

        results = database.get_results()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["overall"], 8.0)

    def test_invalid_score(self):
        self.client.post("/", data={
            "Listening": "10",
            "Reading": "8",
            "Writing": "7.5",
            "Speaking": "7.5"
        })

        self.assertEqual(len(database.get_results()), 0)

    def test_default_target(self):
        self.assertEqual(database.get_target(), 8.0)

    def test_update_target(self):
        response = self.client.post("/target", data={
            "target": "7.5"
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(database.get_target(), 7.5)

    def test_invalid_target(self):
        response = self.client.post("/target", data={
            "target": "10"
        })

        self.assertEqual(response.status_code, 400)
        self.assertEqual(database.get_target(), 8.0)