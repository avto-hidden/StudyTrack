"""Server-side stopwatch and a private history of logged study sessions."""

import time
from contextlib import closing
from datetime import datetime, timezone

from flask import Blueprint, abort, redirect, render_template, request, url_for

from auth import current_user_id
from learning_data import connect


timer_bp = Blueprint("timer", __name__)
SKILLS = ("Listening", "Reading", "Writing", "Speaking")


def now_seconds():
    return int(time.time())


@timer_bp.before_request
def init_timer():
    with closing(connect()) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS active_timers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL UNIQUE REFERENCES users(id),
                skill TEXT NOT NULL CHECK(skill IN ('Listening', 'Reading', 'Writing', 'Speaking')),
                started_at INTEGER NOT NULL,
                running_since INTEGER,
                elapsed_seconds INTEGER NOT NULL DEFAULT 0 CHECK(elapsed_seconds >= 0)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS practice_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                skill TEXT NOT NULL CHECK(skill IN ('Listening', 'Reading', 'Writing', 'Speaking')),
                started_at INTEGER NOT NULL,
                finished_at INTEGER NOT NULL,
                duration_seconds INTEGER NOT NULL CHECK(duration_seconds > 0)
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_practice_sessions_user
            ON practice_sessions(user_id, id)
        """)
        conn.commit()


def elapsed(timer, at=None):
    if timer is None:
        return 0
    additional = 0
    if timer["running_since"] is not None:
        at = now_seconds() if at is None else at
        additional = max(0, at - timer["running_since"])
    return timer["elapsed_seconds"] + additional


def format_duration(seconds):
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def format_utc(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def get_active(user_id):
    with closing(connect()) as conn:
        return conn.execute("""
            SELECT * FROM active_timers WHERE user_id = ?
        """, (user_id,)).fetchone()


def start_timer(user_id, skill):
    if skill not in SKILLS:
        raise ValueError("Choose a valid IELTS skill.")
    with closing(connect()) as conn:
        now = now_seconds()
        cursor = conn.execute("""
            INSERT INTO active_timers (user_id, skill, started_at, running_since)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO NOTHING
        """, (user_id, skill, now, now))
        conn.commit()
        return cursor.rowcount > 0


def pause_timer(user_id, timer_id):
    with closing(connect()) as conn:
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.execute("""
            UPDATE active_timers
            SET elapsed_seconds = elapsed_seconds + MAX(0, ? - running_since),
                running_since = NULL
            WHERE user_id = ? AND id = ? AND running_since IS NOT NULL
        """, (now_seconds(), user_id, timer_id))
        conn.commit()
        return cursor.rowcount > 0


def resume_timer(user_id, timer_id):
    with closing(connect()) as conn:
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.execute("""
            UPDATE active_timers SET running_since = ?
            WHERE user_id = ? AND id = ? AND running_since IS NULL
        """, (now_seconds(), user_id, timer_id))
        conn.commit()
        return cursor.rowcount > 0


def finish_timer(user_id, timer_id):
    """Atomically save a positive-duration session and remove its active timer."""
    with closing(connect()) as conn:
        conn.execute("BEGIN IMMEDIATE")
        timer = conn.execute("""
            SELECT * FROM active_timers WHERE user_id = ? AND id = ?
        """, (user_id, timer_id)).fetchone()
        if timer is None:
            return None

        now = now_seconds()
        duration = elapsed(timer, now)
        if duration <= 0:
            return 0

        cursor = conn.execute("""
            INSERT INTO practice_sessions
            (user_id, skill, started_at, finished_at, duration_seconds)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, timer["skill"], timer["started_at"],
              max(now, timer["started_at"]), duration))
        conn.execute("""
            DELETE FROM active_timers WHERE user_id = ? AND id = ?
        """, (user_id, timer_id))
        conn.commit()
        return cursor.lastrowid


def cancel_timer(user_id, timer_id):
    with closing(connect()) as conn:
        cursor = conn.execute("""
            DELETE FROM active_timers WHERE user_id = ? AND id = ?
        """, (user_id, timer_id))
        conn.commit()
        return cursor.rowcount > 0


def get_history(user_id, limit=20, offset=0):
    with closing(connect()) as conn:
        return conn.execute("""
            SELECT * FROM practice_sessions
            WHERE user_id = ? ORDER BY id DESC LIMIT ? OFFSET ?
        """, (user_id, limit, offset)).fetchall()


def get_statistics(user_id):
    with closing(connect()) as conn:
        rows = conn.execute("""
            SELECT skill, SUM(duration_seconds) AS seconds, COUNT(*) AS sessions
            FROM practice_sessions WHERE user_id = ? GROUP BY skill
        """, (user_id,)).fetchall()
    by_skill = {skill: 0 for skill in SKILLS}
    by_skill.update({row["skill"]: row["seconds"] for row in rows})
    return {
        "count": sum(row["sessions"] for row in rows),
        "total_seconds": sum(by_skill.values()),
        "by_skill": by_skill,
    }


def delete_session(user_id, session_id):
    with closing(connect()) as conn:
        cursor = conn.execute("""
            DELETE FROM practice_sessions WHERE user_id = ? AND id = ?
        """, (user_id, session_id))
        conn.commit()
        return cursor.rowcount > 0


def show_timer(error=None, status=200):
    user_id = current_user_id()
    timer = get_active(user_id)
    seconds = elapsed(timer)
    return render_template(
        "timer.html", timer=timer, seconds=seconds, skills=SKILLS,
        stats=get_statistics(user_id), history=get_history(user_id),
        format_duration=format_duration, format_utc=format_utc, error=error
    ), status


@timer_bp.route("/timer")
def timer_page():
    return show_timer()


@timer_bp.route("/timer/start", methods=["POST"])
def start():
    try:
        started = start_timer(current_user_id(), request.form.get("skill", ""))
    except ValueError as exc:
        return show_timer(str(exc), 400)
    if not started:
        return show_timer("A timer is already active. Finish or cancel it first.", 409)
    return redirect(url_for("timer.timer_page"))


@timer_bp.route("/timer/<int:timer_id>/pause", methods=["POST"])
def pause(timer_id):
    if not pause_timer(current_user_id(), timer_id):
        abort(404)
    return redirect(url_for("timer.timer_page"))


@timer_bp.route("/timer/<int:timer_id>/resume", methods=["POST"])
def resume(timer_id):
    if not resume_timer(current_user_id(), timer_id):
        abort(404)
    return redirect(url_for("timer.timer_page"))


@timer_bp.route("/timer/<int:timer_id>/finish", methods=["POST"])
def finish(timer_id):
    session_id = finish_timer(current_user_id(), timer_id)
    if session_id is None:
        abort(404)
    if session_id == 0:
        return show_timer("The timer has not recorded any time yet.", 400)
    return redirect(url_for("timer.timer_page"))


@timer_bp.route("/timer/<int:timer_id>/cancel", methods=["POST"])
def cancel(timer_id):
    if not cancel_timer(current_user_id(), timer_id):
        abort(404)
    return redirect(url_for("timer.timer_page"))


@timer_bp.route("/timer/sessions/<int:session_id>/delete", methods=["POST"])
def remove_session(session_id):
    if not delete_session(current_user_id(), session_id):
        abort(404)
    return redirect(url_for("timer.timer_page"))
