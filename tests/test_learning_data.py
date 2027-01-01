import unittest
import tempfile

from pathlib import Path
from unittest.mock import patch

import database
import accounts
import learning_data


class LearningDataTests(unittest.TestCase):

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
        accounts.init_accounts()
        learning_data.init_learning_data()

        self.user1 = accounts.create_user(
            "student1", "ExampleOnly123!"
        )

        self.user2 = accounts.create_user(
            "student2", "ExampleOnly456!"
        )

    def test_separate_tasks(self):
        learning_data.create_task(
            self.user1,
            "Reading practice",
            "Reading",
            "2027-05-01",
            30
        )

        learning_data.create_task(
            self.user2,
            "Writing practice",
            "Writing",
            "2027-05-01",
            45
        )

        tasks1 = learning_data.get_tasks(self.user1)
        tasks2 = learning_data.get_tasks(self.user2)

        self.assertEqual(len(tasks1), 1)
        self.assertEqual(len(tasks2), 1)

        self.assertEqual(tasks1[0]["title"], "Reading practice")
        self.assertEqual(tasks2[0]["title"], "Writing practice")

    def test_private_toggle(self):
        task_id = learning_data.create_task(
            self.user1,
            "Listening practice",
            "Listening",
            "2027-05-01",
            30
        )

        changed = learning_data.toggle_task(
            self.user2, task_id
        )

        self.assertFalse(changed)

        self.assertEqual(
            learning_data.get_tasks(self.user1)[0]["completed"],
            0
        )

    def test_private_delete(self):
        task_id = learning_data.create_task(
            self.user1,
            "Speaking practice",
            "Speaking",
            "2027-05-01",
            30
        )

        deleted = learning_data.delete_task(
            self.user2, task_id
        )

        self.assertFalse(deleted)

        self.assertEqual(
            len(learning_data.get_tasks(self.user1)), 1
        )

    def test_default_goals(self):
        goals = learning_data.get_goals(self.user1)

        self.assertEqual(goals["target"], 8.0)
        self.assertEqual(goals["exam_date"], "")
        self.assertEqual(goals["listening"], 8.0)

    def test_separate_goals(self):
        learning_data.save_goals(
            self.user1,
            7.5,
            "2027-05-01",
            8.0,
            7.5,
            7.0,
            7.5
        )

        goals1 = learning_data.get_goals(self.user1)
        goals2 = learning_data.get_goals(self.user2)

        self.assertEqual(goals1["target"], 7.5)
        self.assertEqual(goals2["target"], 8.0)

        self.assertEqual(goals1["exam_date"], "2027-05-01")
        self.assertEqual(goals2["exam_date"], "")

    def test_target_synchronization(self):
        database.save_target(7.5, user_id=self.user1)

        goals = learning_data.get_goals(self.user1)

        self.assertEqual(goals["target"], 7.5)
        self.assertEqual(database.get_target(self.user2), 8.0)


if __name__ == "__main__":
    unittest.main()