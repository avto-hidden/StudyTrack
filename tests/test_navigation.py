import database
from tests.support import AuthenticatedTestCase


class NavigationTests(AuthenticatedTestCase):

    def test_navigation_links(self):
        for page in ["/", "/results", "/analytics"]:
            response = self.client.get(page)

            self.assertEqual(response.status_code, 200)
            self.assertIn(b'href="/results"', response.data)
            self.assertIn(b'href="/analytics"', response.data)

    def test_results_page(self):
        database.save_result([7, 7, 7, 7], 7.0, user_id=self.user_id)

        response = self.client.get("/results")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Results History", response.data)
        self.assertIn(b"Edit", response.data)
        self.assertIn(b"Delete", response.data)

    def test_analytics_page(self):
        database.save_result([7, 6, 7.5, 7], 7.0, user_id=self.user_id)

        response = self.client.get("/analytics")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Smart Analytics", response.data)
        self.assertIn(b"Matching Headings", response.data)

    def test_empty_analytics_page(self):
        response = self.client.get("/analytics")

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            b"Add practice results",
            response.data
        )

    def test_save_from_results_page(self):
        response = self.post(
            "/results",
            data={
                "Listening": "8",
                "Reading": "8",
                "Writing": "7.5",
                "Speaking": "7.5"
            }
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            database.get_results(self.user_id)[0]["overall"],
            8.0
        )

    def test_invalid_score_from_results_page(self):
        response = self.post(
            "/results",
            data={
                "Listening": "8",
                "Reading": "10",
                "Writing": "7",
                "Speaking": "7"
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Enter valid scores", response.data)
        self.assertEqual(len(database.get_results(self.user_id)), 0)