import csv
from io import StringIO
import database
from tests.support import AuthenticatedTestCase


class ExportTests(AuthenticatedTestCase):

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

        database.save_result([8, 8, 7.5, 7.5], 8.0, user_id=self.user_id)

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