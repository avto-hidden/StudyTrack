"""Versioned, session-authenticated JSON endpoints for StudyTrack."""

from flask import (
    Blueprint, abort, current_app, g, jsonify, render_template, request, url_for
)
from werkzeug.exceptions import HTTPException

import database
import learning_data
import practice_timer
import vocabulary
from analytics import analyze_results
from auth import current_user_id, get_csrf_token, is_api_request
from scoring import calculate_overall


api_bp = Blueprint("api", __name__, url_prefix="/api/v1")
api_docs_bp = Blueprint("api_docs", __name__)

SCORE_KEYS = ("listening", "reading", "writing", "speaking")
RESULT_FIELDS = ("id", "date", *SCORE_KEYS, "overall")


def init_api(app):
    app.register_blueprint(api_bp)
    app.register_blueprint(api_docs_bp)
    app.register_error_handler(HTTPException, http_error)
    # This application accepts small forms and JSON bodies, not file uploads.
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024


def http_error(error):
    if not is_api_request():
        return error
    # Preserve headers such as Allow on 405 responses.
    response = error.get_response()
    response.set_data(current_app.json.dumps({
        "error": {"code": error.code, "message": error.description}
    }))
    response.content_type = "application/json"
    return response


def serialize(row, fields, bool_fields=()):
    return {
        key: bool(row[key]) if key in bool_fields else row[key]
        for key in fields
    }


def pagination():
    try:
        limit = int(request.args.get("limit", "50"))
        offset = int(request.args.get("offset", "0"))
    except ValueError:
        abort(400, description="limit and offset must be integers.")
    if not 1 <= limit <= 100 or not 0 <= offset <= 1_000_000:
        abort(400, description="limit must be 1–100 and offset must be 0–1000000.")
    return limit, offset


def collection(rows, fields, bool_fields=()):
    limit, offset = pagination()
    return jsonify(
        items=[serialize(row, fields, bool_fields) for row in rows[offset:offset + limit]],
        total=len(rows), limit=limit, offset=offset
    )


def read_json_scores():
    if not request.is_json:
        abort(415, description="Send Content-Type: application/json.")
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or set(payload) != set(SCORE_KEYS):
        abort(400, description="Provide listening, reading, writing and speaking only.")
    scores = [payload[key] for key in SCORE_KEYS]
    if any(type(score) not in (int, float) for score in scores):
        abort(400, description="All four scores must be JSON numbers.")
    try:
        overall = calculate_overall(scores)
    except ValueError as exc:
        abort(400, description=str(exc))
    return scores, overall


@api_bp.route("")
@api_bp.route("/")
def index():
    return jsonify(version="1", endpoints={
        "session": url_for("api.session_info"),
        "results": url_for("api.results"),
        "analytics": url_for("api.analytics"),
        "goals": url_for("api.goals"),
        "tasks": url_for("api.tasks"),
        "vocabulary": url_for("api.words"),
        "study_sessions": url_for("api.study_sessions"),
        "documentation": url_for("api_docs.documentation"),
    })


@api_bp.route("/session")
def session_info():
    return jsonify(user=g.user, csrf_token=get_csrf_token())


@api_bp.route("/results", methods=["GET", "POST"])
def results():
    user_id = current_user_id()
    if request.method in ("GET", "HEAD"):
        return collection(database.get_results(user_id), RESULT_FIELDS)

    scores, overall = read_json_scores()
    result_id = database.save_result(scores, overall, user_id=user_id)
    result = database.get_result(result_id, user_id)
    if result is None:
        abort(404)
    response = jsonify(result=serialize(result, RESULT_FIELDS))
    response.status_code = 201
    response.headers["Location"] = url_for("api.result_detail", result_id=result_id)
    return response


@api_bp.route("/results/<int:result_id>", methods=["GET", "PUT", "DELETE"])
def result_detail(result_id):
    user_id = current_user_id()
    if request.method == "DELETE":
        if not database.delete_result(result_id, user_id):
            abort(404)
        return "", 204

    if request.method == "PUT":
        scores, overall = read_json_scores()
        if not database.update_result(result_id, scores, overall, user_id):
            abort(404)

    result = database.get_result(result_id, user_id)
    if result is None:
        abort(404)
    return jsonify(result=serialize(result, RESULT_FIELDS))


@api_bp.route("/analytics")
def analytics():
    return jsonify(analytics=analyze_results(database.get_results(current_user_id())))


@api_bp.route("/goals")
def goals():
    return jsonify(goals=learning_data.get_goals(current_user_id()))


@api_bp.route("/tasks")
def tasks():
    return collection(
        learning_data.get_tasks(current_user_id()),
        ("id", "title", "skill", "due_date", "duration", "completed"),
        ("completed",)
    )


@api_bp.route("/vocabulary")
def words():
    vocabulary.init_vocabulary()
    return collection(
        vocabulary.get_words(current_user_id()),
        ("id", "word", "translation", "example", "learned", "created_at"),
        ("learned",)
    )


@api_bp.route("/study-sessions")
def study_sessions():
    practice_timer.init_timer()
    user_id = current_user_id()
    limit, offset = pagination()
    stats = practice_timer.get_statistics(user_id)
    history = practice_timer.get_history(user_id, limit=limit, offset=offset)
    fields = ("id", "skill", "started_at", "finished_at", "duration_seconds")
    return jsonify(
        items=[serialize(row, fields) for row in history],
        total=stats["count"], limit=limit, offset=offset,
        statistics=stats
    )


@api_docs_bp.route("/api-docs")
def documentation():
    return render_template("api_docs.html")
