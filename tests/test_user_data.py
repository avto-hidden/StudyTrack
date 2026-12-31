import unittest
import tempfile

from pathlib import Path
from unittest.mock import patch

import database


class UserDataTests(unittest.TestCase):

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

    def test_separate_results(self):
        database.save_result([6, 6, 6, 6], 6, user_id=1)
        database.save_result([8, 8, 8, 8], 8, user_id=2)

        self.assertEqual(len(database.get_results(1)), 1)
        self.assertEqual(len(database.get_results(2)), 1)

        self.assertEqual(
            database.get_results(1)[0]["overall"], 6
        )

        self.assertEqual(
            database.get_results(2)[0]["overall"], 8
        )

    def test_private_result(self):
        result_id = database.save_result(
            [7, 7, 7, 7], 7, user_id=1
        )

        self.assertIsNone(
            database.get_result(result_id, user_id=2)
        )

        self.assertIsNotNone(
            database.get_result(result_id, user_id=1)
        )

    def test_private_edit(self):
        result_id = database.save_result(
            [7, 7, 7, 7], 7, user_id=1
        )

        updated = database.update_result(
            result_id,
            [9, 9, 9, 9],
            9,
            user_id=2
        )

        self.assertFalse(updated)

        self.assertEqual(
            database.get_result(result_id, user_id=1)["overall"],
            7
        )

    def test_private_delete(self):
        result_id = database.save_result(
            [7, 7, 7, 7], 7, user_id=1
        )

        deleted = database.delete_result(
            result_id, user_id=2
        )

        self.assertFalse(deleted)

        self.assertIsNotNone(
            database.get_result(result_id, user_id=1)
        )

    def test_separate_targets(self):
        database.save_target(7.5, user_id=1)
        database.save_target(9.0, user_id=2)

        self.assertEqual(database.get_target(1), 7.5)
        self.assertEqual(database.get_target(2), 9.0)
        self.assertEqual(database.get_target(), 8.0)

    def test_legacy_results(self):
        database.save_result([6, 6, 6, 6], 6)

        self.assertEqual(len(database.get_results()), 1)
        self.assertEqual(len(database.get_results(1)), 0)


if __name__ == "__main__":
    unittest.main()