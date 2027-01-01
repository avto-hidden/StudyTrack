import hmac
import secrets

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    abort,
    g
)

import accounts
import auth_throttle


auth_bp = Blueprint("auth", __name__)


def init_auth(app):
    app.register_blueprint(auth_bp)
    app.before_request(protect_workspace)
    app.after_request(prevent_caching)
    app.context_processor(workspace_context)


def is_api_request():
    return request.path == "/api/v1" or request.path.startswith("/api/v1/")


def protect_workspace():
    # Unknown URLs keep their normal 404/405 responses.
    if request.endpoint is None or request.endpoint == "static":
        return None

    if request.endpoint in {"auth.login_page", "auth.register_page", "healthz"}:
        return None

    user = get_current_user()
    if user is None:
        session.clear()
        if is_api_request():
            abort(401, description="Sign in to use the StudyTrack API.")
        return redirect(url_for("auth.login_page"))

    g.user = user

    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        require_csrf()


def current_user_id():
    # No anonymous or legacy fallback: protected routes must have a user.
    return g.user["id"]


def workspace_context():
    return {
        "current_user": g.get("user"),
        "form_csrf_token": get_csrf_token
    }


@auth_bp.before_request
def prepare_accounts():
    accounts.init_accounts()


def prevent_caching(response):
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store"
    return response


def get_current_user():
    user_id = session.get("user_id")

    if type(user_id) is not int or user_id <= 0:
        return None

    return accounts.get_user(user_id)


def get_csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)

    return session["csrf_token"]


def require_csrf():
    expected = session.get("csrf_token", "")
    if is_api_request():
        received = request.headers.get("X-CSRF-Token", "")
    else:
        received = request.form.get("csrf_token", "")

    if not expected or not hmac.compare_digest(
        expected.encode(), received.encode()
    ):
        if is_api_request():
            abort(400, description="Missing or invalid X-CSRF-Token.")
        abort(400)


def show_page(mode, status=200, **context):
    return render_template(
        "auth.html",
        mode=mode,
        csrf_token=get_csrf_token(),
        **context
    ), status


def throttled(mode, retry_after, username):
    body, status = show_page(
        mode, 429, username=username,
        error="Too many attempts. Please try again later."
    )
    return body, status, {"Retry-After": str(retry_after)}


@auth_bp.route("/register", methods=["GET", "POST"])
def register_page():

    if get_current_user():
        return redirect(url_for("home"))

    if request.method == "POST":
        require_csrf()

        username = request.form.get("username", "").strip()
        retry_after = auth_throttle.reserve_registration()
        if retry_after:
            return throttled("register", retry_after, username)
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if password != confirm:
            return show_page(
                "register",
                400,
                username=username,
                error="Passwords do not match."
            )

        try:
            accounts.create_user(username, password)

        except ValueError as exc:
            return show_page(
                "register",
                400,
                username=username,
                error=str(exc)
            )

        return redirect(
            url_for("auth.login_page", registered=1)
        )

    return show_page("register")


@auth_bp.route("/login", methods=["GET", "POST"])
def login_page():

    if get_current_user():
        return redirect(url_for("home"))

    if request.method == "POST":
        require_csrf()

        username = request.form.get("username", "").strip()
        retry_after = auth_throttle.reserve_login(username)
        if retry_after:
            return throttled("login", retry_after, username)
        password = request.form.get("password", "")

        user = accounts.authenticate_user(username, password)

        if user is None:
            return show_page(
                "login",
                401,
                username=username,
                error="Invalid username or password."
            )

        auth_throttle.clear_account_attempts(username)
        session.clear()
        session["user_id"] = user["id"]

        return redirect(url_for("home"))

    return show_page(
        "login",
        registered=request.args.get("registered") == "1"
    )


@auth_bp.route("/account")
def account_page():
    return show_page("account", user=g.user)


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()

    return redirect(url_for("auth.login_page"))