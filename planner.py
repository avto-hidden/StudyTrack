from datetime import date

from flask import (
    Blueprint, render_template, request,
    redirect, url_for, abort
)

import learning_data
from auth import current_user_id


planner_bp = Blueprint("planner", __name__)

SKILLS = ["Listening", "Reading", "Writing", "Speaking"]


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
            learning_data.create_task(
                current_user_id(), title, skill, due_date, duration
            )

            return redirect(
                url_for("planner.study_plan")
            )

    tasks = learning_data.get_tasks(current_user_id())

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
    if not learning_data.toggle_task(current_user_id(), task_id):
        abort(404)

    return redirect(url_for("planner.study_plan"))


@planner_bp.route(
    "/planner/<int:task_id>/delete",
    methods=["POST"]
)
def remove_task(task_id):
    if not learning_data.delete_task(current_user_id(), task_id):
        abort(404)

    return redirect(url_for("planner.study_plan"))
