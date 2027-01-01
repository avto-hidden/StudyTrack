import database
from tests.support import AuthenticatedTestCase


class StudyTrackTests(AuthenticatedTestCase):

    def test_home_page(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)

    def test_save_result(self):
        self.post("/", data={
            "Listening": "8",
            "Reading": "8",
            "Writing": "7.5",
            "Speaking": "7.5"
        })

        results = database.get_results(self.user_id)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["overall"], 8.0)

    def test_invalid_score(self):
        self.post("/", data={
            "Listening": "10",
            "Reading": "8",
            "Writing": "7.5",
            "Speaking": "7.5"
        })

        self.assertEqual(len(database.get_results(self.user_id)), 0)

    def test_default_target(self):
        self.assertEqual(database.get_target(self.user_id), 8.0)

    def test_update_target(self):
        response = self.post("/target", data={
            "target": "7.5"
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(database.get_target(self.user_id), 7.5)

    def test_invalid_target(self):
        response = self.post("/target", data={
            "target": "10"
        })

        self.assertEqual(response.status_code, 400)
        self.assertEqual(database.get_target(self.user_id), 8.0)