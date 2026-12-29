# utils/config.py
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _resolve_path(env_key: str, default_rel: str) -> str:
    raw = os.getenv(env_key, "").strip() or default_rel
    if os.path.isabs(raw):
        return raw
    return os.path.normpath(os.path.join(BASE_DIR, raw))


def get_data_dir() -> str:
    return _resolve_path("DATA_DIR", "data")


def get_upload_dir() -> str:
    return _resolve_path("UPLOAD_DIR", os.path.join("static", "images", "tenant"))


def get_raw_tenant_path() -> str:
    return os.path.join(get_data_dir(), "processed_tenant_data.csv")


def get_preprocessed_tenant_path() -> str:
    return os.path.join(get_data_dir(), "tenant_preprocessed.csv")


def get_snapshot_tenant_path() -> str:
    return os.path.join(get_data_dir(), "processed_tenant_last.csv")


def get_users_path() -> str:
    return os.path.join(get_data_dir(), "users.csv")


def get_search_logs_path() -> str:
    return os.path.join(get_data_dir(), "search_logs.csv")


def validate_required_secrets() -> tuple[str, str]:
    """Validasi fail-fast secret key saat startup aplikasi."""
    flask_secret = (os.getenv("FLASK_SECRET_KEY") or "").strip()
    jwt_secret = (os.getenv("JWT_SECRET_KEY") or "").strip()

    errors = []
    if not flask_secret or len(flask_secret) < 32:
        errors.append("FLASK_SECRET_KEY wajib diisi minimal 32 karakter di file .env")
    if not jwt_secret or len(jwt_secret) < 32:
        errors.append("JWT_SECRET_KEY wajib diisi minimal 32 karakter di file .env")

    if errors:
        raise RuntimeError(
            "Konfigurasi secret key tidak valid:\n- "
            + "\n- ".join(errors)
            + "\nJalankan `python services/keysecrets.py` untuk membuat key baru."
        )

    return flask_secret, jwt_secret
