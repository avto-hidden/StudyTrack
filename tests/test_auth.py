import unittest
import tempfile

from pathlib import Path
from unittest.mock import patch

import database
import accounts

from app import app


class AuthTests(unittest.TestCase):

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

        self.client = app.test_client()

    def get_token(self, path):
        response = self.client.get(path)

        self.assertEqual(response.status_code, 200)

        with self.client.session_transaction() as session:
            return session["csrf_token"]

    def create_test_user(self):
        return accounts.create_user(
            "student", "ExampleOnly123!"
        )

    def login(self):
        token = self.get_token("/login")

        return self.client.post("/login", data={
            "username": "student",
            "password": "ExampleOnly123!",
            "csrf_token": token
        })

    def test_public_pages(self):
        self.assertEqual(
            self.client.get("/login").status_code,
            200
        )

        self.assertEqual(
            self.client.get("/register").status_code,
            200
        )

    def test_registration(self):
        token = self.get_token("/register")

        response = self.client.post("/register", data={
            "username": "student",
            "password": "ExampleOnly123!",
            "confirm_password": "ExampleOnly123!",
            "csrf_token": token
        })

        self.assertEqual(response.status_code, 302)

        user = accounts.authenticate_user(
            "student", "ExampleOnly123!"
        )

        self.assertIsNotNone(user)

    def test_password_confirmation(self):
        token = self.get_token("/register")

        response = self.client.post("/register", data={
            "username": "student",
            "password": "ExampleOnly123!",
            "confirm_password": "DifferentPassword123!",
            "csrf_token": token
        })

        self.assertEqual(response.status_code, 400)

        self.assertIsNone(
            accounts.authenticate_user(
                "student", "ExampleOnly123!"
            )
        )

    def test_successful_login(self):
        user_id = self.create_test_user()

        response = self.login()

        self.assertEqual(response.status_code, 302)

        with self.client.session_transaction() as session:
            self.assertEqual(session["user_id"], user_id)
            self.assertNotIn("password", session)

        response = self.client.get("/account")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"student", response.data)

    def test_invalid_login(self):
        self.create_test_user()

        token = self.get_token("/login")

        response = self.client.post("/login", data={
            "username": "student",
            "password": "WrongPassword123!",
            "csrf_token": token
        })

        self.assertEqual(response.status_code, 401)

        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_account_requires_login(self):
        response = self.client.get("/account")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)

    def test_logout(self):
        self.create_test_user()
        self.login()

        token = self.get_token("/account")

        response = self.client.post("/logout", data={
            "csrf_token": token
        })

        self.assertEqual(response.status_code, 302)

        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

        response = self.client.get("/account")

        self.assertEqual(response.status_code, 302)

    def test_missing_csrf(self):
        response = self.client.post("/register", data={
            "username": "student",
            "password": "ExampleOnly123!",
            "confirm_password": "ExampleOnly123!"
        })

        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()