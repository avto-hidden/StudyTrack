import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from flask import Flask

from app import app
from tests.support import AuthenticatedTestCase, WorkspaceTestCase, PASSWORD
import accounts
import auth_throttle
import database
import deployment
import serve
import backup_db


class ConfigurationTests(unittest.TestCase):
    def test_local_defaults(self):
        local = Flask(__name__)
        deployment.configure_app(local, {})
        self.assertFalse(local.config["STUDYTRACK_PRODUCTION"])
        self.assertFalse(local.config["SESSION_COOKIE_SECURE"])
        self.assertFalse(local.config["AUTH_THROTTLE_ENABLED"])
        self.assertGreaterEqual(len(local.secret_key), 32)
        self.assertEqual(deployment.waitress_settings({})["host"], "127.0.0.1")
        self.assertEqual(deployment.waitress_settings({})["port"], 8000)

    def test_production_settings_require_secret_and_hosts(self):
        prod = {"STUDYTRACK_ENV": "production"}
        with self.assertRaises(RuntimeError):
            deployment.configure_app(Flask(__name__), prod)
        prod["STUDYTRACK_SECRET_KEY"] = "test-only-" * 8
        for hosts in ("", "*", ".example.com", "https://example.com", "example.com:443"):
            with self.subTest(hosts=hosts), self.assertRaises(RuntimeError):
                deployment.configure_app(Flask(__name__), {**prod, "STUDYTRACK_TRUSTED_HOSTS": hosts})
        instance = Flask(__name__)
        deployment.configure_app(instance, {
            **prod, "STUDYTRACK_TRUSTED_HOSTS": "demo.example, health.example"
        })
        self.assertTrue(instance.config["STUDYTRACK_PRODUCTION"])
        self.assertTrue(instance.config["SESSION_COOKIE_SECURE"])
        self.assertTrue(instance.config["AUTH_THROTTLE_ENABLED"])
        self.assertEqual(instance.config["TRUSTED_HOSTS"], ["demo.example", "health.example"])
        self.assertEqual(instance.secret_key, prod["STUDYTRACK_SECRET_KEY"])
        self.assertEqual(instance.config["PERMANENT_SESSION_LIFETIME"].total_seconds(), 43200)

    def test_database_paths(self):
        self.assertEqual(deployment.database_path({}).name, "studytrack.db")
        with self.assertRaises(RuntimeError):
            deployment.database_path({"STUDYTRACK_ENV": "production"})
        with self.assertRaises(RuntimeError):
            deployment.database_path({"STUDYTRACK_DB_PATH": "relative.db"})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "example.db"
            self.assertEqual(deployment.database_path({
                "STUDYTRACK_ENV": "production", "STUDYTRACK_DB_PATH": str(path)
            }), path)
            with self.assertRaises(RuntimeError):
                deployment.database_path({
                    "STUDYTRACK_DB_PATH": str(Path(tmp) / "missing" / "example.db")
                })
            with self.assertRaises(RuntimeError):
                deployment.database_path({"STUDYTRACK_DB_PATH": tmp})

    def test_server_validates_network_parameters(self):
        for settings in ({"PORT": "abc"}, {"PORT": "0"}, {"PORT": "65536"},
                         {"STUDYTRACK_BIND_HOST": "0.0.0.0"},
                         {"STUDYTRACK_TRUSTED_PROXY": "127.0.0.1"},
                         {"STUDYTRACK_ENV": "staging"},
                         {"STUDYTRACK_ENV": "production", "STUDYTRACK_TRUSTED_PROXY": "*"}):
            with self.subTest(settings=settings), self.assertRaises(RuntimeError):
                deployment.waitress_settings(settings)
        settings = deployment.waitress_settings({
            "STUDYTRACK_ENV": "production",
            "PORT": "8080",
            "STUDYTRACK_BIND_HOST": "0.0.0.0",
            "STUDYTRACK_TRUSTED_PROXY": "127.0.0.1"
        })
        self.assertEqual(settings["host"], "0.0.0.0")
        self.assertEqual(settings["port"], 8080)
        self.assertEqual(settings["trusted_proxy"], "127.0.0.1")
        self.assertEqual(settings["trusted_proxy_count"], 1)
        self.assertEqual(settings["trusted_proxy_headers"], {"x-forwarded-for", "x-forwarded-proto"})
        self.assertTrue(settings["clear_untrusted_proxy_headers"])
        self.assertFalse(settings["expose_tracebacks"])

    def test_serve_passes_settings_to_waitress(self):
        mock_serve = Mock()
        settings = deployment.waitress_settings({})
        with patch.object(serve, "waitress_settings", return_value=settings), patch.dict(
            sys.modules, {"waitress": SimpleNamespace(serve=mock_serve)}
        ), patch("builtins.print"):
            serve.main()
        mock_serve.assert_called_once_with(app, **settings)

    def test_production_application_boot(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "hosted.db"
            env = {**os.environ, "STUDYTRACK_ENV": "production",
                   "STUDYTRACK_SECRET_KEY": "test-only-" * 8,
                   "STUDYTRACK_TRUSTED_HOSTS": "demo.example",
                   "STUDYTRACK_DB_PATH": str(db)}
            program = """
import json
from app import app
c = app.test_client()
login = c.get('/login', base_url='https://demo.example')
http = c.get('/login', base_url='http://demo.example')
health = c.get('/healthz', base_url='http://demo.example')
foreign = c.get('/login', base_url='https://untrusted.example')
print(json.dumps({
    'login': login.status_code,
    'secure': 'Secure' in login.headers.get('Set-Cookie', ''),
    'hsts': login.headers.get('Strict-Transport-Security'),
    'http': http.status_code,
    'health': health.status_code,
    'foreign': foreign.status_code,
    'debug': app.debug,
}))
"""
            result = subprocess.run([sys.executable, "-c", program], env=env,
                                    cwd=Path(__file__).resolve().parents[1],
                                    capture_output=True, text=True, timeout=20, check=True)
            status = json.loads(result.stdout)
            self.assertEqual(status, {"login": 200, "secure": True, "hsts": "max-age=31536000",
                                      "http": 400, "health": 200, "foreign": 400,
                                      "debug": False})
            self.assertTrue(db.is_file())


class DeploymentRouteTests(AuthenticatedTestCase):
    def test_health_public_and_private_routes_still_protected(self):
        guest = app.test_client()
        response = guest.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"status": "ok"})
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(guest.get("/results").status_code, 302)
        self.assertEqual(guest.get("/api/v1/results").status_code, 401)
        self.assertEqual(guest.post("/healthz").status_code, 405)

    def test_health_missing_database_does_not_create_file(self):
        missing = database.DB_PATH.parent / "not-created.db"
        with patch.object(database, "DB_PATH", missing):
            response = app.test_client().get("/healthz")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json, {"status": "unavailable"})
        self.assertFalse(missing.exists())

    def test_health_incomplete_database(self):
        incomplete = database.DB_PATH.parent / "incomplete.db"
        with closing(sqlite3.connect(incomplete)) as conn:
            conn.execute("CREATE TABLE dummy (id INTEGER)")
        with patch.object(database, "DB_PATH", incomplete):
            response = app.test_client().get("/healthz")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json, {"status": "unavailable"})

    def test_security_headers_and_confirmation(self):
        response = self.client.get("/settings")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
        csp = response.headers["Content-Security-Policy"]
        script_directive = next(part for part in csp.split(";") if part.strip().startswith("script-src"))
        self.assertNotIn("'unsafe-inline'", script_directive)
        self.assertIn("https://cdn.jsdelivr.net", script_directive)
        self.assertNotIn("Strict-Transport-Security", response.headers)
        result = database.save_result([8] * 4, 8, self.user_id)
        markup = self.client.get("/results").data
        self.assertIn(b'data-confirm="Delete this practice result?"', markup)
        self.assertNotIn(b"onsubmit=", markup)
        self.assertIn(b"/static/confirm.js", markup)
        self.assertEqual(self.post(f"/results/{result}/delete").status_code, 302)


class ThrottleTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.clock = 1800000000
        for patcher in (
            patch.dict(app.config, {"AUTH_THROTTLE_ENABLED": True}),
            patch.object(auth_throttle, "now_seconds", side_effect=lambda: self.clock),
            patch.object(auth_throttle, "LOGIN_ACCOUNT_LIMIT", 2),
            patch.object(auth_throttle, "LOGIN_SOURCE_LIMIT", 5),
            patch.object(auth_throttle, "REGISTRATION_LIMIT", 2),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = app.test_client()
        self.client.get("/login")

    def attempt(self, username, ip="192.0.2.1", password="Invalid123456!",
                client=None, forwarded=None):
        client = self.client if client is None else client
        with client.session_transaction() as session:
            token = session["csrf_token"]
        return client.post("/login", data={"username": username, "password": password,
                                           "csrf_token": token},
                           environ_overrides={"REMOTE_ADDR": ip},
                           headers={"X-Forwarded-For": forwarded} if forwarded else {})

    def test_account_limit_applies_across_ip_and_case(self):
        self.assertEqual(self.attempt("Student", "192.0.2.1").status_code, 401)
        self.assertEqual(self.attempt("STUDENT", "192.0.2.2").status_code, 401)
        response = self.attempt("student", "192.0.2.3")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(int(response.headers["Retry-After"]), auth_throttle.LOGIN_WINDOW)
        self.assertIn(b"Too many attempts", response.data)
        self.clock += auth_throttle.LOGIN_WINDOW
        self.assertEqual(self.attempt("student", "192.0.2.3").status_code, 401)

    def test_source_limit_ignores_untrusted_forwarded_headers(self):
        for i in range(5):
            self.assertEqual(self.attempt(f"user{i}", forwarded=f"192.0.2.{i}").status_code, 401)
        self.assertEqual(self.attempt("different", forwarded="192.0.2.100").status_code, 429)
        self.assertEqual(self.attempt("different", ip="192.0.2.2").status_code, 401)

    def test_success_clears_account_bucket_not_source_bucket(self):
        accounts.create_user("student", PASSWORD)
        self.assertEqual(self.attempt("student").status_code, 401)
        self.assertEqual(self.attempt("student", password=PASSWORD).status_code, 302)
        other = app.test_client()
        other.get("/login")
        self.assertEqual(self.attempt("student", client=other).status_code, 401)
        self.assertEqual(self.attempt("student", client=other).status_code, 401)
        self.assertEqual(self.attempt("student", client=other).status_code, 429)
        self.assertEqual(self.attempt("other", client=other).status_code, 401)
        self.assertEqual(self.attempt("other2", client=other).status_code, 429)

    def test_registration_rate_limit_and_expiry(self):
        self.client.get("/register")
        for _ in range(2):
            self.assertEqual(self.post_as(self.client, "/register", {
                "username": "newstudent", "password": "long-password", "confirm_password": "different"
            }).status_code, 400)
        response = self.post_as(self.client, "/register", {})
        self.assertEqual(response.status_code, 429)
        self.assertEqual(int(response.headers["Retry-After"]), auth_throttle.REGISTRATION_WINDOW)
        self.clock += auth_throttle.REGISTRATION_WINDOW
        self.assertEqual(self.post_as(self.client, "/register", {}).status_code, 400)

    def test_invalid_csrf_does_not_consume_attempts(self):
        for _ in range(6):
            response = self.client.post("/login", data={"username": "student", "password": "wrong"})
            self.assertEqual(response.status_code, 400)
        self.assertEqual(self.attempt("student").status_code, 401)

    def test_buckets_do_not_store_raw_identifiers(self):
        self.attempt("example_student")
        with closing(sqlite3.connect(database.DB_PATH)) as conn:
            rows = conn.execute("SELECT bucket FROM auth_throttle").fetchall()
        self.assertEqual(len(rows), 2)
        for (key,) in rows:
            self.assertRegex(key, r"^[0-9a-f]{64}$")

    def test_atomic_attempt_reservation(self):
        auth_throttle.init_throttle()
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: auth_throttle.consume([("test-bucket", 3)], 60),
                                    range(12)))
        self.assertEqual(results.count(0), 3)
        self.assertEqual(results.count(60), 9)


class BackupTests(WorkspaceTestCase):
    def test_backup_preserves_data_without_overwriting(self):
        user = accounts.create_user("student", PASSWORD)
        database.save_result([6.5] * 4, 6.5, user)
        dest = database.DB_PATH.parent / "backups" / "snapshot.db"
        self.assertEqual(backup_db.backup(database.DB_PATH, dest), dest)
        with closing(sqlite3.connect(dest)) as conn:
            self.assertEqual(conn.execute("SELECT username FROM users").fetchone()[0], "student")
            self.assertEqual(conn.execute("SELECT overall FROM results").fetchone()[0], 6.5)
            self.assertEqual(conn.execute("PRAGMA quick_check").fetchone()[0], "ok")
        before = dest.read_bytes()
        with self.assertRaises(FileExistsError):
            backup_db.backup(database.DB_PATH, dest)
        self.assertEqual(before, dest.read_bytes())

    def test_backup_rejects_same_file_and_missing_source(self):
        with self.assertRaises(ValueError):
            backup_db.backup(database.DB_PATH, database.DB_PATH)
        missing = database.DB_PATH.parent / "missing.db"
        dest = database.DB_PATH.parent / "copy.db"
        with self.assertRaises(sqlite3.OperationalError):
            backup_db.backup(missing, dest)
        self.assertFalse(missing.exists())
        self.assertFalse(dest.exists())
