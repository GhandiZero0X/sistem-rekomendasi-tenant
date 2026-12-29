# tests/test_security.py
import io

import openpyxl

from tests.conftest import fetch_csrf_token, make_valid_png_bytes


class TestRateLimitingAndCSRF:
    def test_login_rate_limited_on_sixth_attempt(self, client):
        csrf = fetch_csrf_token(client, "/login")

        for attempt in range(5):
            resp = client.post(
                "/login",
                json={"username": "admin@juanda.test", "password": "WrongPassword!"},
                headers={"X-CSRFToken": csrf, "Accept": "application/json"},
            )
            assert resp.status_code == 401, f"Attempt {attempt + 1} expected 401"
            assert resp.get_json()["error"] == "Username atau password salah"

        sixth = client.post(
            "/login",
            json={"username": "admin@juanda.test", "password": "WrongPassword!"},
            headers={"X-CSRFToken": csrf, "Accept": "application/json"},
        )
        assert sixth.status_code == 429

    def test_mutation_without_csrf_token_rejected(self, superadmin_client):
        client, _ = superadmin_client

        # POST tenant API tanpa X-CSRFToken harus ditolak (400)
        resp_post = client.post(
            "/api/v1/tenants",
            json={
                "nama_brand": "No CSRF Cafe",
                "jenis_usaha": "Food & Beverage",
                "lokasi": "Terminal 1",
                "rating": 4.5,
                "total_review": 10,
                "rentang_harga": "murah",
            },
            headers={"Accept": "application/json"},
        )
        assert resp_post.status_code in (400, 403)

        # DELETE tanpa X-CSRFToken harus ditolak
        resp_del = client.delete(
            "/api/v1/tenants/1",
            headers={"Accept": "application/json"},
        )
        assert resp_del.status_code in (400, 403)

        # POST /login tanpa X-CSRFToken harus ditolak
        resp_login = client.post(
            "/login",
            json={"username": "admin@juanda.test", "password": "AdminPass123!"},
            headers={"Accept": "application/json"},
        )
        assert resp_login.status_code in (400, 403)


class TestAccessControlAndRoles:
    def test_unauthenticated_api_returns_401_json_and_web_redirects(self, client):
        api_resp = client.get("/api/v1/tenants", headers={"Accept": "application/json"})
        assert api_resp.status_code == 401
        assert "error" in api_resp.get_json()

        web_resp = client.get("/dashboard", follow_redirects=False)
        assert web_resp.status_code == 302
        assert "/login" in web_resp.headers["Location"]

    def test_admin_blocked_from_superadmin_endpoints(self, admin_client):
        client, _ = admin_client

        api_resp = client.get("/api/v1/users", headers={"Accept": "application/json"})
        assert api_resp.status_code == 403
        assert "error" in api_resp.get_json()

        web_resp = client.get("/dashboardUser")
        assert web_resp.status_code == 403

    def test_pending_user_cannot_login(self, client):
        csrf = fetch_csrf_token(client, "/login")
        resp = client.post(
            "/login",
            json={"username": "pending@juanda.test", "password": "PendingPass123!"},
            headers={"X-CSRFToken": csrf, "Accept": "application/json"},
        )
        assert resp.status_code == 403
        assert "approve" in resp.get_json()["error"].lower()


class TestImageUploadSecurity:
    def test_reject_non_image_file_disguised_as_png(self, superadmin_client):
        client, csrf = superadmin_client
        resp = client.post(
            "/addTenant",
            data={
                "csrf_token": csrf,
                "nama_brand": "Fake Image Tenant",
                "jenis_usaha": "Food & Beverage",
                "lokasi": "Terminal 1",
                "rating": "4.2",
                "total_review": "15",
                "rentang_harga": "murah",
                "gambar": (io.BytesIO(b"this is definitely not a PNG"), "fake.png"),
            },
            content_type="multipart/form-data",
        )
        assert resp.status_code == 400

    def test_reject_disallowed_file_extension(self, superadmin_client):
        client, csrf = superadmin_client
        resp = client.post(
            "/addTenant",
            data={
                "csrf_token": csrf,
                "nama_brand": "Bad Ext Tenant",
                "jenis_usaha": "Retail",
                "lokasi": "Terminal 2",
                "rating": "4.0",
                "total_review": "5",
                "rentang_harga": "sedang",
                "gambar": (io.BytesIO(b"<svg></svg>"), "exploit.svg"),
            },
            content_type="multipart/form-data",
        )
        assert resp.status_code == 400

    def test_reject_oversized_upload_over_5mb(self, superadmin_client):
        client, csrf = superadmin_client
        oversized = b"\x00" * (5 * 1024 * 1024 + 1024)
        resp = client.post(
            "/addTenant",
            data={
                "csrf_token": csrf,
                "nama_brand": "Huge File Tenant",
                "jenis_usaha": "Retail",
                "lokasi": "Terminal 1",
                "rating": "4.0",
                "total_review": "5",
                "rentang_harga": "sedang",
                "gambar": (io.BytesIO(oversized), "huge.png"),
            },
            headers={"Accept": "application/json"},
            content_type="multipart/form-data",
        )
        assert resp.status_code == 413

    def test_valid_png_upload_saved_as_webp_in_isolated_dir(
        self, superadmin_client, isolated_env
    ):
        client, csrf = superadmin_client
        png_bytes = make_valid_png_bytes()
        resp = client.post(
            "/addTenant",
            data={
                "csrf_token": csrf,
                "nama_brand": "Valid Upload Coffee",
                "jenis_usaha": "Food & Beverage",
                "lokasi": "Terminal 1",
                "rating": "4.6",
                "total_review": "22",
                "rentang_harga": "sedang",
                "gambar": (io.BytesIO(png_bytes), "coffee.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=False,
        )
        assert resp.status_code == 302
        uploaded_files = list(isolated_env["upload_dir"].glob("valid-upload-coffee-*.webp"))
        assert len(uploaded_files) == 1


class TestNoPasswordOrJwtLeakage:
    def test_api_and_exports_never_leak_password_hash(self, superadmin_client):
        client, _ = superadmin_client

        # API JSON list & detail
        users = client.get("/api/v1/users").get_json()
        assert len(users) == 3
        for u in users:
            assert "password" not in u
            assert "$2b$" not in str(u)

        detail = client.get("/api/v1/users/1").get_json()
        assert "password" not in detail
        assert "$2b$" not in str(detail)

        # CSV export
        csv_resp = client.get("/api/v1/users/export/csv")
        assert csv_resp.status_code == 200
        csv_text = csv_resp.get_data(as_text=True)
        assert "password" not in csv_text.splitlines()[0].lower()
        assert "$2b$" not in csv_text

        # Excel export
        xlsx_resp = client.get("/api/v1/users/export/excel")
        assert xlsx_resp.status_code == 200
        wb = openpyxl.load_workbook(io.BytesIO(xlsx_resp.data))
        ws = wb.active
        headers = [str(cell.value).lower() for cell in ws[1]]
        assert "password" not in headers
        for row in ws.iter_rows(values_only=True):
            assert "$2b$" not in str(row)

    def test_dashboard_html_never_leaks_password_hash_or_jwt(self, superadmin_client):
        client, _ = superadmin_client

        for route in ("/dashboard", "/dashboardUser", "/dashboardTenant"):
            resp = client.get(route)
            assert resp.status_code == 200
            html = resp.get_data(as_text=True)
            assert "$2b$" not in html
            assert "$2a$" not in html
            assert 'const token =' not in html
            assert "eyJhbGci" not in html
