"""Environment-based configuration for local and hosted StudyTrack."""

import ipaddress
import os
import re
import secrets
from datetime import timedelta
from pathlib import Path

from flask import abort, current_app, jsonify, request


MAX_BODY_BYTES = 64 * 1024


def production_mode(environ=None):
    env = os.environ if environ is None else environ
    mode = env.get("STUDYTRACK_ENV", "development")
    if mode not in {"development", "production"}:
        raise RuntimeError("STUDYTRACK_ENV must be development or production.")
    return mode == "production"


def database_path(environ=None):
    env = os.environ if environ is None else environ
    production = production_mode(env)
    configured = env.get("STUDYTRACK_DB_PATH")
    if not configured:
        if production:
            raise RuntimeError("Set STUDYTRACK_DB_PATH to your persistent SQLite file.")
        return Path(__file__).resolve().parent / "studytrack.db"

    path = Path(configured).expanduser()
    if not path.is_absolute():
        raise RuntimeError("STUDYTRACK_DB_PATH must be an absolute file path.")
    if not path.parent.is_dir() or path.is_dir():
        raise RuntimeError("The database directory must exist and the path must be a file.")
    return path


def trusted_hosts(environ):
    hosts = [part.strip().lower() for part in environ.get("STUDYTRACK_TRUSTED_HOSTS", "").split(",")
             if part.strip()]
    # Exact DNS names/IPv4 addresses only, no wildcard or URL.
    if not hosts or any(
        len(host) > 253 or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in host.split(".")
        )
        for host in hosts
    ):
        raise RuntimeError("Set STUDYTRACK_TRUSTED_HOSTS to exact host names, separated by commas.")
    return hosts


def configure_app(app, environ=None):
    env = os.environ if environ is None else environ
    production = production_mode(env)
    secret = env.get("STUDYTRACK_SECRET_KEY")
    if production and (not secret or len(secret) < 32):
        raise RuntimeError("Set a randomly generated STUDYTRACK_SECRET_KEY (at least 32 characters).")

    app.config.update(
        STUDYTRACK_PRODUCTION=production,
        AUTH_THROTTLE_ENABLED=production,
        SECRET_KEY=secret or secrets.token_hex(32),
        DEBUG=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=production,
        MAX_CONTENT_LENGTH=MAX_BODY_BYTES,
        TRUSTED_HOSTS=trusted_hosts(env) if production else None,
    )
    if production:
        app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=12)

    app.before_request(require_https)
    app.after_request(security_headers)


def require_https():
    # The health probe may use the private HTTP listener. User pages cannot.
    if (current_app.config["STUDYTRACK_PRODUCTION"] and not request.is_secure
            and request.endpoint != "healthz"):
        abort(400, description="HTTPS is required in production.")


def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "connect-src 'self'; object-src 'none'; base-uri 'self'; "
        "frame-ancestors 'none'; form-action 'self'"
    )
    if current_app.config["STUDYTRACK_PRODUCTION"] and request.is_secure:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


def waitress_settings(environ=None):
    env = os.environ if environ is None else environ
    production = production_mode(env)
    try:
        port = int(env.get("PORT", "8000"))
    except ValueError as exc:
        raise RuntimeError("PORT must be an integer.") from exc
    if not 1 <= port <= 65535:
        raise RuntimeError("PORT must be between 1 and 65535.")

    host = env.get("STUDYTRACK_BIND_HOST", "127.0.0.1")
    if host not in {"127.0.0.1", "0.0.0.0"} or (not production and host != "127.0.0.1"):
        raise RuntimeError("Use localhost for development; public binding requires production mode.")

    settings = {
        "host": host, "port": port, "threads": 4,
        "max_request_body_size": MAX_BODY_BYTES,
        "expose_tracebacks": False,
    }
    proxy = env.get("STUDYTRACK_TRUSTED_PROXY")
    if proxy:
        if not production:
            raise RuntimeError("Configure a trusted proxy only for production.")
        try:
            proxy = str(ipaddress.ip_address(proxy))
        except ValueError as exc:
            raise RuntimeError("STUDYTRACK_TRUSTED_PROXY must be a single exact proxy IP.") from exc
        settings.update(
            trusted_proxy=proxy,
            clear_untrusted_proxy_headers=True,
            trusted_proxy_count=1,
            trusted_proxy_headers={"x-forwarded-for", "x-forwarded-proto"},
        )
    return settings


def health_response():
    import database

    if database.is_ready():
        return jsonify(status="ok")
    return jsonify(status="unavailable"), 503
