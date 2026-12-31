import unittest
import tempfile

from pathlib import Path
from unittest.mock import patch

from app import app
import database


class CRUDTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.db_patch = patch.object(
            database,
            "DB_PATH",
            Path(self.temp_dir.name) / "test.db"
        )

        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)

        database.init_db()

        self.client = app.test_client()

        database.save_result([6, 6, 6, 6], 6.0)
        self.result_id = database.get_results()[0]["id"]

        database.save_result([7, 7, 7, 7], 7.0)
        self.other_id = database.get_results()[0]["id"]

    def test_edit_page(self):
        response = self.client.get(
            f"/results/{self.result_id}/edit"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Edit Result", response.data)

    def test_update_result(self):
        response = self.client.post(
            f"/results/{self.result_id}/edit",
            data={
                "Listening": "8",
                "Reading": "8",
                "Writing": "7.5",
                "Speaking": "7.5"
            }
        )

        result = database.get_result(self.result_id)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(result["listening"], 8.0)
        self.assertEqual(result["overall"], 8.0)

    def test_invalid_edit(self):
        response = self.client.post(
            f"/results/{self.result_id}/edit",
            data={
                "Listening": "10",
                "Reading": "8",
                "Writing": "7",
                "Speaking": "7"
            }
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            database.get_result(self.result_id)["overall"],
            6.0
        )

    def test_delete_result(self):
        response = self.client.post(
            f"/results/{self.result_id}/delete"
        )

        self.assertEqual(response.status_code, 302)
        self.assertIsNone(
            database.get_result(self.result_id)
        )

        self.assertIsNotNone(
            database.get_result(self.other_id)
        )

    def test_delete_requires_post(self):
        response = self.client.get(
            f"/results/{self.result_id}/delete"
        )

        self.assertEqual(response.status_code, 405)
        self.assertIsNotNone(
            database.get_result(self.result_id)
        )

    def test_missing_result(self):
        response = self.client.get(
            "/results/999999/edit"
        )

        self.assertEqual(response.status_code, 404)

        response = self.client.post(
            "/results/999999/delete"
        )

        self.assertEqual(response.status_code, 404)