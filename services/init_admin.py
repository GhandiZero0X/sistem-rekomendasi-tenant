import csv
import os
import bcrypt
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
ADMIN_PATH = os.path.join(DATA_DIR, "users.csv")


def create_admin_csv():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)

    # Guard aktif: jangan menimpa users.csv yang sudah ada
    if os.path.exists(ADMIN_PATH) and os.path.getsize(ADMIN_PATH) > 0:
        print(f"⚠️ File {ADMIN_PATH} sudah ada. Inisialisasi dibatalkan agar tidak menimpa data.")
        return

    email = os.getenv("INIT_SUPERADMIN_EMAIL", "").strip()
    password = os.getenv("INIT_SUPERADMIN_PASSWORD", "").strip()

    if not email or not password:
        raise ValueError(
            "Environment variable INIT_SUPERADMIN_EMAIL dan INIT_SUPERADMIN_PASSWORD wajib diisi "
            "sebelum menjalankan services/init_admin.py."
        )

    if len(password) < 8:
        raise ValueError("INIT_SUPERADMIN_PASSWORD minimal harus 8 karakter.")

    hashed_pw = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    admin_users = [
        {
            "id": 1,
            "username": email,
            "password": hashed_pw,
            "status_approval": 1,
            "role": "superadmin",
        }
    ]

    with open(ADMIN_PATH, mode="w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file, fieldnames=["id", "username", "password", "status_approval", "role"]
        )
        writer.writeheader()
        writer.writerows(admin_users)

    print(f"✅ File {ADMIN_PATH} berhasil dibuat dengan akun superadmin awal ({email}).")


if __name__ == "__main__":
    create_admin_csv()
