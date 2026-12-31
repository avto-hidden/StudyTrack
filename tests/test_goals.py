import unittest
import tempfile

from pathlib import Path
from unittest.mock import patch
from datetime import date, timedelta

from app import app
from goals import get_goals
import database


class GoalsTests(unittest.TestCase):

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

    def post_goals(self, **changes):

        data = {
            "target": "7.5",
            "listening": "8",
            "reading": "7.5",
            "writing": "7",
            "speaking": "7.5",
            "exam_date": (
                date.today() + timedelta(days=30)
            ).isoformat()
        }

        data.update(changes)

        return self.client.post("/goals", data=data)

    def test_goals_page(self):

        response = self.client.get("/goals")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"IELTS Goals", response.data)
        self.assertEqual(get_goals()["target"], 8.0)

    def test_save_goals(self):

        response = self.post_goals()
        goals = get_goals()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(goals["target"], 7.5)
        self.assertEqual(goals["listening"], 8.0)
        self.assertEqual(goals["writing"], 7.0)
        self.assertEqual(database.get_target(), 7.5)

    def test_invalid_goals(self):

        for changes in [
            {"target": "10"},
            {"reading": "7.3"},
            {"exam_date": "invalid"}
        ]:
            with self.subTest(changes=changes):

                response = self.post_goals(**changes)

                self.assertEqual(response.status_code, 400)
                self.assertEqual(database.get_target(), 8.0)

    def test_dashboard_target_sync(self):

        self.post_goals()

        self.client.post("/target", data={
            "target": "8.5"
        })

        self.assertEqual(get_goals()["target"], 8.5)

    def test_skill_progress(self):

        self.post_goals()

        database.save_result([8, 6, 7, 7], 7.0)

        response = self.client.get("/goals")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Target achieved!", response.data)
        self.assertIn(b"bands to target", response.data)

    def test_clear_exam_date(self):

        self.post_goals()
        self.post_goals(exam_date="")

        self.assertEqual(get_goals()["exam_date"], "")