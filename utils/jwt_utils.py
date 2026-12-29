# utils/jwt_utils.py
from datetime import datetime, timedelta, timezone
import os

from dotenv import load_dotenv
import jwt
from jwt import ExpiredSignatureError, InvalidTokenError

load_dotenv()

ALGORITHM = "HS256"


def _get_jwt_secret() -> str:
    secret = (os.getenv("JWT_SECRET_KEY") or "").strip()
    if not secret:
        raise RuntimeError("JWT_SECRET_KEY belum dikonfigurasi.")
    return secret


def generate_token(user_id: int, role: str, expires_hours: int = 1) -> str:
    """Generate JWT dengan masa berlaku tertentu (default: 1 jam) menggunakan UTC timezone-aware."""
    now_utc = datetime.now(timezone.utc)
    payload = {
        "user_id": int(user_id),
        "role": role,
        "exp": now_utc + timedelta(hours=expires_hours),
        "iat": now_utc,
    }
    token = jwt.encode(payload, _get_jwt_secret(), algorithm=ALGORITHM)
    return token if isinstance(token, str) else token.decode("utf-8")


def decode_token(token: str):
    """Decode dan validasi token tanpa membocorkan detail exception internal."""
    try:
        return jwt.decode(token, _get_jwt_secret(), algorithms=[ALGORITHM])
    except ExpiredSignatureError:
        return {"error": "Token expired"}
    except InvalidTokenError:
        return {"error": "Token invalid"}
    except Exception:
        return {"error": "Token invalid"}
