import sqlite3
from datetime import date
from contextlib import closing

from flask import (
    Blueprint, render_template, request,
    redirect, url_for
)

import database


goals_bp = Blueprint("goals", __name__)

SKILLS = ["Listening", "Reading", "Writing", "Speaking"]


@goals_bp.before_request
def init_goals():

    with closing(sqlite3.connect(database.DB_PATH)) as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS goal_details (
                id INTEGER PRIMARY KEY CHECK(id = 1),
                exam_date TEXT NOT NULL,
                listening REAL NOT NULL,
                reading REAL NOT NULL,
                writing REAL NOT NULL,
                speaking REAL NOT NULL
            )
        """)

        conn.execute("""
            INSERT OR IGNORE INTO goal_details
            (id, exam_date, listening, reading, writing, speaking)
            SELECT 1, '', target, target, target, target
            FROM settings WHERE id = 1
        """)

        conn.commit()


def get_goals():

    with closing(sqlite3.connect(database.DB_PATH)) as conn:

        conn.row_factory = sqlite3.Row

        result = conn.execute("""
            SELECT
                settings.target,
                goal_details.exam_date,
                goal_details.listening,
                goal_details.reading,
                goal_details.writing,
                goal_details.speaking
            FROM settings
            JOIN goal_details
                ON settings.id = goal_details.id
            WHERE settings.id = 1
        """).fetchone()

        return dict(result)


def save_goals(target, exam_date, skill_targets):

    with closing(sqlite3.connect(database.DB_PATH)) as conn:

        conn.execute("""
            UPDATE settings
            SET target = ?
            WHERE id = 1
        """, (target,))

        conn.execute("""
            UPDATE goal_details
            SET exam_date = ?,
                listening = ?,
                reading = ?,
                writing = ?,
                speaking = ?
            WHERE id = 1
        """, (exam_date, *skill_targets))

        conn.commit()


def validate_band(value):

    band = float(value)

    if not 1 <= band <= 9 or band * 2 % 1 != 0:
        raise ValueError

    return band


@goals_bp.route("/goals", methods=["GET", "POST"])
def goals_page():

    saved = get_goals()
    values = saved.copy()
    error = None

    if request.method == "POST":

        values = {
            key: request.form.get(key, "").strip()
            for key in saved
        }

        try:
            target = validate_band(values["target"])

            skill_targets = [
                validate_band(values[skill.lower()])
                for skill in SKILLS
            ]

            exam_date = values["exam_date"]

            if exam_date:
                exam_date = date.fromisoformat(exam_date).isoformat()

        except ValueError:
            error = "Please enter valid targets and exam date."

        else:
            save_goals(target, exam_date, skill_targets)

            return redirect(url_for("goals.goals_page"))

    results = database.get_results()

    latest = results[0] if results else None

    skill_progress = []

    for skill in SKILLS:

        target = saved[skill.lower()]

        current = (
            latest[skill.lower()]
            if latest is not None else None
        )

        progress = (
            round(min(current / target, 1) * 100)
            if current is not None else 0
        )

        remaining = (
            max(0, target - current)
            if current is not None else None
        )

        skill_progress.append({
            "skill": skill,
            "current": current,
            "target": target,
            "progress": progress,
            "remaining": remaining
        })

    days_until_exam = None

    if saved["exam_date"]:
        exam_day = date.fromisoformat(saved["exam_date"])
        days_until_exam = (exam_day - date.today()).days

    return render_template(
        "goals.html",
        skills=SKILLS,
        saved=saved,
        values=values,
        latest=latest,
        skill_progress=skill_progress,
        days_until_exam=days_until_exam,
        error=error
    ), 400 if error else 200