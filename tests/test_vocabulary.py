from html.parser import HTMLParser

from app import app
from tests.support import AuthenticatedTestCase
import vocabulary


class VocabularyForms(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_post = False
        self.tokens = []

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


class VocabularyTests(AuthenticatedTestCase):
    def setUp(self):
        super().setUp()
        response = self.client.get("/vocabulary")
        self.assertEqual(response.status_code, 200)

    def add(self, word="resilient", translation="устойчивый", example="Keep trying."):
        response = self.post("/vocabulary", {
            "word": word, "translation": translation, "example": example
        })
        self.assertEqual(response.status_code, 302)
        return vocabulary.get_words(self.user_id)[0]["id"]

    def test_vocabulary_navigation_and_empty_page(self):
        response = self.client.get("/")
        self.assertIn(b'href="/vocabulary"', response.data)
        response = self.client.get("/vocabulary")
        self.assertIn(b"Vocabulary Trainer", response.data)
        self.assertIn(b"No words yet.", response.data)

    def test_create_word(self):
        word_id = self.add("  resilient  ", " устойчивый ", "Keep trying.")
        word = vocabulary.get_word(self.user_id, word_id)
        self.assertEqual(word["word"], "resilient")
        self.assertEqual(word["translation"], "устойчивый")
        self.assertEqual(word["example"], "Keep trying.")
        self.assertEqual(word["learned"], 0)
        self.assertIn("устойчивый", self.client.get("/vocabulary").get_data(as_text=True))

    def test_duplicate_word_case_insensitive(self):
        self.add()
        response = self.post("/vocabulary", {
            "word": "RESILIENT", "translation": "different"
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"already in your vocabulary", response.data)
        self.assertEqual(len(vocabulary.get_words(self.user_id)), 1)

    def test_invalid_inputs(self):
        cases = (
            {"word": "", "translation": "meaning"},
            {"word": "word", "translation": " "},
            {"word": "x" * 101, "translation": "meaning"},
            {"word": "word", "translation": "x" * 201},
            {"word": "word", "translation": "meaning", "example": "x" * 501},
            {"word": "\x00word", "translation": "meaning"}
        )
        for data in cases:
            with self.subTest(data=data):
                self.assertEqual(self.post("/vocabulary", data).status_code, 400)
        self.assertEqual(vocabulary.get_words(self.user_id), [])

    def test_mark_learned_and_review_again(self):
        word_id = self.add()
        self.assertEqual(self.post(f"/vocabulary/{word_id}/toggle").status_code, 302)
        self.assertEqual(vocabulary.get_word(self.user_id, word_id)["learned"], 1)
        self.assertIn(b'value="100"', self.client.get("/vocabulary").data)
        self.assertEqual(self.post(f"/vocabulary/{word_id}/toggle").status_code, 302)
        self.assertEqual(vocabulary.get_word(self.user_id, word_id)["learned"], 0)

    def test_search_and_status_filter(self):
        learned_id = self.add("resilient", "Устойчивый", "Keep trying.")
        self.add("inquisitive", "любознательный", "Ask questions.")
        self.post(f"/vocabulary/{learned_id}/toggle")
        response = self.client.get("/vocabulary", query_string={"q": "УСТОЙЧИВЫЙ"})
        self.assertIn(b"<h3>resilient</h3>", response.data)
        self.assertNotIn(b"inquisitive", response.data)
        response = self.client.get("/vocabulary?status=learned")
        self.assertIn(b"<h3>resilient</h3>", response.data)
        self.assertNotIn(b"inquisitive", response.data)
        response = self.client.get("/vocabulary?status=learning")
        self.assertIn(b"inquisitive", response.data)
        self.assertNotIn(b'<h3>resilient</h3>', response.data)
        self.assertIn(b"No words match", self.client.get("/vocabulary?q=nonexistent").data)

    def test_edit_preserves_learned_status(self):
        word_id = self.add()
        self.post(f"/vocabulary/{word_id}/toggle")
        self.assertEqual(self.client.get(f"/vocabulary/{word_id}/edit").status_code, 200)
        response = self.post(f"/vocabulary/{word_id}/edit", {
            "word": "resilience", "translation": "стойкость", "example": "Learn from mistakes."
        })
        self.assertEqual(response.status_code, 302)
        word = vocabulary.get_word(self.user_id, word_id)
        self.assertEqual(word["word"], "resilience")
        self.assertEqual(word["learned"], 1)

    def test_duplicate_edit_does_not_overwrite(self):
        word_id = self.add()
        self.add("inquisitive")
        response = self.post(f"/vocabulary/{word_id}/edit", {
            "word": "INQUISITIVE", "translation": "new"
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(vocabulary.get_word(self.user_id, word_id)["word"], "resilient")

    def test_delete_only_selected_word(self):
        word_id = self.add()
        other_id = self.add("inquisitive")
        self.assertEqual(self.post(f"/vocabulary/{word_id}/delete").status_code, 302)
        self.assertIsNone(vocabulary.get_word(self.user_id, word_id))
        self.assertIsNotNone(vocabulary.get_word(self.user_id, other_id))
        self.assertEqual(self.client.get(f"/vocabulary/{word_id}/delete").status_code, 405)

    def test_account_isolation(self):
        word_id = self.add("privateword", "private translation")
        other, other_id = self.sign_in("other")
        response = other.get("/vocabulary")
        self.assertNotIn(b"privateword", response.data)
        self.assertEqual(other.get(f"/vocabulary/{word_id}/edit").status_code, 404)
        self.assertEqual(self.post_as(other, f"/vocabulary/{word_id}/edit", {
            "word": "changed", "translation": "changed"
        }).status_code, 404)
        self.assertEqual(self.post_as(other, f"/vocabulary/{word_id}/toggle").status_code, 404)
        self.assertEqual(self.post_as(other, f"/vocabulary/{word_id}/delete").status_code, 404)
        self.assertEqual(self.post_as(other, "/vocabulary", {
            "word": "privateword", "translation": "another meaning"
        }).status_code, 302)
        self.assertEqual(vocabulary.get_word(self.user_id, word_id)["translation"], "private translation")
        self.assertEqual(vocabulary.get_words(other_id)[0]["translation"], "another meaning")

    def test_requires_login_and_csrf(self):
        word_id = self.add()
        guest = app.test_client()
        for route in ("/vocabulary", f"/vocabulary/{word_id}/edit"):
            self.assertEqual(guest.get(route).location, "/login")
        for route in ("/vocabulary", f"/vocabulary/{word_id}/edit",
                      f"/vocabulary/{word_id}/toggle", f"/vocabulary/{word_id}/delete"):
            self.assertEqual(guest.post(route).location, "/login")
            self.assertEqual(self.client.post(route).status_code, 400)
        self.assertEqual(vocabulary.get_word(self.user_id, word_id)["learned"], 0)

    def test_post_forms_are_protected_and_text_is_escaped(self):
        word_id = self.add("<b>word</b>", "<b>meaning</b>")
        with self.client.session_transaction() as session:
            token = session["csrf_token"]
        for route, count in (("/vocabulary", 4), (f"/vocabulary/{word_id}/edit", 2)):
            response = self.client.get(route)
            parser = VocabularyForms()
            parser.feed(response.get_data(as_text=True))
            self.assertEqual(parser.tokens, [token] * count)
            self.assertIn(b"&lt;b&gt;word&lt;/b&gt;", response.data)
            self.assertNotIn(b"<b>word</b>", response.data)
