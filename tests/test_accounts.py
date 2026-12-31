import unittest
import tempfile
import sqlite3

from pathlib import Path
from contextlib import closing
from unittest.mock import patch

import database

from accounts import (
    init_accounts,
    create_user,
    authenticate_user,
    get_user
)


class AccountTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.db_path = Path(self.temp_dir.name) / "test.db"

        self.patcher = patch.object(
            database, "DB_PATH", self.db_path
        )

        self.patcher.start()
        self.addCleanup(self.patcher.stop)

        init_accounts()

    def test_create_user(self):
        user_id = create_user(
            "student", "ExampleOnly123!"
        )

        user = get_user(user_id)

        self.assertEqual(user["username"], "student")

        with closing(sqlite3.connect(self.db_path)) as conn:
            saved_hash = conn.execute(
                "SELECT password_hash FROM users WHERE id = ?",
                (user_id,)
            ).fetchone()[0]

        self.assertNotEqual(saved_hash, "ExampleOnly123!")

    def test_correct_password(self):
        create_user("student", "ExampleOnly123!")

        user = authenticate_user(
            "STUDENT", "ExampleOnly123!"
        )

        self.assertIsNotNone(user)

    def test_wrong_password(self):
        create_user("student", "ExampleOnly123!")

        user = authenticate_user(
            "student", "WrongPassword123!"
        )

        self.assertIsNone(user)

    def test_duplicate_username(self):
        create_user("student", "ExampleOnly123!")

        with self.assertRaises(ValueError):
            create_user("STUDENT", "ExampleOnly456!")

    def test_invalid_registration(self):
        with self.assertRaises(ValueError):
            create_user("ab", "ExampleOnly123!")

        with self.assertRaises(ValueError):
            create_user("student", "123")

    def test_missing_user(self):
        self.assertIsNone(get_user(999))

        self.assertIsNone(
            authenticate_user("unknown", "ExampleOnly123!")
        )


if __name__ == "__main__":
    unittest.main()