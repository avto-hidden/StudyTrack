import sqlite3
from contextlib import closing

import database


def connect():
    conn = sqlite3.connect(database.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_learning_data():
    with closing(connect()) as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                title TEXT NOT NULL,
                skill TEXT NOT NULL,
                due_date TEXT NOT NULL,
                duration INTEGER NOT NULL
                    CHECK(duration BETWEEN 5 AND 180),
                completed INTEGER NOT NULL DEFAULT 0
                    CHECK(completed IN (0, 1))
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_goal_details (
                user_id INTEGER PRIMARY KEY REFERENCES users(id),
                exam_date TEXT NOT NULL DEFAULT '',
                listening REAL NOT NULL,
                reading REAL NOT NULL,
                writing REAL NOT NULL,
                speaking REAL NOT NULL
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_user_tasks
            ON user_tasks(user_id, completed, due_date)
        """)

        conn.commit()


def get_tasks(user_id):
    with closing(connect()) as conn:

        return conn.execute("""
            SELECT *
            FROM user_tasks
            WHERE user_id = ?
            ORDER BY completed ASC, due_date ASC, id DESC
        """, (user_id,)).fetchall()


def create_task(user_id, title, skill, due_date, duration):
    with closing(connect()) as conn:

        cursor = conn.execute("""
            INSERT INTO user_tasks (
                user_id,
                title,
                skill,
                due_date,
                duration
            )
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, title, skill, due_date, duration))

        conn.commit()

        return cursor.lastrowid


def toggle_task(user_id, task_id):
    with closing(connect()) as conn:

        cursor = conn.execute("""
            UPDATE user_tasks
            SET completed = 1 - completed
            WHERE id = ? AND user_id = ?
        """, (task_id, user_id))

        conn.commit()

        return cursor.rowcount > 0


def delete_task(user_id, task_id):
    with closing(connect()) as conn:

        cursor = conn.execute("""
            DELETE FROM user_tasks
            WHERE id = ? AND user_id = ?
        """, (task_id, user_id))

        conn.commit()

        return cursor.rowcount > 0


def get_goals(user_id):
    with closing(connect()) as conn:

        row = conn.execute("""
            SELECT
                COALESCE(t.target, 8.0) AS target,
                COALESCE(g.exam_date, '') AS exam_date,
                COALESCE(g.listening, t.target, 8.0) AS listening,
                COALESCE(g.reading, t.target, 8.0) AS reading,
                COALESCE(g.writing, t.target, 8.0) AS writing,
                COALESCE(g.speaking, t.target, 8.0) AS speaking
            FROM users u
            LEFT JOIN user_targets t ON u.id = t.user_id
            LEFT JOIN user_goal_details g ON u.id = g.user_id
            WHERE u.id = ?
        """, (user_id,)).fetchone()

        if row is None:
            raise ValueError("User not found.")

        return dict(row)


def save_goals(user_id, target, exam_date,
               listening, reading, writing, speaking):

    with closing(connect()) as conn:

        conn.execute("""
            INSERT INTO user_goal_details (
                user_id,
                exam_date,
                listening,
                reading,
                writing,
                speaking
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                exam_date = excluded.exam_date,
                listening = excluded.listening,
                reading = excluded.reading,
                writing = excluded.writing,
                speaking = excluded.speaking
        """, (
            user_id,
            exam_date,
            listening,
            reading,
            writing,
            speaking
        ))

        conn.execute("""
            INSERT INTO user_targets (user_id, target)
            VALUES (?, ?)
            ON CONFLICT(user_id)
            DO UPDATE SET target = excluded.target
        """, (user_id, target))

        conn.commit()