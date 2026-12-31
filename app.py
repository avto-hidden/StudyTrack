from flask import Flask, render_template, request, redirect, url_for
from math import floor
from database import init_db, save_result, get_results

app = Flask(__name__)

SKILLS = ["Listening", "Reading", "Writing", "Speaking"]

init_db()


@app.route("/", methods=["GET", "POST"])
def home():
    error = None

    if request.method == "POST":
        try:
            scores = [float(request.form[skill]) for skill in SKILLS]

            if any(not 0 <= s <= 9 or s * 2 % 1 != 0 for s in scores):
                raise ValueError

            average = sum(scores) / 4
            overall = floor(average * 2 + 0.5) / 2

            save_result(scores, overall)
            return redirect(url_for("home"))

        except (ValueError, KeyError):
            error = "Enter valid scores from 0 to 9."

    return render_template(
        "index.html",
        skills=SKILLS,
        results=get_results(),
        error=error
    )


if __name__ == "__main__":
    app.run(debug=True)