from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app import app
import accounts
import database
import learning_data


PASSWORD = "ExampleOnly123!"


class WorkspaceTestCase(unittest.TestCase):
    """Use a private, temporary database for each HTTP test."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        patcher = patch.object(database, "DB_PATH", Path(temp.name) / "test.db")
        patcher.start()
        self.addCleanup(patcher.stop)
        database.init_db()
        accounts.init_accounts()
        learning_data.init_learning_data()

    def sign_in(self, username):
        user_id = accounts.create_user(username, PASSWORD)
        client = app.test_client()
        response = client.get("/login")
        self.assertEqual(response.status_code, 200)
        response = self.post_as(client, "/login", {
            "username": username,
            "password": PASSWORD,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/")
        response = client.get("/")
        self.assertEqual(response.status_code, 200)
        return client, user_id

    def post_as(self, client, path, data=None):
        with client.session_transaction() as session:
            token = session["csrf_token"]
        return client.post(path, data={**(data or {}), "csrf_token": token})


class AuthenticatedTestCase(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.client, self.user_id = self.sign_in("student")

    def post(self, path, data=None):
        return self.post_as(self.client, path, data)
