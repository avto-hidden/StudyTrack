"""Short, personal vocabulary review rounds."""

import random

from flask import Blueprint, abort, redirect, render_template, request, session, url_for

from auth import current_user_id
import vocabulary


flashcards_bp = Blueprint("flashcards", __name__)
ROUND_KEY = "flashcards_round"
ROUND_SIZE = 20


@flashcards_bp.before_request
def prepare_vocabulary():
    vocabulary.init_vocabulary()


def load_round():
    """Return the current round and next existing card."""
    state = session.get(ROUND_KEY)
    if not isinstance(state, dict) or state.get("user_id") != current_user_id():
        session.pop(ROUND_KEY, None)
        return None, None

    # A word may have been deleted in the vocabulary list in another tab.
    while state["remaining"]:
        card = vocabulary.get_word(current_user_id(), state["remaining"][0])
        if card is not None:
            return state, card

        state["remaining"] = state["remaining"][1:]
        state["total"] -= 1
        state["revealed"] = False
        session[ROUND_KEY] = state

    return state, None


def active_card():
    state, card = load_round()
    if card is None or request.form.get("word_id", type=int) != card["id"]:
        # A stale page, ended round or a word not belonging to this round.
        abort(409)
    return state, card


@flashcards_bp.route("/flashcards")
def flashcards_page():
    state, card = load_round()
    words = vocabulary.get_words(current_user_id())
    learned = sum(word["learned"] for word in words)
    completed = (state["known"] + state["again"]) if state else 0
    progress = round(100 * completed / state["total"]) if state and state["total"] else 0

    return render_template(
        "flashcards.html", state=state, card=card,
        total_words=len(words), learning_words=len(words) - learned,
        completed=completed, progress=progress, round_size=ROUND_SIZE
    )


@flashcards_bp.route("/flashcards/start", methods=["POST"])
def start_round():
    mode = request.form.get("mode", "")
    if mode not in {"all", "learning"}:
        abort(400)

    user_id = current_user_id()
    candidates = [
        word["id"] for word in vocabulary.get_words(user_id)
        if mode == "all" or not word["learned"]
    ]
    deck = random.sample(candidates, min(ROUND_SIZE, len(candidates)))

    session[ROUND_KEY] = {
        "user_id": user_id,
        "remaining": deck,
        "total": len(deck),
        "known": 0,
        "again": 0,
        "revealed": False,
    }
    return redirect(url_for("flashcards.flashcards_page"))


@flashcards_bp.route("/flashcards/reveal", methods=["POST"])
def reveal():
    state, _ = active_card()
    state["revealed"] = True
    session[ROUND_KEY] = state
    return redirect(url_for("flashcards.flashcards_page"))


@flashcards_bp.route("/flashcards/answer", methods=["POST"])
def answer():
    state, card = active_card()
    rating = request.form.get("rating")
    if not state["revealed"] or rating not in {"known", "again"}:
        abort(400)

    if not vocabulary.set_word_learned(
        current_user_id(), card["id"], rating == "known"
    ):
        # The card was deleted between checking and updating; skip it.
        load_round()
        return redirect(url_for("flashcards.flashcards_page"))

    state["remaining"] = state["remaining"][1:]
    state[rating] += 1
    state["revealed"] = False
    session[ROUND_KEY] = state
    return redirect(url_for("flashcards.flashcards_page"))


@flashcards_bp.route("/flashcards/reset", methods=["POST"])
def reset_round():
    session.pop(ROUND_KEY, None)
    return redirect(url_for("flashcards.flashcards_page"))
