import unittest
import tempfile
import csv

from io import StringIO
from pathlib import Path
from unittest.mock import patch

from app import app
import database


class ExportTests(unittest.TestCase):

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

    def test_export_response(self):

        response = self.client.get("/results/export")

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "text/csv",
            response.content_type
        )

        self.assertIn(
            "studytrack_results.csv",
            response.headers["Content-Disposition"]
        )

    def test_export_results(self):

        database.save_result([8, 8, 7.5, 7.5], 8.0)

        response = self.client.get("/results/export")

        reader = csv.DictReader(
            StringIO(response.get_data(as_text=True))
        )

        rows = list(reader)

        self.assertEqual(len(rows), 1)
        self.assertEqual(float(rows[0]["Overall"]), 8.0)
        self.assertEqual(float(rows[0]["Listening"]), 8.0)

    def test_empty_export(self):

        response = self.client.get("/results/export")

        reader = csv.DictReader(
            StringIO(response.get_data(as_text=True))
        )

        self.assertIn("Overall", reader.fieldnames)
        self.assertEqual(list(reader), [])