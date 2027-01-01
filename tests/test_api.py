from unittest.mock import patch

from app import app
from tests.support import AuthenticatedTestCase
import database
import learning_data
import vocabulary
import practice_timer


SCORES = dict(listening=8, reading=8, writing=7.5, speaking=7.5)
RESULTS = "/api/v1/results"


class ApiTests(AuthenticatedTestCase):
    def token(self, client):
        response = client.get("/api/v1/session")
        self.assertEqual(response.status_code, 200)
        return response.json["csrf_token"]

    def send(self, method, path, data=None, client=None):
        if client is None:
            client = self.client
        return client.open(path, method=method, json=data,
                           headers={"X-CSRF-Token": self.token(client)})

    def assert_json_error(self, response, code):
        self.assertEqual(response.status_code, code)
        self.assertTrue(response.is_json)
        self.assertEqual(response.json["error"]["code"], code)
        self.assertIsInstance(response.json["error"]["message"], str)

    def test_guest_requires_authentication(self):
        guest = app.test_client()
        for path in ("/api/v1", "/api/v1/", "/api/v1/session",
                     RESULTS, RESULTS + "/1", "/api/v1/analytics",
                     "/api/v1/goals", "/api/v1/tasks", "/api/v1/vocabulary",
                     "/api/v1/study-sessions"):
            with self.subTest(path=path):
                self.assert_json_error(guest.get(path), 401)
        self.assert_json_error(guest.post(RESULTS, json=SCORES), 401)
        self.assert_json_error(guest.put(RESULTS + "/1", json=SCORES), 401)
        self.assert_json_error(guest.delete(RESULTS + "/1"), 401)
        self.assertEqual(guest.get("/api-docs").location, "/login")

    def test_session_contains_only_public_user_fields(self):
        response = self.client.get("/api/v1/session")
        self.assertEqual(response.json["user"], {"id": self.user_id, "username": "student"})
        self.assertTrue(response.json["csrf_token"])
        with self.client.session_transaction() as session:
            self.assertEqual(response.json["csrf_token"], session["csrf_token"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_discovery_and_documentation(self):
        response = self.client.get("/api/v1")
        self.assertEqual(response.json["version"], "1")
        self.assertEqual(response.json["endpoints"]["results"], RESULTS)
        self.assertEqual(response.json, self.client.get("/api/v1/").json)
        docs = self.client.get("/api-docs")
        self.assertEqual(docs.status_code, 200)
        self.assertIn(b"API Reference", docs.data)
        self.assertIn(b'X-CSRF-Token', docs.data)
        self.assertIn(b'href="/api-docs"', self.client.get("/settings").data)

    def test_create_calculates_overall_and_location(self):
        response = self.send("POST", RESULTS, SCORES)
        self.assertEqual(response.status_code, 201)
        result = response.json["result"]
        self.assertEqual(result["overall"], 8.0)
        self.assertEqual(set(result), {"id", "date", "overall", *SCORES})
        self.assertEqual(response.location, RESULTS + "/" + str(result["id"]))
        saved = database.get_results(self.user_id)
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["overall"], 8.0)
        self.assertEqual(self.client.get(response.location).json["result"], result)

    def test_update_and_delete(self):
        result_id = database.save_result([8] * 4, 8, self.user_id)
        path = f"{RESULTS}/{result_id}"
        response = self.send("PUT", path, {key: 6.5 for key in SCORES})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["result"]["overall"], 6.5)
        self.assertEqual(database.get_result(result_id, self.user_id)["reading"], 6.5)
        deleted = self.send("DELETE", path)
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(deleted.data, b"")
        self.assert_json_error(self.client.get(path), 404)
        self.assert_json_error(self.send("DELETE", path), 404)

    def test_head_is_read_only(self):
        response = self.client.head(RESULTS, json=SCORES)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, b"")
        self.assertEqual(database.get_results(self.user_id), [])

    def test_invalid_json_scores(self):
        cases = [
            [], {}, {"listening": 8}, {**SCORES, "overall": 9},
            {**SCORES, "user_id": 999}, {**SCORES, "reading": True},
            {**SCORES, "reading": "8"}, {**SCORES, "reading": 7.3},
            {**SCORES, "reading": 10}, {**SCORES, "reading": -1},
            {**SCORES, "reading": None}, {**SCORES, "reading": float("nan")},
            {**SCORES, "reading": float("inf")},
        ]
        for data in cases:
            with self.subTest(data=data):
                self.assert_json_error(self.send("POST", RESULTS, data), 400)
        self.assertEqual(database.get_results(self.user_id), [])

    def test_invalid_content_type_and_malformed_json(self):
        headers = {"X-CSRF-Token": self.token(self.client)}
        self.assert_json_error(self.client.post(RESULTS, data=SCORES, headers=headers), 415)
        self.assert_json_error(self.client.post(
            RESULTS, data="{", content_type="application/json", headers=headers
        ), 400)

    def test_csrf_required_for_mutations(self):
        result_id = database.save_result([8] * 4, 8, self.user_id)
        path = f"{RESULTS}/{result_id}"
        self.token(self.client)
        for method, url in (("POST", RESULTS), ("PUT", path), ("DELETE", path)):
            for headers in ({}, {"X-CSRF-Token": "wrong"}):
                self.assert_json_error(self.client.open(
                    url, method=method, json={k: 9 for k in SCORES}, headers=headers
                ), 400)
        self.assertEqual(len(database.get_results(self.user_id)), 1)
        self.assertEqual(database.get_result(result_id, self.user_id)["overall"], 8)

    def test_results_account_isolation_and_legacy_rows(self):
        other, other_id = self.sign_in("other")
        own_id = database.save_result([7] * 4, 7, self.user_id)
        foreign_id = database.save_result([9] * 4, 9, other_id)
        legacy_id = database.save_result([6] * 4, 6)
        response = self.client.get(f"{RESULTS}?user_id={other_id}")
        self.assertEqual([item["id"] for item in response.json["items"]], [own_id])
        for row_id in (foreign_id, legacy_id, 999999):
            path = f"{RESULTS}/{row_id}"
            self.assert_json_error(self.client.get(path), 404)
            self.assert_json_error(self.send("PUT", path, SCORES), 404)
            self.assert_json_error(self.send("DELETE", path), 404)
        self.assertEqual(other.get(RESULTS).json["items"][0]["id"], foreign_id)
        self.assertEqual(database.get_result(foreign_id, other_id)["overall"], 9)
        self.assertIsNotNone(database.get_result(legacy_id))

    def test_pagination(self):
        ids = [database.save_result([7] * 4, 7, self.user_id) for _ in range(5)]
        data = self.client.get(RESULTS + "?limit=2&offset=1").json
        self.assertEqual([item["id"] for item in data["items"]], [ids[3], ids[2]])
        self.assertEqual((data["total"], data["limit"], data["offset"]), (5, 2, 1))
        self.assertEqual(self.client.get(RESULTS + "?offset=10").json["items"], [])

    def test_invalid_pagination(self):
        for path in (RESULTS, "/api/v1/tasks", "/api/v1/vocabulary", "/api/v1/study-sessions"):
            for query in ("limit=0", "limit=101", "offset=-1", "limit=abc", "offset=1000001"):
                with self.subTest(path=path, query=query):
                    self.assert_json_error(self.client.get(path + "?" + query), 400)

    def test_analytics_and_goals(self):
        other, other_id = self.sign_in("other")
        database.save_result([7] * 4, 7, self.user_id)
        database.save_result([9] * 4, 9, other_id)
        learning_data.save_goals(self.user_id, 7.5, "2027-06-01", 8, 8, 7, 7)
        learning_data.save_goals(other_id, 9, "2027-08-01", 9, 9, 9, 9)
        analysis = self.client.get("/api/v1/analytics").json["analytics"]
        self.assertEqual(analysis["count"], 1)
        self.assertEqual(analysis["best_overall"], 7)
        goals = self.client.get("/api/v1/goals").json["goals"]
        self.assertEqual(goals["target"], 7.5)
        self.assertEqual(goals["exam_date"], "2027-06-01")
        self.assertEqual(goals["writing"], 7)
        self.assertEqual(other.get("/api/v1/goals").json["goals"]["target"], 9)

    def test_tasks_are_private_and_serialized(self):
        _, other_id = self.sign_in("other")
        own = learning_data.create_task(self.user_id, "Read a passage", "Reading", "2027-06-01", 30)
        learning_data.create_task(other_id, "Other person", "Writing", "2027-06-01", 30)
        learning_data.toggle_task(self.user_id, own)
        data = self.client.get("/api/v1/tasks").json
        self.assertEqual(data["total"], 1)
        item = data["items"][0]
        self.assertEqual(item["id"], own)
        self.assertIs(item["completed"], True)
        self.assertNotIn("user_id", item)

    def test_vocabulary_is_private_and_serialized(self):
        _, other_id = self.sign_in("other")
        self.client.get("/api/v1/vocabulary")
        vocabulary.add_word(self.user_id, dict(word="example", translation="пример", example="For example."))
        vocabulary.add_word(other_id, dict(word="other", translation="другое", example=""))
        words = vocabulary.get_words(self.user_id)
        vocabulary.set_word_learned(self.user_id, words[0]["id"], True)
        data = self.client.get("/api/v1/vocabulary").json
        self.assertEqual(data["total"], 1)
        item = data["items"][0]
        self.assertEqual(item["word"], "example")
        self.assertIs(item["learned"], True)
        self.assertNotIn("user_id", item)
        self.assertNotIn("word_key", item)

    def test_study_sessions_and_statistics(self):
        _, other_id = self.sign_in("other")
        self.client.get("/api/v1/study-sessions")
        for owner, skill, start, duration in (
            (self.user_id, "Reading", 1800000000, 60),
            (self.user_id, "Listening", 1800001000, 120),
            (other_id, "Writing", 1800002000, 200),
        ):
            with patch.object(practice_timer, "now_seconds", return_value=start):
                self.assertTrue(practice_timer.start_timer(owner, skill))
            active = practice_timer.get_active(owner)["id"]
            with patch.object(practice_timer, "now_seconds", return_value=start + duration):
                self.assertGreater(practice_timer.finish_timer(owner, active), 0)
        data = self.client.get("/api/v1/study-sessions?limit=1").json
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["statistics"]["total_seconds"], 180)
        self.assertEqual(data["items"][0]["skill"], "Listening")
        self.assertEqual(data["items"][0]["duration_seconds"], 120)
        self.assertNotIn("user_id", data["items"][0])
        self.assertEqual(self.client.get("/api/v1/study-sessions?limit=1&offset=1").json["items"][0]["skill"], "Reading")

    def test_empty_data(self):
        for path in (RESULTS, "/api/v1/tasks", "/api/v1/vocabulary", "/api/v1/study-sessions"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json["items"], [])
            self.assertEqual(response.json["total"], 0)
        self.assertIsNone(self.client.get("/api/v1/analytics").json["analytics"])
        self.assertEqual(self.client.get("/api/v1/goals").json["goals"]["target"], 8)

    def test_http_errors_and_cache_headers(self):
        response = self.client.get("/api/v1/unknown")
        self.assert_json_error(response, 404)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        response = self.client.patch(RESULTS, json=SCORES)
        self.assert_json_error(response, 405)
        self.assertIn("POST", response.headers["Allow"])
        self.assertFalse(self.client.get("/unknown").is_json)
        self.assertNotIn("Access-Control-Allow-Origin", self.client.get(RESULTS).headers)

    def test_oversized_json_body(self):
        response = self.client.post(RESULTS, data='"' + "a" * 70000 + '"',
                                    content_type="application/json",
                                    headers={"X-CSRF-Token": self.token(self.client)})
        self.assert_json_error(response, 413)
        self.assertEqual(database.get_results(self.user_id), [])
