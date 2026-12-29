# controllers/authController.py
from datetime import datetime, timezone
import os

import bcrypt
import pandas as pd
from flask import jsonify, request, session

from controllers.userController import USER_COLUMNS, USER_IO_LOCK
from services.preprocessing import atomic_write_csv
from utils.config import get_users_path
from utils.jwt_utils import generate_token
from utils.validators import USERNAME_REGEX


def _read_users_df():
    user_path = get_users_path()
    if not os.path.exists(user_path):
        return pd.DataFrame(columns=USER_COLUMNS)
    return pd.read_csv(user_path)


# === REGISTER ADMIN ===
def register():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "") or "").strip()
    password = str(data.get("password", "") or "").strip()

    if not username or not password:
        return jsonify({"error": "Username dan password wajib diisi"}), 400

    if not USERNAME_REGEX.match(username):
        return (
            jsonify(
                {
                    "error": "Format username tidak valid (3-120 karakter: huruf, angka, @, ., _, -)."
                }
            ),
            400,
        )

    if len(password) < 8:
        return jsonify({"error": "Password minimal 8 karakter"}), 400

    user_path = get_users_path()
    with USER_IO_LOCK:
        df = _read_users_df()
        existing_lower = {
            str(u).strip().lower() for u in df.get("username", pd.Series(dtype=str)).dropna()
        }
        if username.lower() in existing_lower:
            return jsonify({"error": "Username sudah terdaftar"}), 400

        hashed_pw = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode(
            "utf-8"
        )
        next_id = int(df["id"].max()) + 1 if not df.empty else 1
        new_user = {
            "id": next_id,
            "username": username,
            "password": hashed_pw,
            "status_approval": 0,
            "role": "admin",
        }
        df = pd.concat([df, pd.DataFrame([new_user])], ignore_index=True)
        atomic_write_csv(df, user_path)

    return (
        jsonify(
            {
                "success": f"User {username} berhasil registrasi. Menunggu approval superadmin."
            }
        ),
        201,
    )


# === LOGIN ADMIN / SUPERADMIN ===
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "") or "").strip()
    password = str(data.get("password", "") or "").strip()

    if not username or not password:
        return jsonify({"error": "Username dan password wajib diisi"}), 400

    if not USERNAME_REGEX.match(username):
        return jsonify({"error": "Username atau password salah"}), 401

    user_path = get_users_path()
    if not os.path.exists(user_path):
        return jsonify({"error": "Username atau password salah"}), 401

    with USER_IO_LOCK:
        df = pd.read_csv(user_path)

    user_matches = df[df["username"].astype(str) == username]
    if user_matches.empty:
        return jsonify({"error": "Username atau password salah"}), 401

    user = user_matches.iloc[0]

    # Cek password terlebih dahulu sebelum status approval untuk mencegah user enumeration
    if not bcrypt.checkpw(
        password.encode("utf-8"), str(user["password"]).encode("utf-8")
    ):
        return jsonify({"error": "Username atau password salah"}), 401

    if int(user["status_approval"]) == 0:
        return jsonify({"error": "Akun belum di-approve superadmin"}), 403

    user_id = int(user["id"])
    role = str(user["role"])

    token = generate_token(user_id, role, expires_hours=1)

    session.permanent = True
    session["token"] = token
    session["user_id"] = user_id
    session["role"] = role
    session["login_time"] = datetime.now(timezone.utc).isoformat()

    return jsonify({"token": token, "role": role}), 200


# === APPROVAL SUPERADMIN ===
def approve_user(user_id):
    user_path = get_users_path()
    with USER_IO_LOCK:
        df = _read_users_df()
        if df.empty or int(user_id) not in df["id"].astype(int).values:
            return jsonify({"error": "User tidak ditemukan"}), 404

        df.loc[df["id"].astype(int) == int(user_id), "status_approval"] = 1
        atomic_write_csv(df, user_path)

    return jsonify({"success": f"User dengan ID {int(user_id)} berhasil di-approve."}), 200


# === LOGOUT (clear session) ===
def logout_user():
    session.clear()
    return jsonify({"success": "Logout berhasil"}), 200
