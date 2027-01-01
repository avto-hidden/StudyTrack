import sqlite3

from contextlib import closing

from deployment import database_path


DB_PATH = database_path()


def init_db():
    with closing(sqlite3.connect(DB_PATH)) as conn:

        conn.execute("BEGIN IMMEDIATE")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT DEFAULT CURRENT_TIMESTAMP,
                listening REAL NOT NULL,
                reading REAL NOT NULL,
                writing REAL NOT NULL,
                speaking REAL NOT NULL,
                overall REAL NOT NULL,
                user_id INTEGER NOT NULL DEFAULT 0
            )
        """)

        columns = {
            row[1]
            for row in conn.execute("PRAGMA table_info(results)")
        }

        if "user_id" not in columns:
            conn.execute("""
                ALTER TABLE results
                ADD COLUMN user_id INTEGER NOT NULL DEFAULT 0
            """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_results_user
            ON results(user_id, id)
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY,
                target REAL NOT NULL
            )
        """)

        conn.execute("""
            INSERT OR IGNORE INTO settings (id, target)
            VALUES (1, 8.0)
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_targets (
                user_id INTEGER PRIMARY KEY CHECK(user_id > 0),
                target REAL NOT NULL
            )
        """)

        conn.commit()


def save_result(scores, overall, user_id=0):
    with closing(sqlite3.connect(DB_PATH)) as conn:

        cursor = conn.execute("""
            INSERT INTO results (
                listening,
                reading,
                writing,
                speaking,
                overall,
                user_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (*scores, overall, user_id))

        conn.commit()

        return cursor.lastrowid


def get_results(user_id=0):
    with closing(sqlite3.connect(DB_PATH)) as conn:

        conn.row_factory = sqlite3.Row

        return conn.execute("""
            SELECT *
            FROM results
            WHERE user_id = ?
            ORDER BY id DESC
        """, (user_id,)).fetchall()


def get_target(user_id=0):
    with closing(sqlite3.connect(DB_PATH)) as conn:

        if user_id == 0:
            row = conn.execute("""
                SELECT target FROM settings
                WHERE id = 1
            """).fetchone()

        else:
            row = conn.execute("""
                SELECT target FROM user_targets
                WHERE user_id = ?
            """, (user_id,)).fetchone()

        return row[0] if row else 8.0


def save_target(target, user_id=0):
    with closing(sqlite3.connect(DB_PATH)) as conn:

        if user_id == 0:
            conn.execute("""
                UPDATE settings
                SET target = ?
                WHERE id = 1
            """, (target,))

        else:
            conn.execute("""
                INSERT INTO user_targets (user_id, target)
                VALUES (?, ?)
                ON CONFLICT(user_id)
                DO UPDATE SET target = excluded.target
            """, (user_id, target))

        conn.commit()


def delete_result(result_id, user_id=0):
    with closing(sqlite3.connect(DB_PATH)) as conn:

        cursor = conn.execute("""
            DELETE FROM results
            WHERE id = ? AND user_id = ?
        """, (result_id, user_id))

        conn.commit()

        return cursor.rowcount > 0


def get_result(result_id, user_id=0):
    with closing(sqlite3.connect(DB_PATH)) as conn:

        conn.row_factory = sqlite3.Row

        return conn.execute("""
            SELECT *
            FROM results
            WHERE id = ? AND user_id = ?
        """, (result_id, user_id)).fetchone()


def update_result(result_id, scores, overall, user_id=0):
    with closing(sqlite3.connect(DB_PATH)) as conn:

        cursor = conn.execute("""
            UPDATE results
            SET listening = ?,
                reading = ?,
                writing = ?,
                speaking = ?,
                overall = ?
            WHERE id = ? AND user_id = ?
        """, (*scores, overall, result_id, user_id))

        conn.commit()

        return cursor.rowcount > 0

def is_ready():
    """Check the database without creating a missing file or revealing details."""
    try:
        with closing(sqlite3.connect(DB_PATH.resolve().as_uri() + "?mode=ro",
                                     uri=True, timeout=1.0)) as conn:
            conn.execute("SELECT 1 FROM users LIMIT 1").fetchone()
            conn.execute("SELECT 1 FROM results LIMIT 1").fetchone()
        return True
    except (sqlite3.Error, OSError):
        return False
