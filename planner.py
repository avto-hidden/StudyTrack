import sqlite3
from datetime import date
from contextlib import closing

from flask import (
    Blueprint, render_template, request,
    redirect, url_for, abort
)

import database


planner_bp = Blueprint("planner", __name__)

SKILLS = ["Listening", "Reading", "Writing", "Speaking"]


@planner_bp.before_request
def init_planner():
    with closing(sqlite3.connect(database.DB_PATH)) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                skill TEXT NOT NULL,
                due_date TEXT NOT NULL,
                duration INTEGER NOT NULL CHECK(duration BETWEEN 5 AND 180),
                completed INTEGER DEFAULT 0 NOT NULL
                    CHECK(completed IN (0, 1))
            )
        """)

        conn.commit()


def get_tasks():
    with closing(sqlite3.connect(database.DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row

        return conn.execute("""
            SELECT * FROM tasks
            ORDER BY completed ASC, due_date ASC, id DESC
        """).fetchall()


def create_task(title, skill, due_date, duration):
    with closing(sqlite3.connect(database.DB_PATH)) as conn:
        conn.execute("""
            INSERT INTO tasks
            (title, skill, due_date, duration)
            VALUES (?, ?, ?, ?)
        """, (title, skill, due_date, duration))

        conn.commit()


@planner_bp.route("/planner", methods=["GET", "POST"])
def study_plan():

    error = None

    values = {
        "title": "",
        "skill": "Listening",
        "due_date": date.today().isoformat(),
        "duration": "30"
    }

    if request.method == "POST":

        values = {
            key: request.form.get(key, "").strip()
            for key in values
        }

        try:
            title = values["title"]
            skill = values["skill"]
            duration = int(values["duration"])
            due_date = date.fromisoformat(
                values["due_date"]
            ).isoformat()

            if (
                not title
                or len(title) > 120
                or skill not in SKILLS
                or not 5 <= duration <= 180
            ):
                raise ValueError

        except ValueError:
            error = "Please enter valid task information."

        else:
            create_task(title, skill, due_date, duration)

            return redirect(
                url_for("planner.study_plan")
            )

    tasks = get_tasks()

    total = len(tasks)
    completed = sum(task["completed"] for task in tasks)

    progress = round(completed / total * 100) if total else 0

    planned_minutes = sum(
        task["duration"]
        for task in tasks
        if not task["completed"]
    )

    return render_template(
        "planner.html",
        skills=SKILLS,
        tasks=tasks,
        values=values,
        total=total,
        completed=completed,
        progress=progress,
        planned_minutes=planned_minutes,
        error=error
    ), 400 if error else 200


@planner_bp.route(
    "/planner/<int:task_id>/toggle",
    methods=["POST"]
)
def toggle_task(task_id):

    with closing(sqlite3.connect(database.DB_PATH)) as conn:

        cursor = conn.execute("""
            UPDATE tasks
            SET completed = 1 - completed
            WHERE id = ?
        """, (task_id,))

        conn.commit()

        if cursor.rowcount == 0:
            abort(404)

    return redirect(url_for("planner.study_plan"))


@planner_bp.route(
    "/planner/<int:task_id>/delete",
    methods=["POST"]
)
def remove_task(task_id):

    with closing(sqlite3.connect(database.DB_PATH)) as conn:

        cursor = conn.execute("""
            DELETE FROM tasks WHERE id = ?
        """, (task_id,))

        conn.commit()

        if cursor.rowcount == 0:
            abort(404)

    return redirect(url_for("planner.study_plan"))