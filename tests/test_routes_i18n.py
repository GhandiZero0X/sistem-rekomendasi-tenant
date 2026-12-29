# tests/test_routes_i18n.py
from tests.conftest import fetch_csrf_token


class TestPublicRoutesAndHealth:
    def test_health_endpoint(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["status"] == "ok"
        assert data["tenants_loaded"] == 10
        assert data["clusters_ready"] is True

    def test_home_page_renders_with_security_headers(self, client):
        resp = client.get("/")
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)
        assert "Juanda Tenant Rekomendasi" in html
        assert "Content-Security-Policy" in resp.headers
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "SAMEORIGIN"

    def test_public_tenants_pagination_api(self, client):
        resp_pop = client.get("/api/v1/tenants/public?section=popular&page=1&per_page=4")
        assert resp_pop.status_code == 200
        data_pop = resp_pop.get_json()
        assert data_pop["section"] == "popular"
        assert data_pop["page"] == 1
        assert data_pop["per_page"] == 4
        assert data_pop["total"] > 0
        assert len(data_pop["items"]) <= 4

        resp_new = client.get("/api/v1/tenants/public?section=new&page=1&per_page=4")
        assert resp_new.status_code == 200
        data_new = resp_new.get_json()
        assert data_new["section"] == "new"
        assert data_new["total"] > 0

        resp_invalid = client.get("/api/v1/tenants/public?section=unknown")
        assert resp_invalid.status_code == 400
        assert "error" in resp_invalid.get_json()


class TestAdminStatsAndSearchDemand:
    def test_admin_stats_superadmin_and_search_log_tracking(
        self, superadmin_client, isolated_env
    ):
        client, _ = superadmin_client

        # Trigger pencarian publik terlebih dahulu agar tercatat di isolated search_logs.csv
        r1 = client.get("/api/v1/recommendations?lokasi=T1&aktivitas=Makanan&harga=murah")
        assert r1.status_code == 200
        r2 = client.get("/api/v1/recommendations?lokasi=T2&aktivitas=Belanja&harga=murah")
        assert r2.status_code == 200

        assert (isolated_env["data_dir"] / "search_logs.csv").exists()

        stats_resp = client.get(
            "/api/v1/admin/stats", headers={"Accept": "application/json"}
        )
        assert stats_resp.status_code == 200
        stats = stats_resp.get_json()

        assert "tenant" in stats
        assert "user" in stats
        assert "model_metrics" in stats
        assert "search_demand" in stats

        assert stats["tenant"]["total_tenants"] == 10
        assert stats["tenant"]["by_terminal_code"] == {
            "T1": 4,
            "T2": 4,
            "Non-T1": 1,
            "Non-T2": 1,
        }
        assert stats["tenant"]["by_aktivitas_group"] == {
            "Makanan": 6,
            "Belanja": 2,
            "Service": 2,
        }
        assert stats["search_demand"]["total_searches"] == 2
        assert stats["search_demand"]["overall_relaxed_rate"] == 50.0
        assert len(stats["search_demand"]["top_combinations"]) == 2

    def test_admin_stats_regular_admin_excludes_user_metrics(self, admin_client):
        client, _ = admin_client
        resp = client.get("/api/v1/admin/stats", headers={"Accept": "application/json"})
        assert resp.status_code == 200
        stats = resp.get_json()
        assert "tenant" in stats
        assert "model_metrics" in stats
        assert "search_demand" in stats
        assert "user" not in stats


class TestPublicBilingualI18n:
    def test_default_language_is_indonesian_and_switches_to_english(self, client):
        # Default ID
        resp_id = client.get("/")
        assert resp_id.status_code == 200
        html_id = resp_id.get_data(as_text=True)
        assert '<html lang="id"' in html_id
        assert "Cari Rekomendasi Tenant" in html_id

        # Switch to EN
        csrf = fetch_csrf_token(client, "/")
        switch_en = client.post(
            "/api/v1/lang",
            json={"lang": "en"},
            headers={"X-CSRFToken": csrf, "Accept": "application/json"},
        )
        assert switch_en.status_code == 200
        assert switch_en.get_json() == {"status": "ok", "lang": "en"}

        resp_en = client.get("/")
        assert resp_en.status_code == 200
        html_en = resp_en.get_data(as_text=True)
        assert '<html lang="en"' in html_en
        assert "Find Tenant Recommendations" in html_en

        # Switch back to ID
        switch_id = client.post(
            "/api/v1/lang",
            json={"lang": "id"},
            headers={"X-CSRFToken": csrf, "Accept": "application/json"},
        )
        assert switch_id.status_code == 200
        assert switch_id.get_json() == {"status": "ok", "lang": "id"}

        resp_back = client.get("/")
        assert '<html lang="id"' in resp_back.get_data(as_text=True)

    def test_unsupported_language_falls_back_to_id(self, client):
        csrf = fetch_csrf_token(client, "/")
        resp = client.post(
            "/api/v1/lang",
            json={"lang": "jp"},
            headers={"X-CSRFToken": csrf, "Accept": "application/json"},
        )
        assert resp.status_code == 200
        assert resp.get_json() == {"status": "ok", "lang": "id"}
