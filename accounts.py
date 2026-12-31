import re
import sqlite3

from contextlib import closing
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

import database


def init_accounts():
    with closing(sqlite3.connect(database.DB_PATH)) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL COLLATE NOCASE UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()


def create_user(username, password):
    username = username.strip()

    if not re.fullmatch(r"[A-Za-z0-9_]{3,30}", username):
        raise ValueError(
            "Username must contain 3-30 letters, numbers or underscores."
        )

    if not 12 <= len(password) <= 128:
        raise ValueError(
            "Password must contain 12-128 characters."
        )

    password_hash = generate_password_hash(
        password, method="scrypt"
    )

    with closing(sqlite3.connect(database.DB_PATH)) as conn:
        try:
            cursor = conn.execute("""
                INSERT INTO users (username, password_hash)
                VALUES (?, ?)
            """, (username, password_hash))

            conn.commit()

            return cursor.lastrowid

        except sqlite3.IntegrityError:
            raise ValueError("Username is already taken.")


def authenticate_user(username, password):
    username = username.strip()

    if not re.fullmatch(r"[A-Za-z0-9_]{3,30}", username):
        return None

    if not 12 <= len(password) <= 128:
        return None

    with closing(sqlite3.connect(database.DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row

        user = conn.execute("""
            SELECT id, username, password_hash
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

    if user is None:
        return None

    if not check_password_hash(user["password_hash"], password):
        return None

    return {
        "id": user["id"],
        "username": user["username"]
    }


def get_user(user_id):
    with closing(sqlite3.connect(database.DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row

        user = conn.execute("""
            SELECT id, username
            FROM users
            WHERE id = ?
        """, (user_id,)).fetchone()

        return dict(user) if user else None