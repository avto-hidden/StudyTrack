from unittest.mock import patch

from app import app
from tests.support import AuthenticatedTestCase, PASSWORD
import practice_timer as timer


class PracticeTimerTests(AuthenticatedTestCase):

    def setUp(self):
        super().setUp()
        self.clock = 1_800_000_000
        patcher = patch.object(timer, "now_seconds", side_effect=lambda: self.clock)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.assertEqual(self.client.get("/timer").status_code, 200)

    def start(self, skill="Reading"):
        response = self.post("/timer/start", {"skill": skill})
        self.assertEqual(response.status_code, 302)
        return timer.get_active(self.user_id)["id"]

    def action(self, timer_id, action):
        return self.post(f"/timer/{timer_id}/{action}")

    def save(self, skill, duration):
        active = self.start(skill)
        self.clock += duration
        self.assertEqual(self.action(active, "finish").status_code, 302)
        return timer.get_history(self.user_id)[0]["id"]

    def test_page_navigation_and_empty_state(self):
        self.assertIn(b'href="/timer"', self.client.get("/").data)
        self.assertIn(b"Open Practice Timer", self.client.get("/planner").data)
        response = self.client.get("/timer")
        self.assertIn(b"Practice Timer", response.data)
        self.assertIn(b"00:00:00", response.data)
        self.assertIn(b"No practice sessions saved yet", response.data)

    def test_timer_survives_refresh(self):
        active = self.start("Listening")
        self.clock += 65
        response = self.client.get("/timer")
        self.assertIn(b"00:01:05", response.data)
        self.assertIn(b'data-elapsed="65"', response.data)
        self.assertIn(b'data-running="true"', response.data)
        self.assertEqual(timer.get_active(self.user_id)["id"], active)

    def test_invalid_skill_and_duplicate_start(self):
        response = self.post("/timer/start", {"skill": "Unknown"})
        self.assertEqual(response.status_code, 400)
        self.assertIsNone(timer.get_active(self.user_id))
        active = self.start()
        response = self.post("/timer/start", {"skill": "Speaking"})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(timer.get_active(self.user_id)["id"], active)
        self.assertEqual(timer.get_active(self.user_id)["skill"], "Reading")

    def test_pause_resume_excludes_break_time(self):
        active = self.start()
        self.clock += 30
        self.assertEqual(self.action(active, "pause").status_code, 302)
        self.clock += 300
        response = self.client.get("/timer")
        self.assertIn(b"00:00:30", response.data)
        self.assertIn(b'data-running="false"', response.data)
        self.assertEqual(self.action(active, "resume").status_code, 302)
        self.clock += 40
        self.assertEqual(self.action(active, "finish").status_code, 302)
        self.assertEqual(timer.get_history(self.user_id)[0]["duration_seconds"], 70)

    def test_finish_running_timer_saves_once(self):
        active = self.start("Writing")
        self.clock += 125
        self.assertEqual(self.action(active, "finish").status_code, 302)
        self.assertIsNone(timer.get_active(self.user_id))
        history = timer.get_history(self.user_id)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["duration_seconds"], 125)
        self.assertEqual(history[0]["skill"], "Writing")
        self.assertEqual(self.action(active, "finish").status_code, 404)
        self.assertEqual(len(timer.get_history(self.user_id)), 1)

    def test_finish_paused_timer_excludes_later_time(self):
        active = self.start()
        self.clock += 15
        self.action(active, "pause")
        self.clock += 600
        self.assertEqual(self.action(active, "finish").status_code, 302)
        self.assertEqual(timer.get_history(self.user_id)[0]["duration_seconds"], 15)

    def test_zero_duration_not_saved(self):
        active = self.start()
        self.assertEqual(self.action(active, "finish").status_code, 400)
        self.assertEqual(timer.get_active(self.user_id)["id"], active)
        self.assertEqual(timer.get_history(self.user_id), [])

    def test_cancel_and_stale_timer_ids(self):
        active = self.start()
        self.clock += 60
        self.assertEqual(self.action(active, "cancel").status_code, 302)
        self.assertIsNone(timer.get_active(self.user_id))
        self.assertEqual(timer.get_history(self.user_id), [])
        new_active = self.start()
        self.assertNotEqual(new_active, active)
        self.assertEqual(self.action(active, "cancel").status_code, 404)
        self.assertEqual(timer.get_active(self.user_id)["id"], new_active)

    def test_statistics_and_delete_update_totals(self):
        first = self.save("Reading", 120)
        self.save("Listening", 180)
        self.save("Reading", 30)
        stats = timer.get_statistics(self.user_id)
        self.assertEqual(stats["count"], 3)
        self.assertEqual(stats["total_seconds"], 330)
        self.assertEqual(stats["by_skill"]["Reading"], 150)
        self.assertEqual(stats["by_skill"]["Listening"], 180)
        self.assertIn(b"00:05:30", self.client.get("/timer").data)
        self.assertEqual(self.post(f"/timer/sessions/{first}/delete").status_code, 302)
        self.assertEqual(timer.get_statistics(self.user_id)["total_seconds"], 210)

    def test_history_limits_display_not_statistics(self):
        for _ in range(22):
            self.save("Reading", 10)
        self.assertEqual(len(timer.get_history(self.user_id)), 20)
        self.assertEqual(timer.get_statistics(self.user_id)["count"], 22)
        self.assertEqual(timer.get_statistics(self.user_id)["total_seconds"], 220)

    def test_account_isolation_of_active_timer_and_history(self):
        saved = self.save("Speaking", 100)
        active = self.start("Writing")
        other, other_id = self.sign_in("other")
        self.assertIsNone(timer.get_active(other_id))
        self.assertEqual(timer.get_history(other_id), [])
        for action in ("pause", "resume", "finish", "cancel"):
            self.assertEqual(self.post_as(other, f"/timer/{active}/{action}").status_code, 404)
        self.assertEqual(self.post_as(other, f"/timer/sessions/{saved}/delete").status_code, 404)
        self.assertEqual(timer.get_statistics(other_id)["total_seconds"], 0)
        self.assertEqual(timer.get_active(self.user_id)["id"], active)
        self.assertEqual(timer.get_statistics(self.user_id)["total_seconds"], 100)
        response = self.post_as(other, "/timer/start", {"skill": "Listening"})
        self.assertEqual(response.status_code, 302)
        self.assertNotEqual(timer.get_active(other_id)["id"], active)

    def test_authentication_and_csrf_required(self):
        active = self.start()
        guest = app.test_client()
        self.assertEqual(guest.get("/timer").location, "/login")
        routes = (
            "/timer/start", f"/timer/{active}/pause", f"/timer/{active}/resume",
            f"/timer/{active}/finish", f"/timer/{active}/cancel", "/timer/sessions/1/delete"
        )
        for route in routes:
            with self.subTest(route=route):
                self.assertEqual(guest.post(route).location, "/login")
                self.assertEqual(self.client.post(route).status_code, 400)
        self.assertEqual(timer.get_active(self.user_id)["id"], active)
        self.assertEqual(timer.get_history(self.user_id), [])

    def test_timer_survives_logout_and_login(self):
        active = self.start()
        self.clock += 40
        self.assertEqual(self.post("/logout").status_code, 302)
        self.clock += 20
        self.client.get("/login")
        response = self.post("/login", {"username": "student", "password": PASSWORD})
        self.assertEqual(response.status_code, 302)
        self.assertIn(b"00:01:00", self.client.get("/timer").data)
        self.assertEqual(timer.get_active(self.user_id)["id"], active)

    def test_timer_script_and_forms(self):
        with self.client.session_transaction() as session:
            token = session["csrf_token"]
        field = f'value="{token}"'.encode()
        self.assertEqual(self.client.get("/timer").data.count(field), 2)
        self.start()
        response = self.client.get("/timer")
        self.assertEqual(response.data.count(field), 4)
        self.assertIn(b"/static/timer.js", response.data)
        script = self.client.get("/static/timer.js")
        self.addCleanup(script.close)
        self.assertEqual(script.status_code, 200)
        self.assertIn(b"performance.now()", script.data)
