# app.py
import atexit
from datetime import timedelta
import os
import sys

# Hindari warning wmic/loky di Windows sebelum mengimpor scikit-learn / joblib
os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(max(1, (os.cpu_count() or 4) // 2)))

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
from flask import Flask, flash, jsonify, redirect, request
from flask_talisman import Talisman
from flask_wtf.csrf import CSRFError

# === Load environment variables ===
load_dotenv()

from extensions import csrf, limiter
from routes.routes import routes
from services.watcher import start_watcher
from utils.config import validate_required_secrets


def _wants_json_response() -> bool:
    accept = request.headers.get("Accept", "")
    return (
        request.path.startswith("/api/")
        or request.is_json
        or "application/json" in accept
        or request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.path in ("/login", "/register")
        or request.method in ("DELETE", "PUT")
    )


def create_app():
    flask_secret, _ = validate_required_secrets()

    app = Flask(__name__)

    flask_env = os.getenv("FLASK_ENV", "development").strip().lower()
    debug_mode = os.getenv("FLASK_DEBUG", "False").strip().lower() == "true"
    is_prod = flask_env == "production"

    # === Konfigurasi Keamanan Session & Upload ===
    app.secret_key = flask_secret
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # Maks 5 MB
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = is_prod
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=1)

    # === HTTP Security Headers via Flask-Talisman ===
    csp = {
        "default-src": ["'self'"],
        "script-src": [
            "'self'",
            "'unsafe-inline'",
            "https://cdn.jsdelivr.net",
            "https://cdnjs.cloudflare.com",
        ],
        "style-src": [
            "'self'",
            "'unsafe-inline'",
            "https://cdn.jsdelivr.net",
            "https://fonts.googleapis.com",
        ],
        "font-src": [
            "'self'",
            "data:",
            "https://cdn.jsdelivr.net",
            "https://fonts.gstatic.com",
        ],
        "img-src": [
            "'self'",
            "data:",
            "blob:",
        ],
        "connect-src": [
            "'self'",
        ],
        "object-src": ["'none'"],
        "base-uri": ["'self'"],
        "frame-ancestors": ["'self'"],
    }
    Talisman(
        app,
        force_https=is_prod and not debug_mode,
        strict_transport_security=is_prod,
        session_cookie_secure=is_prod,
        session_cookie_http_only=True,
        session_cookie_samesite="Lax",
        content_security_policy=csp,
        referrer_policy="strict-origin-when-cross-origin",
        frame_options="SAMEORIGIN",
    )

    # === Inisialisasi Extensions (Limiter sebelum CSRF agar brute-force diblokir duluan) ===
    limiter.init_app(app)
    csrf.init_app(app)

    # === Error handlers ===
    @app.errorhandler(413)
    def handle_payload_too_large(e):
        msg = "Ukuran file melebihi batas maksimal 5 MB."
        if _wants_json_response():
            return jsonify({"error": msg}), 413
        flash(msg, "danger")
        return redirect(request.referrer or "/dashboardTenant")

    @app.errorhandler(429)
    def handle_rate_limit(e):
        msg = "Terlalu banyak percobaan. Silakan coba lagi dalam 1 menit."
        if _wants_json_response():
            return jsonify({"error": msg}), 429
        return msg, 429

    @app.errorhandler(CSRFError)
    def handle_csrf_error(e):
        msg = f"CSRF token tidak valid: {e.description}"
        if _wants_json_response():
            return jsonify({"error": msg}), 400
        flash("Sesi formulir kedaluwarsa. Silakan ulangi kembali.", "danger")
        return redirect(request.referrer or "/")

    # === Daftarkan blueprint routes ===
    app.register_blueprint(routes)

    # === File watcher opt-in (mencegah konflik reloader Werkzeug & multi-worker) ===
    enable_watcher = os.getenv("ENABLE_FILE_WATCHER", "False").strip().lower() == "true"
    is_reloader_parent = debug_mode and os.environ.get("WERKZEUG_RUN_MAIN") != "true"
    if enable_watcher and not is_reloader_parent:
        observer = start_watcher()
        atexit.register(lambda: observer.stop() or observer.join())

    return app


if __name__ == "__main__":
    debug_mode = os.getenv("FLASK_DEBUG", "False").strip().lower() == "true"
    host = os.getenv("HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = int(os.getenv("PORT", "5000"))

    app = create_app()
    app.run(host=host, port=port, debug=debug_mode)
