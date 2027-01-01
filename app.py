from flask import (
    Flask, render_template, request,
    redirect, url_for, abort
)
from deployment import configure_app, health_response
from scoring import calculate_overall
from analytics import analyze_results

from planner import planner_bp
from goals import goals_bp

from exports import exports_bp

from settings import settings_bp
from vocabulary import vocabulary_bp
from flashcards import flashcards_bp
from practice_timer import timer_bp
from api import init_api

from auth import init_auth, current_user_id
from accounts import init_accounts
from learning_data import init_learning_data

from database import (
    init_db,
    save_result,
    get_results,
    get_target,
    save_target,
    delete_result,
    get_result,
    update_result
)

app = Flask(__name__)
configure_app(app)

init_auth(app)

app.register_blueprint(planner_bp)
app.register_blueprint(goals_bp)
app.register_blueprint(exports_bp)
app.register_blueprint(settings_bp)
app.register_blueprint(vocabulary_bp)
app.register_blueprint(flashcards_bp)
app.register_blueprint(timer_bp)
init_api(app)
SKILLS = ["Listening", "Reading", "Writing", "Speaking"]

init_db()
init_accounts()
init_learning_data()

app.add_url_rule("/healthz", endpoint="healthz", view_func=health_response)


def read_scores(form):
    scores = [float(form[skill]) for skill in SKILLS]

    return scores, calculate_overall(scores)


def dashboard(error=None, target_error=None):
    results = get_results(current_user_id())
    target = get_target(current_user_id())

    remaining = None

    if results:
        remaining = max(0, target - results[0]["overall"])

    recent = results[:10][::-1]

    chart_data = {
        "labels": [
            f"Test {result['id']}"
            for result in recent
        ]
    }

    for skill in [
        "listening", "reading", "writing",
        "speaking", "overall"
    ]:
        chart_data[skill] = [
            result[skill]
            for result in recent
        ]

    return render_template(
        "index.html",
        skills=SKILLS,
        results=results,
        target=target,
        remaining=remaining,
        target_error=target_error,
        error=error,
        chart_data=chart_data
    )


@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        try:
            scores, overall = read_scores(request.form)
            save_result(scores, overall, user_id=current_user_id())
            return redirect(url_for("home"))

        except (ValueError, KeyError):
            return dashboard(
                error="Enter valid scores from 0 to 9."
            )

    return dashboard()


@app.route("/results", methods=["GET", "POST"])
def results_page():
    error = None

    if request.method == "POST":
        try:
            scores, overall = read_scores(request.form)
            save_result(scores, overall, user_id=current_user_id())

            return redirect(url_for("results_page"))

        except (ValueError, KeyError):
            error = "Enter valid scores from 0 to 9."

    return render_template(
        "results.html",
        skills=SKILLS,
        results=get_results(current_user_id()),
        error=error
    )


@app.route("/analytics")
def analytics_page():
    return render_template(
        "analytics_page.html",
        analytics=analyze_results(get_results(current_user_id()))
    )


@app.route("/target", methods=["POST"])
def update_target():
    try:
        target = float(request.form["target"])

        if not 1 <= target <= 9 or target * 2 % 1 != 0:
            raise ValueError

        save_target(target, user_id=current_user_id())

    except (ValueError, KeyError):
        return dashboard(
            target_error="Enter a valid target from 1 to 9."
        ), 400

    return redirect(url_for("home"))


@app.route("/results/<int:result_id>/delete", methods=["POST"])
def remove_result(result_id):
    if not delete_result(result_id, user_id=current_user_id()):
        abort(404)

    return redirect(url_for("results_page"))


@app.route("/results/<int:result_id>/edit", methods=["GET", "POST"])
def edit_result(result_id):
    result = get_result(result_id, user_id=current_user_id())

    if result is None:
        abort(404)

    values = {
        skill: result[skill.lower()]
        for skill in SKILLS
    }

    error = None
    status = 200

    if request.method == "POST":
        try:
            scores, overall = read_scores(request.form)

            if not update_result(result_id, scores, overall, user_id=current_user_id()):
                abort(404)

            return redirect(url_for("results_page"))

        except (ValueError, KeyError):
            error = "Enter valid scores from 0 to 9."
            status = 400

            values = {
                skill: request.form.get(skill, values[skill])
                for skill in SKILLS
            }

    return render_template(
        "edit.html",
        result=result,
        skills=SKILLS,
        values=values,
        error=error
    ), status


if __name__ == "__main__":
    if app.config["STUDYTRACK_PRODUCTION"]:
        raise SystemExit("Use python serve.py for production.")
    app.run(host="127.0.0.1", debug=False)