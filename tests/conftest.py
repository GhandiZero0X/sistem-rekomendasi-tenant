# tests/conftest.py
import io
import os
import re
import shutil
import tempfile

import bcrypt
import pandas as pd
from PIL import Image
import pytest

TEST_FLASK_SECRET = "test-flask-secret-key-for-pytest-isolation-0123456789abcdef"
TEST_JWT_SECRET = "test-jwt-secret-key-for-pytest-isolation-fedcba9876543210"

SAMPLE_TENANTS = [
    {
        "id": 1,
        "nama_brand": "Kopi Juanda T1",
        "jenis_usaha": "Food & Beverage",
        "lokasi": "Departure Lobby Terminal 1",
        "rating": 4.6,
        "total_review": 520,
        "rentang_harga": "murah",
        "gambar": "default.png",
    },
    {
        "id": 2,
        "nama_brand": "Bakmi Nusantara T1",
        "jenis_usaha": "Food & Beverage",
        "lokasi": "Boarding Lounge Terminal 1",
        "rating": 4.3,
        "total_review": 280,
        "rentang_harga": "sedang",
        "gambar": "default.png",
    },
    {
        "id": 3,
        "nama_brand": "Batik Galeri T1",
        "jenis_usaha": "Retail",
        "lokasi": "Arrival Lobby A Terminal 1",
        "rating": 4.5,
        "total_review": 190,
        "rentang_harga": "mahal",
        "gambar": "default.png",
    },
    {
        "id": 4,
        "nama_brand": "Juanda Executive Lounge T1",
        "jenis_usaha": "Lounge",
        "lokasi": "Boarding Lounge Terminal 1",
        "rating": 4.8,
        "total_review": 410,
        "rentang_harga": "mahal",
        "gambar": "default.png",
    },
    {
        "id": 5,
        "nama_brand": "Soto Surabaya T2",
        "jenis_usaha": "Food & Beverage",
        "lokasi": "Departure Lobby Terminal 2",
        "rating": 4.7,
        "total_review": 350,
        "rentang_harga": "murah",
        "gambar": "default.png",
    },
    {
        "id": 6,
        "nama_brand": "Sate Madura T2",
        "jenis_usaha": "Food & Beverage",
        "lokasi": "Boarding Lounge Terminal 2",
        "rating": 4.4,
        "total_review": 160,
        "rentang_harga": "sedang",
        "gambar": "default.png",
    },
    {
        "id": 7,
        "nama_brand": "Duty Free Souvenir T2",
        "jenis_usaha": "Retail",
        "lokasi": "International Departure Terminal 2",
        "rating": 4.5,
        "total_review": 240,
        "rentang_harga": "mahal",
        "gambar": "default.png",
    },
    {
        "id": 8,
        "nama_brand": "Baggage Wrap T2",
        "jenis_usaha": "Services",
        "lokasi": "Check-in Area Terminal 2",
        "rating": 4.2,
        "total_review": 12,
        "rentang_harga": "non_applicable",
        "gambar": "default.png",
    },
    {
        "id": 9,
        "nama_brand": "Parkir Coffee Non-T1",
        "jenis_usaha": "Food & Beverage",
        "lokasi": "Area Parkir Non Terminal 1",
        "rating": 4.1,
        "total_review": 8,
        "rentang_harga": "murah",
        "gambar": "default.png",
    },
    {
        "id": 10,
        "nama_brand": "Money Changer Non-T2",
        "jenis_usaha": "Services",
        "lokasi": "Plaza Non-Terminal 2",
        "rating": 4.0,
        "total_review": 5,
        "rentang_harga": "non_applicable",
        "gambar": "default.png",
    },
]


def pytest_configure(config):
    """
    Arahkan DATA_DIR, UPLOAD_DIR, dan secret ke direktori sementara SEBELUM modul aplikasi
    diimpor saat test collection, sehingga folder data/ lokal tidak pernah disentuh.
    """
    boot_dir = tempfile.mkdtemp(prefix="jtr_pytest_boot_")
    boot_data = os.path.join(boot_dir, "data")
    boot_uploads = os.path.join(boot_dir, "uploads")
    os.makedirs(boot_data, exist_ok=True)
    os.makedirs(boot_uploads, exist_ok=True)

    config._jtr_boot_dir = boot_dir
    os.environ["DATA_DIR"] = boot_data
    os.environ["UPLOAD_DIR"] = boot_uploads
    os.environ["FLASK_SECRET_KEY"] = TEST_FLASK_SECRET
    os.environ["JWT_SECRET_KEY"] = TEST_JWT_SECRET
    os.environ["FLASK_ENV"] = "development"
    os.environ["FLASK_DEBUG"] = "False"
    os.environ["ENABLE_FILE_WATCHER"] = "False"


def pytest_unconfigure(config):
    boot_dir = getattr(config, "_jtr_boot_dir", None)
    if boot_dir and os.path.isdir(boot_dir):
        shutil.rmtree(boot_dir, ignore_errors=True)


@pytest.fixture(scope="session")
def sample_users_rows():
    """Pre-hash fixture user sekali per sesi agar test berjalan cepat."""
    def _h(pw: str) -> str:
        return bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt(rounds=4)).decode("utf-8")

    return [
        {
            "id": 1,
            "username": "superadmin@juanda.test",
            "password": _h("SuperPass123!"),
            "status_approval": 1,
            "role": "superadmin",
        },
        {
            "id": 2,
            "username": "admin@juanda.test",
            "password": _h("AdminPass123!"),
            "status_approval": 1,
            "role": "admin",
        },
        {
            "id": 3,
            "username": "pending@juanda.test",
            "password": _h("PendingPass123!"),
            "status_approval": 0,
            "role": "admin",
        },
    ]


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch, sample_users_rows):
    """Isolasi penuh DATA_DIR dan UPLOAD_DIR di tmp_path untuk setiap test."""
    data_dir = tmp_path / "data"
    upload_dir = tmp_path / "uploads"
    data_dir.mkdir(parents=True, exist_ok=True)
    upload_dir.mkdir(parents=True, exist_ok=True)

    pd.DataFrame(SAMPLE_TENANTS).to_csv(
        data_dir / "processed_tenant_data.csv", index=False
    )
    pd.DataFrame(sample_users_rows).to_csv(
        data_dir / "users.csv", index=False
    )

    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("FLASK_SECRET_KEY", TEST_FLASK_SECRET)
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("FLASK_ENV", "development")
    monkeypatch.setenv("FLASK_DEBUG", "False")
    monkeypatch.setenv("ENABLE_FILE_WATCHER", "False")

    from controllers.algoritmaController import reload_engine

    reload_engine(force_preprocess=True)

    return {"data_dir": data_dir, "upload_dir": upload_dir}


@pytest.fixture()
def app(isolated_env):
    """Buat instance Flask app bersih dengan limiter ter-reset untuk tiap test."""
    from app import create_app
    from extensions import limiter

    flask_app = create_app()
    flask_app.config["TESTING"] = True
    if getattr(limiter, "_storage", None) is not None:
        limiter.reset()
    yield flask_app
    if getattr(limiter, "_storage", None) is not None:
        limiter.reset()


@pytest.fixture()
def client(app):
    return app.test_client()


def extract_csrf_token(html: str) -> str:
    meta_match = re.search(r'<meta\s+name="csrf-token"\s+content="([^"]+)"', html)
    if meta_match:
        return meta_match.group(1)
    input_match = re.search(
        r'<input[^>]+name="csrf_token"[^>]+value="([^"]+)"', html
    )
    assert input_match, "CSRF token tidak ditemukan di HTML"
    return input_match.group(1)


def fetch_csrf_token(client, path: str = "/login") -> str:
    resp = client.get(path)
    assert resp.status_code == 200
    return extract_csrf_token(resp.get_data(as_text=True))


def authenticate_client(client, username: str, password: str) -> str:
    csrf_token = fetch_csrf_token(client, "/login")
    resp = client.post(
        "/login",
        json={"username": username, "password": password},
        headers={"X-CSRFToken": csrf_token, "Accept": "application/json"},
    )
    assert resp.status_code == 200, f"Login gagal: {resp.get_data(as_text=True)}"
    return fetch_csrf_token(client, "/dashboard")


@pytest.fixture()
def superadmin_client(app):
    c = app.test_client()
    csrf = authenticate_client(c, "superadmin@juanda.test", "SuperPass123!")
    return c, csrf


@pytest.fixture()
def admin_client(app):
    c = app.test_client()
    csrf = authenticate_client(c, "admin@juanda.test", "AdminPass123!")
    return c, csrf


def make_valid_png_bytes(width: int = 64, height: int = 64) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=(11, 60, 116))
    img.save(buf, format="PNG")
    return buf.getvalue()
