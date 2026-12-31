import sqlite3
from pathlib import Path
from contextlib import closing

DB_PATH = Path(__file__).resolve().parent / "studytrack.db"


def init_db():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT DEFAULT CURRENT_TIMESTAMP,
                listening REAL NOT NULL,
                reading REAL NOT NULL,
                writing REAL NOT NULL,
                speaking REAL NOT NULL,
                overall REAL NOT NULL
            )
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

        conn.commit()


def save_result(scores, overall):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("""
            INSERT INTO results
            (listening, reading, writing, speaking, overall)
            VALUES (?, ?, ?, ?, ?)
        """, (*scores, overall))

        conn.commit()


def get_results():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row

        return conn.execute("""
            SELECT * FROM results ORDER BY id DESC
        """).fetchall()


def get_target():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        result = conn.execute("""
            SELECT target FROM settings WHERE id = 1
        """).fetchone()

        return result[0]


def save_target(target):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("""
            UPDATE settings SET target = ? WHERE id = 1
        """, (target,))

        conn.commit()


def delete_result(result_id):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.execute("""
            DELETE FROM results WHERE id = ?
        """, (result_id,))

        conn.commit()

        return cursor.rowcount > 0


def get_result(result_id):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row

        return conn.execute("""
            SELECT * FROM results WHERE id = ?
        """, (result_id,)).fetchone()


def update_result(result_id, scores, overall):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.execute("""
            UPDATE results
            SET listening = ?,
                reading = ?,
                writing = ?,
                speaking = ?,
                overall = ?
            WHERE id = ?
        """, (*scores, overall, result_id))

        conn.commit()

        return cursor.rowcount > 0