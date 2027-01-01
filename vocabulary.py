"""Personal vocabulary lists with account-scoped queries."""

import sqlite3
import unicodedata
from contextlib import closing

from flask import Blueprint, abort, redirect, render_template, request, url_for

from auth import current_user_id
from learning_data import connect


vocabulary_bp = Blueprint("vocabulary", __name__)


@vocabulary_bp.before_request
def init_vocabulary():
    with closing(connect()) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS vocabulary_words (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                word TEXT NOT NULL CHECK(length(word) BETWEEN 1 AND 100),
                word_key TEXT NOT NULL,
                translation TEXT NOT NULL CHECK(length(translation) BETWEEN 1 AND 200),
                example TEXT NOT NULL DEFAULT '' CHECK(length(example) <= 500),
                learned INTEGER NOT NULL DEFAULT 0 CHECK(learned IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, word_key)
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_vocabulary_user
            ON vocabulary_words(user_id, id)
        """)
        conn.commit()


def normalize(text):
    return unicodedata.normalize("NFKC", text).casefold()


def read_values(form):
    return {
        "word": " ".join(form.get("word", "").split()),
        "translation": form.get("translation", "").strip(),
        "example": form.get("example", "").strip(),
    }


def validate(values):
    if any("\x00" in value for value in values.values()):
        raise ValueError("Please remove invalid characters.")
    if not 1 <= len(values["word"]) <= 100:
        raise ValueError("Enter a word or phrase of 1–100 characters.")
    if not 1 <= len(values["translation"]) <= 200:
        raise ValueError("Enter a translation of 1–200 characters.")
    if len(values["example"]) > 500:
        raise ValueError("The example must contain at most 500 characters.")


def get_words(user_id):
    with closing(connect()) as conn:
        return conn.execute("""
            SELECT * FROM vocabulary_words
            WHERE user_id = ? ORDER BY id DESC
        """, (user_id,)).fetchall()


def get_word(user_id, word_id):
    with closing(connect()) as conn:
        return conn.execute("""
            SELECT * FROM vocabulary_words
            WHERE user_id = ? AND id = ?
        """, (user_id, word_id)).fetchone()


def add_word(user_id, values):
    validate(values)
    with closing(connect()) as conn:
        cursor = conn.execute("""
            INSERT INTO vocabulary_words (user_id, word, word_key, translation, example)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id, word_key) DO NOTHING
        """, (user_id, values["word"], normalize(values["word"]),
              values["translation"], values["example"]))
        if cursor.rowcount == 0:
            raise ValueError("This word is already in your vocabulary.")
        conn.commit()
        return cursor.lastrowid


def update_word(user_id, word_id, values):
    validate(values)
    with closing(connect()) as conn:
        try:
            cursor = conn.execute("""
                UPDATE vocabulary_words
                SET word = ?, word_key = ?, translation = ?, example = ?
                WHERE user_id = ? AND id = ?
            """, (values["word"], normalize(values["word"]), values["translation"],
                  values["example"], user_id, word_id))
        except sqlite3.IntegrityError as exc:
            raise ValueError("This word is already in your vocabulary.") from exc
        conn.commit()
        return cursor.rowcount > 0


def toggle_word(user_id, word_id):
    with closing(connect()) as conn:
        cursor = conn.execute("""
            UPDATE vocabulary_words SET learned = 1 - learned
            WHERE user_id = ? AND id = ?
        """, (user_id, word_id))
        conn.commit()
        return cursor.rowcount > 0


def set_word_learned(user_id, word_id, learned):
    """Set an explicit review outcome instead of blindly toggling it."""
    with closing(connect()) as conn:
        cursor = conn.execute("""
            UPDATE vocabulary_words SET learned = ?
            WHERE user_id = ? AND id = ?
        """, (int(learned), user_id, word_id))
        conn.commit()
        return cursor.rowcount > 0


def delete_word(user_id, word_id):
    with closing(connect()) as conn:
        cursor = conn.execute("""
            DELETE FROM vocabulary_words WHERE user_id = ? AND id = ?
        """, (user_id, word_id))
        conn.commit()
        return cursor.rowcount > 0


@vocabulary_bp.route("/vocabulary", methods=["GET", "POST"])
def vocabulary_page():
    user_id = current_user_id()
    values = {"word": "", "translation": "", "example": ""}
    error = None

    if request.method == "POST":
        values = read_values(request.form)
        try:
            add_word(user_id, values)
        except ValueError as exc:
            error = str(exc)
        else:
            return redirect(url_for("vocabulary.vocabulary_page"))

    words = get_words(user_id)
    total = len(words)
    learned = sum(word["learned"] for word in words)
    query = request.args.get("q", "").strip()[:100]
    status = request.args.get("status", "all")
    if status not in {"all", "learning", "learned"}:
        status = "all"

    visible = [
        word for word in words
        if (status == "all"
            or (status == "learned" and word["learned"])
            or (status == "learning" and not word["learned"]))
        and (not query or any(normalize(query) in normalize(word[key])
                             for key in ("word", "translation", "example")))
    ]

    return render_template(
        "vocabulary.html", words=visible, total=total, learned=learned,
        learning=total - learned, progress=round(100 * learned / total) if total else 0,
        query=query, status=status, values=values, error=error
    ), 400 if error else 200


@vocabulary_bp.route("/vocabulary/<int:word_id>/edit", methods=["GET", "POST"])
def edit_page(word_id):
    user_id = current_user_id()
    word = get_word(user_id, word_id)
    if word is None:
        abort(404)

    values = dict(word)
    error = None
    if request.method == "POST":
        values = read_values(request.form)
        try:
            if not update_word(user_id, word_id, values):
                abort(404)
        except ValueError as exc:
            error = str(exc)
        else:
            return redirect(url_for("vocabulary.vocabulary_page"))

    return render_template("vocabulary_edit.html", values=values, error=error), 400 if error else 200


@vocabulary_bp.route("/vocabulary/<int:word_id>/toggle", methods=["POST"])
def toggle(word_id):
    if not toggle_word(current_user_id(), word_id):
        abort(404)
    return redirect(url_for("vocabulary.vocabulary_page"))


@vocabulary_bp.route("/vocabulary/<int:word_id>/delete", methods=["POST"])
def remove(word_id):
    if not delete_word(current_user_id(), word_id):
        abort(404)
    return redirect(url_for("vocabulary.vocabulary_page"))
