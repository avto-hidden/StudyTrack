import csv
import sqlite3
from contextlib import closing
from html.parser import HTMLParser
from io import StringIO

from app import app
import database
import learning_data
from tests.support import WorkspaceTestCase


SCORES = {
    "Listening": "7", "Reading": "7",
    "Writing": "7", "Speaking": "7"
}


class PostForms(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tokens = []
        self.in_post = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.in_post = attrs.get("method", "").lower() == "post"
            if self.in_post:
                self.tokens.append(None)
        elif self.in_post and tag == "input" and attrs.get("name") == "csrf_token":
            self.tokens[-1] = attrs.get("value")

    def handle_endtag(self, tag):
        if tag == "form":
            self.in_post = False


class PrivateWorkspaceTests(WorkspaceTestCase):

    def test_anonymous_read_routes_require_login(self):
        client = app.test_client()
        for route in ("/", "/results", "/analytics", "/planner", "/goals",
                      "/settings", "/account", "/results/export", "/results/1/edit"):
            with self.subTest(route=route):
                response = client.get(route)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.location, "/login")
        response = client.get("/static/theme.js")
        self.assertEqual(response.status_code, 200)
        response.close()

    def test_anonymous_write_routes_require_login(self):
        client = app.test_client()
        routes = ("/", "/results", "/target", "/planner", "/goals",
                  "/results/1/edit", "/results/1/delete", "/planner/1/toggle",
                  "/planner/1/delete", "/logout")
        for route in routes:
            with self.subTest(route=route):
                response = client.post(route, data=SCORES)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.location, "/login")
        self.assertEqual(database.get_results(), [])

    def test_results_and_csv_use_current_account(self):
        alice, alice_id = self.sign_in("alice")
        bob, bob_id = self.sign_in("bob")
        database.save_result([6.5] * 4, 6.5, alice_id)
        self.assertEqual(self.post_as(bob, "/results", SCORES).status_code, 302)
        self.assertEqual([r["overall"] for r in database.get_results(alice_id)], [6.5])
        self.assertEqual([r["overall"] for r in database.get_results(bob_id)], [7.0])
        for client, expected in ((alice, "6.5"), (bob, "7.0")):
            with self.subTest(expected=expected):
                response = client.get("/results/export")
                rows = list(csv.DictReader(StringIO(response.get_data(as_text=True))))
                self.assertEqual([row["Overall"] for row in rows], [expected])
                self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertIn(b"6.5", alice.get("/results").data)
        self.assertNotIn(b"6.5", bob.get("/results").data)
        self.assertIn(b'"overall": [6.5]', alice.get("/").data)
        self.assertIn(b'"overall": [7.0]', bob.get("/").data)
        self.assertIn(b"Smart Analytics", alice.get("/analytics").data)

    def test_foreign_results_cannot_be_read_edited_or_deleted(self):
        alice, alice_id = self.sign_in("alice")
        bob, bob_id = self.sign_in("bob")
        result = database.save_result([6] * 4, 6.0, alice_id)
        self.assertEqual(bob.get(f"/results/{result}/edit").status_code, 404)
        self.assertEqual(self.post_as(bob, f"/results/{result}/edit", SCORES).status_code, 404)
        self.assertEqual(self.post_as(bob, f"/results/{result}/delete").status_code, 404)
        self.assertEqual(database.get_result(result, alice_id)["overall"], 6.0)
        self.assertEqual(self.post_as(alice, f"/results/{result}/edit", SCORES).status_code, 302)

    def test_planner_isolation(self):
        alice, alice_id = self.sign_in("alice")
        bob, bob_id = self.sign_in("bob")
        task = learning_data.create_task(alice_id, "Alice private task", "Reading", "2027-05-01", 30)
        self.assertIn(b"Alice private task", alice.get("/planner").data)
        self.assertNotIn(b"Alice private task", bob.get("/planner").data)
        self.assertEqual(self.post_as(bob, f"/planner/{task}/toggle").status_code, 404)
        self.assertEqual(self.post_as(bob, f"/planner/{task}/delete").status_code, 404)
        self.assertEqual(learning_data.get_tasks(alice_id)[0]["completed"], 0)
        self.assertEqual(self.post_as(alice, f"/planner/{task}/toggle").status_code, 302)
        self.assertEqual(learning_data.get_tasks(alice_id)[0]["completed"], 1)

    def test_goals_and_dashboard_target_are_private(self):
        alice, alice_id = self.sign_in("alice")
        bob, bob_id = self.sign_in("bob")
        response = self.post_as(alice, "/goals", {
            "target": "7.5", "exam_date": "2027-05-01",
            "listening": "8", "reading": "7.5", "writing": "7", "speaking": "7.5"
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(database.get_target(alice_id), 7.5)
        self.assertEqual(database.get_target(bob_id), 8.0)
        self.assertEqual(learning_data.get_goals(bob_id)["exam_date"], "")
        self.assertNotIn(b"2027-05-01", bob.get("/goals").data)
        self.assertEqual(self.post_as(alice, "/target", {"target": "8.5"}).status_code, 302)
        self.assertEqual(learning_data.get_goals(alice_id)["target"], 8.5)

    def test_missing_or_wrong_csrf_is_rejected(self):
        client, user_id = self.sign_in("alice")
        result = database.save_result([6] * 4, 6.0, user_id)
        task = learning_data.create_task(user_id, "Task", "Reading", "2027-05-01", 30)
        routes = ("/", "/results", "/target", "/planner", "/goals",
                  f"/results/{result}/edit", f"/results/{result}/delete",
                  f"/planner/{task}/toggle", f"/planner/{task}/delete", "/logout")
        for route in routes:
            with self.subTest(route=route):
                self.assertEqual(client.post(route, data=SCORES).status_code, 400)
                self.assertEqual(client.post(route, data={"csrf_token": "wrong"}).status_code, 400)
        self.assertEqual(database.get_result(result, user_id)["overall"], 6.0)
        self.assertEqual(learning_data.get_tasks(user_id)[0]["completed"], 0)
        self.assertEqual(client.get("/").status_code, 200)

    def test_all_workspace_post_forms_have_csrf_token(self):
        client, user_id = self.sign_in("alice")
        result = database.save_result([6] * 4, 6.0, user_id)
        learning_data.create_task(user_id, "Task", "Reading", "2027-05-01", 30)
        with client.session_transaction() as session:
            token = session["csrf_token"]
        for route, count in (("/", 2), ("/results", 3), (f"/results/{result}/edit", 2),
                             ("/planner", 4), ("/goals", 2), ("/account", 1)):
            with self.subTest(route=route):
                response = client.get(route)
                self.assertEqual(response.status_code, 200)
                parser = PostForms()
                parser.feed(response.get_data(as_text=True))
                self.assertEqual(parser.tokens, [token] * count)

    def test_legacy_data_is_preserved_but_not_assigned(self):
        legacy_id = database.save_result([5.5] * 4, 5.5)
        database.save_target(6.5)
        with closing(sqlite3.connect(database.DB_PATH)) as conn:
            conn.execute("CREATE TABLE tasks (id INTEGER PRIMARY KEY, title TEXT)")
            conn.execute("INSERT INTO tasks VALUES (1, 'Legacy task')")
            conn.execute("CREATE TABLE goal_details (id INTEGER PRIMARY KEY, exam_date TEXT)")
            conn.execute("INSERT INTO goal_details VALUES (1, '2027-06-01')")
            conn.commit()
        client, user_id = self.sign_in("alice")
        self.assertEqual(database.get_results(user_id), [])
        self.assertEqual(database.get_result(legacy_id)["overall"], 5.5)
        self.assertEqual(database.get_target(), 6.5)
        self.assertEqual(database.get_target(user_id), 8.0)
        self.assertEqual(client.get(f"/results/{legacy_id}/edit").status_code, 404)
        self.assertNotIn(b"Legacy task", client.get("/planner").data)
        self.assertNotIn(b"2027-06-01", client.get("/goals").data)
        with closing(sqlite3.connect(database.DB_PATH)) as conn:
            self.assertEqual(conn.execute("SELECT title FROM tasks").fetchone()[0], "Legacy task")
            self.assertEqual(conn.execute("SELECT exam_date FROM goal_details").fetchone()[0], "2027-06-01")

    def test_stale_session_is_rejected(self):
        client = app.test_client()
        with client.session_transaction() as session:
            session["user_id"] = 999999
        response = client.get("/")
        self.assertEqual(response.location, "/login")
        with client.session_transaction() as session:
            self.assertNotIn("user_id", session)
