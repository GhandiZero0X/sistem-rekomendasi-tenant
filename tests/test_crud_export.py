# tests/test_crud_export.py
import io

import openpyxl
import pandas as pd
import pytest

from services.preprocessing import atomic_write_csv


class TestTenantCrudAndValidation:
    def test_tenant_crud_lifecycle_via_api(self, superadmin_client):
        client, csrf = superadmin_client
        headers = {"X-CSRFToken": csrf, "Accept": "application/json"}

        # Create
        create_resp = client.post(
            "/api/v1/tenants",
            json={
                "nama_brand": "Warung Rawon T1",
                "jenis_usaha": "Food & Beverage",
                "lokasi": "Arrival Lobby Terminal 1",
                "rating": 4.7,
                "total_review": 45,
                "rentang_harga": "non_applicable",
            },
            headers=headers,
        )
        assert create_resp.status_code == 201
        created_id = create_resp.get_json()["id"]

        # Read
        get_resp = client.get(f"/api/v1/tenants/{created_id}", headers=headers)
        assert get_resp.status_code == 200
        tenant = get_resp.get_json()
        assert tenant["nama_brand"] == "Warung Rawon T1"
        assert tenant["rentang_harga"] == "non_applicable"

        # Update
        upd_resp = client.put(
            f"/api/v1/tenants/{created_id}",
            json={"nama_brand": "Warung Rawon Premium T1", "rating": 4.9},
            headers=headers,
        )
        assert upd_resp.status_code == 200
        updated = client.get(f"/api/v1/tenants/{created_id}", headers=headers).get_json()
        assert updated["nama_brand"] == "Warung Rawon Premium T1"
        assert float(updated["rating"]) == 4.9

        # Delete
        del_resp = client.delete(f"/api/v1/tenants/{created_id}", headers=headers)
        assert del_resp.status_code == 200
        missing_resp = client.get(f"/api/v1/tenants/{created_id}", headers=headers)
        assert missing_resp.status_code == 404

    def test_tenant_validation_rejects_invalid_inputs(self, superadmin_client):
        client, csrf = superadmin_client
        headers = {"X-CSRFToken": csrf, "Accept": "application/json"}

        invalid_payloads = [
            # rating > 5
            {
                "nama_brand": "Bad Rating",
                "jenis_usaha": "Retail",
                "lokasi": "Terminal 1",
                "rating": 5.5,
                "total_review": 10,
                "rentang_harga": "murah",
            },
            # negative total_review
            {
                "nama_brand": "Negative Review",
                "jenis_usaha": "Retail",
                "lokasi": "Terminal 1",
                "rating": 4.0,
                "total_review": -3,
                "rentang_harga": "murah",
            },
            # invalid price range
            {
                "nama_brand": "Invalid Price",
                "jenis_usaha": "Retail",
                "lokasi": "Terminal 1",
                "rating": 4.0,
                "total_review": 5,
                "rentang_harga": "gratis",
            },
            # missing lokasi
            {
                "nama_brand": "No Location",
                "jenis_usaha": "Retail",
                "lokasi": "",
                "rating": 4.0,
                "total_review": 5,
                "rentang_harga": "murah",
            },
        ]

        for payload in invalid_payloads:
            resp = client.post("/api/v1/tenants", json=payload, headers=headers)
            assert resp.status_code == 400, f"Expected 400 for {payload}"
            assert "error" in resp.get_json()


class TestUserCrudAndValidation:
    def test_user_crud_lifecycle_via_api(self, superadmin_client):
        client, csrf = superadmin_client
        headers = {"X-CSRFToken": csrf, "Accept": "application/json"}

        # Create
        create_resp = client.post(
            "/api/v1/users",
            json={
                "username": "operator.baru@juanda.test",
                "password": "OperatorPass123!",
                "role": "admin",
                "status_approval": 1,
            },
            headers=headers,
        )
        assert create_resp.status_code == 201
        user_id = create_resp.get_json()["id"]

        # Read
        get_resp = client.get(f"/api/v1/users/{user_id}", headers=headers)
        assert get_resp.status_code == 200
        user = get_resp.get_json()
        assert user["username"] == "operator.baru@juanda.test"
        assert "password" not in user

        # Update
        upd_resp = client.put(
            f"/api/v1/users/{user_id}",
            json={"role": "superadmin"},
            headers=headers,
        )
        assert upd_resp.status_code == 200
        updated = client.get(f"/api/v1/users/{user_id}", headers=headers).get_json()
        assert updated["role"] == "superadmin"

        # Soft-delete (menonaktifkan akun -> status_approval = 0)
        del_resp = client.delete(f"/api/v1/users/{user_id}", headers=headers)
        assert del_resp.status_code == 200
        deactivated = client.get(f"/api/v1/users/{user_id}", headers=headers).get_json()
        assert int(deactivated["status_approval"]) == 0

    def test_user_validation_rejects_duplicate_username_short_password_bad_role(
        self, superadmin_client
    ):
        client, csrf = superadmin_client
        headers = {"X-CSRFToken": csrf, "Accept": "application/json"}

        # Duplicate username (case-insensitive)
        dup = client.post(
            "/api/v1/users",
            json={
                "username": "ADMIN@juanda.test",
                "password": "ValidPassword123!",
                "role": "admin",
            },
            headers=headers,
        )
        assert dup.status_code == 400
        assert "sudah terdaftar" in dup.get_json()["error"].lower()

        # Password < 8 chars
        short_pw = client.post(
            "/api/v1/users",
            json={
                "username": "shortpw@juanda.test",
                "password": "12345",
                "role": "admin",
            },
            headers=headers,
        )
        assert short_pw.status_code == 400

        # Invalid role
        bad_role = client.post(
            "/api/v1/users",
            json={
                "username": "badrole@juanda.test",
                "password": "ValidPassword123!",
                "role": "root",
            },
            headers=headers,
        )
        assert bad_role.status_code == 400


class TestAtomicCsvAndExports:
    def test_atomic_write_csv_writes_cleanly_and_leaves_no_temp_files(self, tmp_path):
        target = tmp_path / "atomic_test.csv"
        df = pd.DataFrame([{"id": 1, "name": "Tenant A"}, {"id": 2, "name": "Tenant B"}])

        atomic_write_csv(df, str(target))

        assert target.exists()
        assert list(tmp_path.glob(".tmp_*.csv")) == []
        loaded = pd.read_csv(target)
        assert len(loaded) == 2
        assert list(loaded["name"]) == ["Tenant A", "Tenant B"]

    def test_atomic_write_csv_preserves_original_on_failure(self, tmp_path, monkeypatch):
        target = tmp_path / "preserve.csv"
        orig = pd.DataFrame([{"id": 1, "name": "Original"}])
        atomic_write_csv(orig, str(target))

        def broken_to_csv(*args, **kwargs):
            raise IOError("Simulated disk error")

        bad_df = pd.DataFrame([{"id": 2, "name": "Corrupted"}])
        monkeypatch.setattr(bad_df, "to_csv", broken_to_csv)

        with pytest.raises(IOError):
            atomic_write_csv(bad_df, str(target))

        # File asli tetap utuh & tidak ada file temp tertinggal
        assert list(tmp_path.glob(".tmp_*.csv")) == []
        loaded = pd.read_csv(target)
        assert list(loaded["name"]) == ["Original"]

    def test_export_tenants_csv_and_excel_openpyxl(self, superadmin_client):
        client, _ = superadmin_client

        # CSV
        csv_resp = client.get("/api/v1/tenants/export/csv")
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.mimetype
        df_csv = pd.read_csv(io.StringIO(csv_resp.get_data(as_text=True)))
        assert len(df_csv) == 10
        assert "Kopi Juanda T1" in set(df_csv["nama_brand"])

        # Excel (.xlsx via openpyxl)
        xlsx_resp = client.get("/api/v1/tenants/export/excel")
        assert xlsx_resp.status_code == 200
        assert (
            xlsx_resp.mimetype
            == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        wb = openpyxl.load_workbook(io.BytesIO(xlsx_resp.data))
        assert "Tenant Data" in wb.sheetnames
        ws = wb["Tenant Data"]
        rows = list(ws.iter_rows(values_only=True))
        assert len(rows) == 11  # 1 header + 10 fixture tenants
        headers = list(rows[0])
        assert "nama_brand" in headers

    def test_export_users_csv_and_excel_openpyxl(self, superadmin_client):
        client, _ = superadmin_client

        csv_resp = client.get("/api/v1/users/export/csv")
        assert csv_resp.status_code == 200
        df_csv = pd.read_csv(io.StringIO(csv_resp.get_data(as_text=True)))
        assert len(df_csv) == 3
        assert "password" not in df_csv.columns

        xlsx_resp = client.get("/api/v1/users/export/excel")
        assert xlsx_resp.status_code == 200
        wb = openpyxl.load_workbook(io.BytesIO(xlsx_resp.data))
        assert "Users" in wb.sheetnames
        ws = wb["Users"]
        rows = list(ws.iter_rows(values_only=True))
        assert len(rows) == 4  # 1 header + 3 fixture users
        assert "password" not in [str(h).lower() for h in rows[0]]
