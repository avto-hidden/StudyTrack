from flask import Flask, render_template, request, redirect, url_for
from math import floor
from analytics import analyze_results

from database import (
    init_db,
    save_result,
    get_results,
    get_target,
    save_target
)

app = Flask(__name__)

SKILLS = ["Listening", "Reading", "Writing", "Speaking"]

init_db()


def dashboard(error=None, target_error=None):
    results = get_results()
    target = get_target()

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
        "listening",
        "reading",
        "writing",
        "speaking",
        "overall"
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
        analytics=analyze_results(results),
        chart_data=chart_data
    )


@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        try:
            scores = [
                float(request.form[skill])
                for skill in SKILLS
            ]

            if any(
                not 0 <= s <= 9 or s * 2 % 1 != 0
                for s in scores
            ):
                raise ValueError

            average = sum(scores) / 4
            overall = floor(average * 2 + 0.5) / 2

            save_result(scores, overall)

            return redirect(url_for("home"))

        except (ValueError, KeyError):
            return dashboard(
                error="Enter valid scores from 0 to 9."
            )

    return dashboard()


@app.route("/target", methods=["POST"])
def update_target():
    try:
        target = float(request.form["target"])

        if not 1 <= target <= 9 or target * 2 % 1 != 0:
            raise ValueError

        save_target(target)

    except (ValueError, KeyError):
        return dashboard(
            target_error="Enter a valid target from 1 to 9."
        ), 400

    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=True)