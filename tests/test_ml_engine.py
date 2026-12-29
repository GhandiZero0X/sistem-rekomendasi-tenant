# tests/test_ml_engine.py
from controllers.algoritmaController import engine, get_model_metrics
from controllers.datasetController import add_tenant, delete_tenant, update_tenant
from services.preprocessing import extract_terminal, normalize_location


class TestTerminalParserAndNormalization:
    def test_extract_terminal_separates_non_terminal_first(self):
        assert extract_terminal("Area Parkir Non Terminal 1") == "Non-T1"
        assert extract_terminal("Plaza Non-Terminal 2") == "Non-T2"
        assert extract_terminal("Koridor Non-T1 Barat") == "Non-T1"
        assert extract_terminal("Zona Non T2 Timur") == "Non-T2"
        assert extract_terminal("Departure Lobby Terminal 1") == "T1"
        assert extract_terminal("Boarding Lounge Terminal 2") == "T2"
        assert extract_terminal("Gate 4 T2") == "T2"
        assert extract_terminal("") == "Unknown"
        assert extract_terminal(None) == "Unknown"

    def test_normalize_location_standardizes_prefixes(self):
        assert (
            normalize_location("Lobby Arrival A   Terminal 1")
            == "Arrival Lobby A Terminal 1"
        )
        assert (
            normalize_location("Plaza Non-Terminal 2") == "Plaza Non Terminal 2"
        )


class TestRecommendationFiltersAndFallback:
    def test_cbf_filter_t2_makanan_never_leaks_terminal_or_category(self, client):
        resp = client.get("/api/v1/recommendations?lokasi=T2&aktivitas=Makanan")
        assert resp.status_code == 200
        payload = resp.get_json()

        assert payload["relaxed_filter"] is False
        assert payload["total"] == 2
        items = payload["recommendations"]
        assert len(items) == 2

        names = {item["nama_brand"] for item in items}
        assert names == {"Soto Surabaya T2", "Sate Madura T2"}

        for item in items:
            assert item["terminal"] == "T2"
            assert item["jenis_usaha"] in {"Food & Beverage", "Lounge"}
            assert 0.0 <= float(item["match_score"]) <= 100.0

    def test_cbf_filter_non_terminal_does_not_leak_t1(self, client):
        resp = client.get("/api/v1/recommendations?lokasi=Non-T1")
        assert resp.status_code == 200
        payload = resp.get_json()

        assert payload["total"] == 1
        assert payload["recommendations"][0]["nama_brand"] == "Parkir Coffee Non-T1"
        assert payload["recommendations"][0]["terminal"] == "Non-T1"

    def test_cbf_price_fallback_sets_relaxed_filter_true(self, client):
        # Fixture T2 + Belanja hanya memiliki harga 'mahal', tidak ada 'murah'
        resp = client.get(
            "/api/v1/recommendations?lokasi=T2&aktivitas=Belanja&harga=murah"
        )
        assert resp.status_code == 200
        payload = resp.get_json()

        assert payload["relaxed_filter"] is True
        assert payload["filter_note"]
        assert payload["total"] == 1
        item = payload["recommendations"][0]
        assert item["nama_brand"] == "Duty Free Souvenir T2"
        assert item["terminal"] == "T2"
        assert item["jenis_usaha"] in {"Retail", "Event & Promotion"}

    def test_recommendation_requires_at_least_one_filter_or_query(self, client):
        resp = client.get("/api/v1/recommendations")
        assert resp.status_code == 400
        assert "error" in resp.get_json()

    def test_similar_tenants_endpoint_excludes_seed_and_returns_scores(self, client):
        resp = client.get("/api/v1/tenants/5/similar?limit=3")
        assert resp.status_code == 200
        payload = resp.get_json()

        assert payload["seed_id"] == 5
        assert payload["total"] == 3
        similar_ids = [item["id"] for item in payload["similar"]]
        assert 5 not in similar_ids
        for item in payload["similar"]:
            assert 0.0 <= float(item["match_score"]) <= 100.0

    def test_similar_tenants_returns_404_for_missing_id(self, client):
        resp = client.get("/api/v1/tenants/99999/similar")
        assert resp.status_code == 404
        assert "error" in resp.get_json()


class TestLiveReloadAndClusteringMetrics:
    def test_engine_live_reload_after_add_update_delete(self, client):
        initial_count = len(engine.df)

        # 1. Tambah tenant baru di T2 (Food & Beverage, murah)
        add_res = add_tenant(
            {
                "nama_brand": "Es Krim Juanda Live T2",
                "jenis_usaha": "Food & Beverage",
                "lokasi": "Departure Gate Terminal 2",
                "rating": 4.9,
                "total_review": 85,
                "rentang_harga": "murah",
            }
        )
        assert "success" in add_res
        new_id = add_res["id"]
        assert len(engine.df) == initial_count + 1

        rec_after_add = client.get(
            "/api/v1/recommendations?lokasi=T2&aktivitas=Makanan&harga=murah"
        ).get_json()
        names_after_add = [r["nama_brand"] for r in rec_after_add["recommendations"]]
        assert "Es Krim Juanda Live T2" in names_after_add

        # 2. Ubah nama tenant -> langsung tercermin tanpa restart server
        upd_res = update_tenant(new_id, {"nama_brand": "Es Krim Juanda Updated T2"})
        assert "success" in upd_res

        rec_after_upd = client.get(
            "/api/v1/recommendations?lokasi=T2&aktivitas=Makanan&harga=murah"
        ).get_json()
        names_after_upd = [r["nama_brand"] for r in rec_after_upd["recommendations"]]
        assert "Es Krim Juanda Updated T2" in names_after_upd
        assert "Es Krim Juanda Live T2" not in names_after_upd

        # 3. Hapus tenant -> langsung hilang dari engine & rekomendasi
        del_res = delete_tenant(new_id)
        assert "success" in del_res
        assert len(engine.df) == initial_count

        rec_after_del = client.get(
            "/api/v1/recommendations?lokasi=T2&aktivitas=Makanan&harga=murah"
        ).get_json()
        names_after_del = [r["nama_brand"] for r in rec_after_del["recommendations"]]
        assert "Es Krim Juanda Updated T2" not in names_after_del

    def test_kmeans_model_metrics_populated(self, isolated_env):
        metrics = get_model_metrics()
        assert metrics["total_tenants"] == 10
        assert metrics["popular_count"] + metrics["new_count"] == 10
        assert metrics["popular_count"] > 0
        assert metrics["new_count"] > 0
        assert -1.0 <= metrics["silhouette_score"] <= 1.0
        assert metrics["calinski_harabasz_score"] > 0
        assert metrics["davies_bouldin_score"] >= 0
        assert "WIB" in metrics["last_reloaded_at"]
