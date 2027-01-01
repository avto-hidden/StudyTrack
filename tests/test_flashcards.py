from app import app
from flashcards import ROUND_KEY, ROUND_SIZE
from tests.support import AuthenticatedTestCase
import vocabulary


class FlashcardsTests(AuthenticatedTestCase):

    def setUp(self):
        super().setUp()
        self.assertEqual(self.client.get("/flashcards").status_code, 200)

    def word(self, name="resilient", learned=False, owner=None):
        user_id = self.user_id if owner is None else owner
        word_id = vocabulary.add_word(user_id, {
            "word": name, "translation": "unique-meaning-" + name,
            "example": "unique-example-" + name
        })
        if learned:
            vocabulary.set_word_learned(user_id, word_id, True)
        return word_id

    def state(self):
        with self.client.session_transaction() as session:
            return session.get(ROUND_KEY)

    def start(self, mode="all"):
        response = self.post("/flashcards/start", {"mode": mode})
        self.assertEqual(response.status_code, 302)
        return self.state()

    def reveal(self, word_id=None):
        if word_id is None:
            word_id = self.state()["remaining"][0]
        return self.post("/flashcards/reveal", {"word_id": word_id})

    def answer(self, word_id, rating):
        return self.post("/flashcards/answer", {
            "word_id": word_id, "rating": rating
        })

    def test_navigation_and_empty_dictionary(self):
        self.assertIn(b'href="/flashcards"', self.client.get("/").data)
        self.assertIn(b"Practice Flashcards", self.client.get("/vocabulary").data)
        self.assertIn(b"Your vocabulary is empty", self.client.get("/flashcards").data)
        self.start()
        self.assertIn(b"No cards in this round", self.client.get("/flashcards").data)

    def test_guest_cannot_access_flashcards(self):
        guest = app.test_client()
        self.assertEqual(guest.get("/flashcards").location, "/login")
        for route in ("start", "reveal", "answer", "reset"):
            with self.subTest(route=route):
                self.assertEqual(guest.post("/flashcards/" + route).location, "/login")

    def test_deck_uses_own_learning_words_and_limits_round_size(self):
        own_words = {self.word(f"word{i}") for i in range(25)}
        learned = self.word("learnedword", learned=True)
        other, other_id = self.sign_in("other")
        foreign = self.word("foreignword", owner=other_id)
        state = self.start("learning")
        self.assertEqual(state["total"], ROUND_SIZE)
        self.assertEqual(len(set(state["remaining"])), ROUND_SIZE)
        self.assertTrue(set(state["remaining"]).issubset(own_words))
        self.assertNotIn(learned, state["remaining"])
        self.assertNotIn(foreign, state["remaining"])

    def test_reveal_hides_translation_until_requested(self):
        word_id = self.word()
        self.start()
        response = self.client.get("/flashcards")
        self.assertIn(b"resilient", response.data)
        self.assertNotIn(b"unique-meaning-resilient", response.data)
        self.assertNotIn(b"unique-example-resilient", response.data)
        self.assertEqual(self.reveal(word_id).status_code, 302)
        response = self.client.get("/flashcards")
        self.assertIn(b"unique-meaning-resilient", response.data)
        self.assertIn(b"unique-example-resilient", response.data)

    def test_known_answer_persists_and_finishes(self):
        word_id = self.word()
        self.start()
        self.reveal()
        self.assertEqual(self.answer(word_id, "known").status_code, 302)
        self.assertEqual(vocabulary.get_word(self.user_id, word_id)["learned"], 1)
        self.assertEqual(self.state()["known"], 1)
        self.assertEqual(self.state()["remaining"], [])
        self.assertIn(b"Review complete!", self.client.get("/flashcards").data)

    def test_again_marks_word_as_learning(self):
        word_id = self.word(learned=True)
        self.start("all")
        self.reveal()
        self.assertEqual(self.answer(word_id, "again").status_code, 302)
        self.assertEqual(vocabulary.get_word(self.user_id, word_id)["learned"], 0)
        self.assertEqual(self.state()["again"], 1)

    def test_answer_before_reveal_and_invalid_rating_rejected(self):
        word_id = self.word()
        self.start()
        self.assertEqual(self.answer(word_id, "known").status_code, 400)
        self.reveal()
        self.assertEqual(self.answer(word_id, "invalid").status_code, 400)
        self.assertEqual(vocabulary.get_word(self.user_id, word_id)["learned"], 0)
        self.assertEqual(self.state()["remaining"], [word_id])
        self.assertEqual(self.state()["known"], 0)

    def test_foreign_or_stale_card_cannot_be_answered(self):
        own = self.word("ownword")
        other, other_id = self.sign_in("other")
        foreign = self.word("foreignsecret", owner=other_id)
        self.start()
        self.assertEqual(self.reveal(foreign).status_code, 409)
        self.reveal(own)
        self.assertEqual(self.answer(foreign, "known").status_code, 409)
        self.assertNotIn(b"foreignsecret", self.client.get("/flashcards").data)
        self.assertEqual(vocabulary.get_word(other_id, foreign)["learned"], 0)
        self.assertEqual(self.answer(own, "known").status_code, 302)
        self.assertEqual(self.answer(own, "again").status_code, 409)

    def test_two_card_round_counts_and_advances(self):
        self.word("first")
        self.word("second")
        state = self.start()
        first, second = state["remaining"]
        self.reveal(first)
        self.answer(first, "known")
        self.assertEqual(self.state()["remaining"], [second])
        self.assertFalse(self.state()["revealed"])
        self.assertIn(b"Card 2 of 2", self.client.get("/flashcards").data)
        self.reveal(second)
        self.answer(second, "again")
        state = self.state()
        self.assertEqual((state["known"], state["again"], state["total"]), (1, 1, 2))
        self.assertEqual(state["remaining"], [])

    def test_deleted_card_is_skipped(self):
        self.word("first")
        self.word("second")
        first, second = self.start()["remaining"]
        self.reveal(first)
        vocabulary.delete_word(self.user_id, first)
        response = self.client.get("/flashcards")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.state()["remaining"], [second])
        self.assertEqual(self.state()["total"], 1)
        self.assertFalse(self.state()["revealed"])

    def test_reset_and_logout_clear_round(self):
        word_id = self.word()
        self.start()
        self.reveal()
        self.answer(word_id, "known")
        self.post("/flashcards/reset")
        self.assertIsNone(self.state())
        self.assertEqual(vocabulary.get_word(self.user_id, word_id)["learned"], 1)
        self.start()
        self.post("/logout")
        self.assertIsNone(self.state())
        self.assertEqual(self.client.get("/flashcards").location, "/login")

    def test_all_round_mutations_require_csrf(self):
        word_id = self.word()
        self.start()
        for route in ("start", "reveal", "answer", "reset"):
            with self.subTest(route=route):
                response = self.client.post("/flashcards/" + route, data={
                    "word_id": word_id, "mode": "all", "rating": "known"
                })
                self.assertEqual(response.status_code, 400)
        self.assertEqual(vocabulary.get_word(self.user_id, word_id)["learned"], 0)
        self.assertFalse(self.state()["revealed"])

    def test_round_reloads_and_forms_have_csrf_tokens(self):
        word_id = self.word()
        with self.client.session_transaction() as session:
            token = session["csrf_token"]
        token_field = f'value="{token}"'.encode()
        page = self.client.get("/flashcards")
        self.assertEqual(page.data.count(token_field), 2)
        self.start()
        page = self.client.get("/flashcards")
        self.assertEqual(page.data.count(token_field), 3)
        self.reveal(word_id)
        page = self.client.get("/flashcards")
        self.assertEqual(page.data.count(token_field), 3)
        self.assertIn(b"unique-meaning-resilient", page.data)
        self.assertTrue(self.state()["revealed"])
