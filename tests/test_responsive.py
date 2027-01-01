"""Server-rendered accessibility and mobile navigation contracts."""

from html.parser import HTMLParser
from unittest.mock import patch

import database
import practice_timer
from app import app
from tests.support import AuthenticatedTestCase


class Markup(HTMLParser):
    def __init__(self, content):
        self.tags = []
        self.title = ""
        self.in_title = False
        super().__init__()
        self.feed(content.decode("utf-8"))

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag == "title":
            self.in_title = True

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data

    def by_id(self, element_id):
        return next(attrs for tag, attrs in self.tags if attrs.get("id") == element_id)


class ResponsiveTests(AuthenticatedTestCase):
    ROUTES = ("/", "/results", "/analytics", "/planner", "/goals",
              "/vocabulary", "/flashcards", "/timer", "/settings")

    def markup(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        return Markup(response.data)

    def test_navigation_has_progressive_enhancement(self):
        for path in (*self.ROUTES, "/api-docs"):
            with self.subTest(path=path):
                html = self.markup(path)
                toggle = html.by_id("menu-toggle")
                self.assertIn("hidden", toggle)
                self.assertEqual(toggle["aria-controls"], "workspace-navigation")
                self.assertEqual(toggle["aria-expanded"], "false")
                self.assertEqual(toggle["type"], "button")
                self.assertNotIn("hidden", html.by_id("workspace-navigation"))
                links = [attrs.get("href") for tag, attrs in html.tags if tag == "a"]
                for route in self.ROUTES:
                    self.assertIn(route, links)
                self.assertIn("/account", links)
                self.assertTrue(any(
                    tag == "form" and attrs.get("action") == "/logout"
                    and attrs.get("method") == "POST"
                    for tag, attrs in html.tags
                ))

    def test_current_page_and_skip_link(self):
        for path in self.ROUTES:
            with self.subTest(path=path):
                html = self.markup(path)
                active = [attrs["href"] for tag, attrs in html.tags
                          if tag == "a" and attrs.get("aria-current") == "page"]
                self.assertEqual(active, [path])
                self.assertTrue(any(
                    tag == "a" and attrs.get("href") == "#main-content"
                    for tag, attrs in html.tags
                ))
                self.assertEqual(html.by_id("main-content")["tabindex"], "-1")

    def test_assets_and_viewports(self):
        for path in ("/", "/settings", "/api-docs"):
            html = self.markup(path)
            self.assertTrue(any(tag == "meta" and attrs.get("name") == "viewport"
                                and "width=device-width" in attrs.get("content", "")
                                for tag, attrs in html.tags))
            self.assertTrue(any(tag == "link" and attrs.get("href") == "/static/responsive.css"
                                for tag, attrs in html.tags))
            self.assertTrue(any(tag == "script" and attrs.get("src") == "/static/navigation.js"
                                and "defer" in attrs for tag, attrs in html.tags))
        for asset in ("responsive.css", "navigation.js"):
            response = self.client.get("/static/" + asset)
            self.assertEqual(response.status_code, 200)
            response.close()

    def test_auth_pages_are_responsive(self):
        guest = app.test_client()
        for path in ("/login", "/register"):
            response = guest.get(path)
            self.assertEqual(response.status_code, 200)
            html = Markup(response.data)
            self.assertTrue(any(tag == "meta" and attrs.get("name") == "viewport"
                                for tag, attrs in html.tags))
            self.assertTrue(any(tag == "link" and attrs.get("href") == "/static/responsive.css"
                                for tag, attrs in html.tags))
            self.assertTrue(any(tag == "body" and attrs.get("class") == "auth-page"
                                for tag, attrs in html.tags))
        self.assertIn(b'auth-page', self.client.get("/account").data)

    def test_settings_title_and_api_reference(self):
        response = self.client.get("/settings")
        self.assertEqual(Markup(response.data).title, "Settings | StudyTrack")
        self.assertEqual(response.data.count(b"<h2>Developer API</h2>"), 1)
        self.assertIn(b'href="/api-docs"', response.data)

    def test_tables_have_named_keyboard_scroll_regions(self):
        database.save_result([7] * 4, 7, self.user_id)
        practice_timer.init_timer()
        with patch.object(practice_timer, "now_seconds", return_value=1800000000):
            practice_timer.start_timer(self.user_id, "Reading")
        active = practice_timer.get_active(self.user_id)["id"]
        with patch.object(practice_timer, "now_seconds", return_value=1800000060):
            practice_timer.finish_timer(self.user_id, active)
        for path, name in (("/results", "Practice results table"),
                           ("/timer", "Saved sessions table"),
                           ("/api-docs", "API endpoints table")):
            html = self.markup(path)
            self.assertTrue(any(attrs.get("role") == "region"
                                and attrs.get("aria-label") == name
                                and attrs.get("tabindex") == "0"
                                for tag, attrs in html.tags if tag == "div"))
            self.assertTrue(any(attrs.get("class") == "table-scroll-hint"
                                for tag, attrs in html.tags if tag == "p"))
