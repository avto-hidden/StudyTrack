"""Small SQLite-backed rate limiter for a single-instance learning app."""

import hashlib
import hmac
import math
import re
import sqlite3
import time
from contextlib import closing

from flask import current_app, request

import database


LOGIN_WINDOW = 15 * 60
REGISTRATION_WINDOW = 60 * 60
LOGIN_ACCOUNT_LIMIT = 8
LOGIN_SOURCE_LIMIT = 30
REGISTRATION_LIMIT = 5


def now_seconds():
    return time.time()


def digest(kind, identifier):
    key = current_app.secret_key.encode("utf-8")
    message = f"studytrack-throttle:{kind}:{identifier}".encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def init_throttle():
    with closing(sqlite3.connect(database.DB_PATH)) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS auth_throttle (
                bucket TEXT PRIMARY KEY,
                attempts INTEGER NOT NULL,
                expires_at REAL NOT NULL
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_auth_throttle_expiry
            ON auth_throttle(expires_at)
        """)
        conn.commit()


def account_bucket(username):
    # One case-insensitive bucket per possible account; malformed names share a bucket.
    normalized = username.strip().lower()
    if not re.fullmatch(r"[a-z0-9_]{3,30}", normalized):
        normalized = "<invalid>"
    return digest("login-account", normalized)


def consume(buckets, window):
    """Reserve an attempt atomically, or return seconds until the next attempt."""
    now = now_seconds()
    with closing(sqlite3.connect(database.DB_PATH)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM auth_throttle WHERE expires_at <= ?", (now,))
        rows = []
        retry_after = 0
        for bucket, limit in buckets:
            row = conn.execute(
                "SELECT attempts, expires_at FROM auth_throttle WHERE bucket = ?",
                (bucket,)
            ).fetchone()
            if row is not None and row[0] >= limit:
                retry_after = max(retry_after, math.ceil(row[1] - now))
            rows.append((bucket, row))
        if not retry_after:
            for bucket, row in rows:
                if row is None:
                    conn.execute(
                        "INSERT INTO auth_throttle VALUES (?, 1, ?)",
                        (bucket, now + window)
                    )
                else:
                    conn.execute(
                        "UPDATE auth_throttle SET attempts = attempts + 1 WHERE bucket = ?",
                        (bucket,)
                    )
        conn.commit()
    return retry_after


def reserve_login(username):
    if not current_app.config["AUTH_THROTTLE_ENABLED"]:
        return 0
    init_throttle()
    source = digest("login-source", request.remote_addr or "<unknown>")
    return consume(
        [(source, LOGIN_SOURCE_LIMIT), (account_bucket(username), LOGIN_ACCOUNT_LIMIT)],
        LOGIN_WINDOW,
    )


def clear_account_attempts(username):
    if current_app.config["AUTH_THROTTLE_ENABLED"]:
        with closing(sqlite3.connect(database.DB_PATH)) as conn:
            conn.execute("DELETE FROM auth_throttle WHERE bucket = ?", (account_bucket(username),))
            conn.commit()


def reserve_registration():
    if not current_app.config["AUTH_THROTTLE_ENABLED"]:
        return 0
    init_throttle()
    source = digest("register-source", request.remote_addr or "<unknown>")
    return consume([(source, REGISTRATION_LIMIT)], REGISTRATION_WINDOW)
