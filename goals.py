from datetime import date

from flask import (
    Blueprint, render_template, request,
    redirect, url_for
)

import database
import learning_data
from auth import current_user_id


goals_bp = Blueprint("goals", __name__)

SKILLS = ["Listening", "Reading", "Writing", "Speaking"]


def validate_band(value):

    band = float(value)

    if not 1 <= band <= 9 or band * 2 % 1 != 0:
        raise ValueError

    return band


@goals_bp.route("/goals", methods=["GET", "POST"])
def goals_page():

    saved = learning_data.get_goals(current_user_id())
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
            learning_data.save_goals(
                current_user_id(), target, exam_date, *skill_targets
            )

            return redirect(url_for("goals.goals_page"))

    results = database.get_results(current_user_id())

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