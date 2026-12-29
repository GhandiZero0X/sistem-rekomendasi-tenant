# controllers/userController.py
import io
import os
import threading

import bcrypt
import pandas as pd
from flask import Response, send_file

from services.preprocessing import atomic_write_csv
from utils.config import get_users_path
from utils.validators import validate_user_payload

USER_IO_LOCK = threading.RLock()
USER_COLUMNS = ["id", "username", "password", "status_approval", "role"]


def _sanitize_users_df(df: pd.DataFrame) -> pd.DataFrame:
    """Hapus kolom sensitif 'password' sebelum serialisasi atau ekspor."""
    return df.drop(columns=["password"], errors="ignore")


# Get all users (tanpa password)
def get_all_users():
    """Menampilkan semua users tanpa kolom password."""
    user_path = get_users_path()
    if not os.path.exists(user_path):
        return []
    with USER_IO_LOCK:
        df = pd.read_csv(user_path)
    safe_df = _sanitize_users_df(df)
    return safe_df.to_dict(orient="records")


# Get satuan user (tanpa password)
def get_user_by_id(user_id: int):
    """Menampilkan satu user berdasarkan ID tanpa kolom password."""
    user_path = get_users_path()
    if not os.path.exists(user_path):
        return {"error": "Dataset tidak ditemukan."}
    with USER_IO_LOCK:
        df = pd.read_csv(user_path)
    user = df[df["id"].astype(int) == user_id]
    if user.empty:
        return {"error": f"User dengan id {user_id} tidak ditemukan."}
    safe_user = _sanitize_users_df(user)
    return safe_user.to_dict(orient="records")[0]


def add_user(user_data: dict):
    """Tambah satu user (hanya superadmin) dengan validasi ketat & atomic CSV write."""
    user_path = get_users_path()
    with USER_IO_LOCK:
        df = (
            pd.read_csv(user_path)
            if os.path.exists(user_path)
            else pd.DataFrame(columns=USER_COLUMNS)
        )
        existing_usernames = (
            df["username"].dropna().astype(str).tolist() if "username" in df.columns else []
        )

        cleaned, err = validate_user_payload(
            user_data, partial=False, existing_usernames=existing_usernames
        )
        if err:
            return {"error": err}

        next_id = 1 if df.empty else int(df["id"].max()) + 1
        cleaned["id"] = next_id
        cleaned["password"] = bcrypt.hashpw(
            cleaned["password"].encode("utf-8"), bcrypt.gensalt()
        ).decode("utf-8")

        df = pd.concat([df, pd.DataFrame([cleaned])], ignore_index=True)
        atomic_write_csv(df, user_path)

    return {
        "success": f"User baru dengan ID {next_id} berhasil ditambahkan.",
        "id": int(next_id),
    }


def add_batch_users(users_data: list):
    """Tambah banyak user sekaligus (hanya superadmin) dengan validasi ketat."""
    if not users_data or not isinstance(users_data, list):
        return {"error": "Input harus berupa list of user data."}

    user_path = get_users_path()
    with USER_IO_LOCK:
        df = (
            pd.read_csv(user_path)
            if os.path.exists(user_path)
            else pd.DataFrame(columns=USER_COLUMNS)
        )
        existing_usernames = set(
            df["username"].dropna().astype(str).str.lower().tolist()
            if "username" in df.columns
            else []
        )

        next_id = 1 if df.empty else int(df["id"].max()) + 1
        rows = []
        for idx, raw_user in enumerate(users_data):
            item_in = dict(raw_user) if isinstance(raw_user, dict) else {}
            item_in.setdefault("status_approval", 0)
            cleaned, err = validate_user_payload(
                item_in, partial=False, existing_usernames=existing_usernames
            )
            if err:
                return {"error": f"Baris ke-{idx + 1}: {err}"}

            existing_usernames.add(cleaned["username"].lower())
            cleaned["id"] = int(next_id + idx)
            cleaned["password"] = bcrypt.hashpw(
                cleaned["password"].encode("utf-8"), bcrypt.gensalt()
            ).decode("utf-8")
            rows.append(cleaned)

        new_df = pd.DataFrame(rows)
        df = pd.concat([df, new_df], ignore_index=True)
        atomic_write_csv(df, user_path)

    return {"success": f"{len(rows)} user baru berhasil ditambahkan."}


def update_user(user_id: int, user_data: dict):
    """Merubah data user berdasarkan ID dengan validasi ketat & atomic CSV write."""
    user_path = get_users_path()
    if not os.path.exists(user_path):
        return {"error": "Dataset tidak ditemukan."}

    with USER_IO_LOCK:
        df = pd.read_csv(user_path)
        mask = df["id"].astype(int) == user_id
        if not mask.any():
            return {"error": f"User dengan id {user_id} tidak ditemukan."}

        current_username = str(df.loc[mask, "username"].iloc[0])
        existing_usernames = df["username"].dropna().astype(str).tolist()

        cleaned, err = validate_user_payload(
            user_data,
            partial=True,
            existing_usernames=existing_usernames,
            current_username=current_username,
        )
        if err:
            return {"error": err}

        for key, value in cleaned.items():
            if key not in df.columns or key == "id":
                continue
            if key == "password":
                hashed_pw = bcrypt.hashpw(
                    value.encode("utf-8"), bcrypt.gensalt()
                ).decode("utf-8")
                df.loc[mask, key] = hashed_pw
            elif key == "status_approval":
                df.loc[mask, key] = int(value)
            else:
                df.loc[mask, key] = value

        atomic_write_csv(df, user_path)

    return {"success": f"Data user dengan ID {user_id} berhasil diperbarui."}


def delete_user(user_id: int):
    """Menghapus user berdasarkan ID (menonaktifkan akun: status_approval = 0)."""
    user_path = get_users_path()
    if not os.path.exists(user_path):
        return {"error": "Dataset tidak ditemukan."}

    with USER_IO_LOCK:
        df = pd.read_csv(user_path)
        if user_id not in df["id"].astype(int).values:
            return {"error": f"User dengan id {user_id} tidak ditemukan."}

        df.loc[df["id"].astype(int) == user_id, "status_approval"] = 0
        atomic_write_csv(df, user_path)

    return {"success": f"User dengan id {user_id} telah dinonaktifkan."}


def delete_batch_users(user_ids: list):
    """Menonaktifkan banyak user sekaligus berdasarkan list ID."""
    user_path = get_users_path()
    if not os.path.exists(user_path):
        return {"error": "Dataset tidak ditemukan."}

    if not isinstance(user_ids, list) or len(user_ids) == 0:
        return {"error": "Input harus berupa list id user yang valid."}

    try:
        parsed_ids = [int(uid) for uid in user_ids]
    except (TypeError, ValueError):
        return {"error": "Seluruh ID user harus berupa angka."}

    with USER_IO_LOCK:
        df = pd.read_csv(user_path)
        id_values = set(df["id"].astype(int).tolist())

        not_found = []
        updated_count = 0

        for user_id in parsed_ids:
            if user_id in id_values:
                df.loc[df["id"].astype(int) == user_id, "status_approval"] = 0
                updated_count += 1
            else:
                not_found.append(user_id)

        if updated_count > 0:
            atomic_write_csv(df, user_path)

    if len(not_found) == len(parsed_ids):
        return {"error": "Tidak ada user yang ditemukan untuk dihapus."}

    msg = f"{updated_count} user berhasil dinonaktifkan."
    if not_found:
        msg += f" (ID tidak ditemukan: {not_found})"
    return {"success": msg}


def download_users_csv():
    """Download dataset users dalam format CSV tanpa kolom password."""
    user_path = get_users_path()
    if not os.path.exists(user_path):
        return {"error": "Dataset tidak ditemukan."}, 404

    with USER_IO_LOCK:
        df = _sanitize_users_df(pd.read_csv(user_path))

    csv_buffer = io.StringIO()
    df.to_csv(csv_buffer, index=False)
    csv_buffer.seek(0)

    return Response(
        csv_buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=users_dataset.csv"},
    )


def download_users_excel():
    """Download dataset users dalam format Excel (.xlsx) menggunakan openpyxl tanpa kolom password."""
    user_path = get_users_path()
    if not os.path.exists(user_path):
        return {"error": "Dataset tidak ditemukan."}, 404

    with USER_IO_LOCK:
        df = _sanitize_users_df(pd.read_csv(user_path)).fillna("")

    excel_buffer = io.BytesIO()
    with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Users")
    excel_buffer.seek(0)

    return send_file(
        excel_buffer,
        as_attachment=True,
        download_name="users_dataset.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
