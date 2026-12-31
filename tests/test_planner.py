import unittest
import tempfile

from pathlib import Path
from unittest.mock import patch
from datetime import date

from app import app
from planner import get_tasks
import database


class PlannerTests(unittest.TestCase):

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

    def post_task(self, **changes):

        data = {
            "title": "Practice Reading",
            "skill": "Reading",
            "due_date": date.today().isoformat(),
            "duration": "30"
        }

        data.update(changes)

        return self.client.post("/planner", data=data)

    def test_planner_page(self):
        response = self.client.get("/planner")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Study Planner", response.data)

    def test_create_task(self):
        response = self.post_task()

        tasks = get_tasks()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0]["skill"], "Reading")
        self.assertEqual(tasks[0]["duration"], 30)

    def test_complete_task(self):
        self.post_task()

        task_id = get_tasks()[0]["id"]

        response = self.client.post(
            f"/planner/{task_id}/toggle"
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(get_tasks()[0]["completed"], 1)

    def test_undo_task(self):
        self.post_task()

        task_id = get_tasks()[0]["id"]

        self.client.post(f"/planner/{task_id}/toggle")
        self.client.post(f"/planner/{task_id}/toggle")

        self.assertEqual(get_tasks()[0]["completed"], 0)

    def test_delete_task(self):
        self.post_task()

        task_id = get_tasks()[0]["id"]

        response = self.client.post(
            f"/planner/{task_id}/delete"
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(get_tasks()), 0)

    def test_invalid_task(self):
        response = self.post_task(duration="-10")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(get_tasks()), 0)

    def test_missing_task(self):
        response = self.client.post(
            "/planner/999999/toggle"
        )

        self.assertEqual(response.status_code, 404)

        response = self.client.post(
            "/planner/999999/delete"
        )

        self.assertEqual(response.status_code, 404)