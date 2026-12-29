from functools import wraps
from flask import jsonify, redirect, render_template, request, session, url_for
from utils.jwt_utils import decode_token


def _is_api_request() -> bool:
    accept = request.headers.get("Accept", "")
    return (
        request.path.startswith("/api/")
        or request.is_json
        or "application/json" in accept
        or request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.method in ("DELETE", "PUT")
    )


def token_required(f):
    """
    Middleware untuk memastikan user sudah login.
    Membaca token dari header Authorization ATAU session cookie Flask (same-origin).
    """

    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization")

        if auth_header:
            parts = auth_header.split()
            if len(parts) == 2 and parts[0].lower() == "bearer":
                token = parts[1]
            else:
                token = auth_header.strip()
        else:
            token = session.get("token")

        if not token:
            if _is_api_request():
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("routes.login_page"))

        data = decode_token(token)
        if "error" in data:
            session.clear()
            if _is_api_request():
                return jsonify(data), 401
            return redirect(url_for("routes.login_page"))

        request.user = data
        return f(*args, **kwargs)

    return decorated


def role_required(required_role):
    """
    Middleware untuk validasi role user (string atau list).
    Mengembalikan JSON 403 untuk request API/AJAX dan halaman 403.html untuk rute browser HTML.
    """

    def wrapper(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            user = getattr(request, "user", None)
            if not user:
                if _is_api_request():
                    return jsonify({"error": "Authentication required"}), 401
                return redirect(url_for("routes.login_page"))

            user_role = str(user.get("role", "")).lower()

            if isinstance(required_role, list):
                allowed_roles = [r.lower() for r in required_role]
                authorized = user_role in allowed_roles
                msg = f"Forbidden: role {required_role} required"
            else:
                authorized = user_role == str(required_role).lower()
                msg = f"Forbidden: role '{required_role}' required"

            if not authorized:
                if _is_api_request():
                    return jsonify({"error": msg}), 403
                return render_template("pages/403.html", message=msg), 403

            return f(*args, **kwargs)

        return decorated

    return wrapper
