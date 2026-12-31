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