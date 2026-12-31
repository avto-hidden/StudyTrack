import unittest

from analytics import analyze_results


def make_result(listening, reading, writing, speaking, overall):
    return {
        "listening": listening,
        "reading": reading,
        "writing": writing,
        "speaking": speaking,
        "overall": overall
    }


class AnalyticsTests(unittest.TestCase):

    def test_empty_results(self):
        self.assertIsNone(analyze_results([]))

    def test_skill_analysis(self):
        results = [
            make_result(7, 5, 8, 6, 6.5),
            make_result(6, 5.5, 7, 6, 6.0)
        ]

        analysis = analyze_results(results)

        self.assertEqual(analysis["strongest"], ["Writing"])
        self.assertEqual(analysis["weakest"], ["Reading"])
        self.assertEqual(analysis["average_overall"], 6.25)
        self.assertEqual(analysis["best_overall"], 6.5)

    def test_equal_skills(self):
        results = [
            make_result(6, 6, 6, 6, 6)
        ]

        analysis = analyze_results(results)

        self.assertTrue(analysis["balanced"])
        self.assertEqual(analysis["weakest"], [])

    def test_multiple_weakest_skills(self):
        results = [
            make_result(7, 6, 7, 6, 6.5)
        ]

        analysis = analyze_results(results)

        self.assertEqual(
            analysis["weakest"],
            ["Reading", "Speaking"]
        )

        self.assertEqual(
            len(analysis["recommendations"]),
            2
        )

    def test_recent_sessions(self):
        results = [
            make_result(6, 6, 6, 6, 6)
            for _ in range(10)
        ]

        results.append(make_result(9, 9, 9, 9, 9))

        analysis = analyze_results(results)

        self.assertEqual(analysis["count"], 10)
        self.assertEqual(analysis["average_overall"], 6.0)
        self.assertEqual(analysis["best_overall"], 9.0)