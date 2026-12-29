# controllers/algoritmaController.py
from datetime import datetime, timedelta, timezone
import os
import re
import sys
import threading

os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(max(1, (os.cpu_count() or 4) // 2)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import (
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)
from sklearn.metrics.pairwise import cosine_similarity

from controllers.dataController import load_dataset
from services.preprocessing import _PREPROCESS_LOCK, extract_terminal, normalize_location
from utils.config import get_data_dir

DATA_DIR = get_data_dir()

TENANT_OUTPUT_COLS = [
    "id",
    "nama_brand",
    "jenis_usaha",
    "lokasi",
    "terminal",
    "rating",
    "total_review",
    "rentang_harga",
    "gambar",
]

WEIGHT_MAPPING = {
    "jenis_usaha": 2.0,
    "lokasi": 1.5,
    "rentang_harga": 1.0,
    "rating": 2.0,
    "total_review": 1.5,
}

aktivitas_mapping = {
    "Belanja": ["Retail", "Event & Promotion", "Fashion", "Shop"],
    "Makanan": [
        "Food & Beverage",
        "Event & Promotion",
        "Restaurant",
        "Cafe",
        "Dining",
        "Lounge",
    ],
    "Service": ["Services", "Bank", "ATM", "Financial"],
}

_AKTIVITAS_LOOKUP = {k.lower(): k for k in aktivitas_mapping}


class RecommenderEngine:
    """Thread-safe ML Recommender & Clustering Engine dengan reload otomatis."""

    def __init__(self):
        self._lock = threading.RLock()
        self.df = pd.DataFrame(columns=TENANT_OUTPUT_COLS)
        self.content_features = np.empty((0, 0), dtype=float)
        self.encoder = None
        self.scaler = None
        self.weighted_features = np.empty((0, 0), dtype=float)
        self.cosine_sim = np.empty((0, 0), dtype=float)
        self.cluster_cache = self._empty_cluster_result()
        self.last_reloaded_at = None
        self.reload(force_preprocess=False)

    @staticmethod
    def _format_timestamp_now() -> str:
        wib = timezone(timedelta(hours=7))
        return datetime.now(wib).strftime("%d %b %Y %H:%M:%S WIB")

    @staticmethod
    def _empty_cluster_result():
        empty_df = pd.DataFrame(columns=TENANT_OUTPUT_COLS)
        return {
            "kmeans_eval": {
                "Silhouette": None,
                "Calinski-Harabasz": None,
                "Davies-Bouldin": None,
            },
            "clusters": {
                "popular": empty_df.copy(),
                "new": empty_df.copy(),
            },
            "all_kmeans": {
                "popular": empty_df.copy(),
                "new": empty_df.copy(),
            },
        }

    def reload(self, force_preprocess: bool = False):
        """Muat ulang dataset, fitur, matriks similarity, dan cache clustering."""
        with _PREPROCESS_LOCK, self._lock:
            df = load_dataset(force_preprocess=force_preprocess)

            if df.empty:
                self.df = pd.DataFrame(columns=TENANT_OUTPUT_COLS)
                self.content_features = np.empty((0, 0), dtype=float)
                self.encoder = None
                self.scaler = None
                self.weighted_features = np.empty((0, 0), dtype=float)
                self.cosine_sim = np.empty((0, 0), dtype=float)
                self.cluster_cache = self._empty_cluster_result()
                self.last_reloaded_at = self._format_timestamp_now()
                return

            df = df.copy().reset_index(drop=True)
            df["lokasi"] = df["lokasi"].apply(normalize_location)
            df["terminal"] = df["lokasi"].apply(extract_terminal)
            df["rating"] = pd.to_numeric(df["rating"], errors="coerce").fillna(0.0)
            df["total_review"] = (
                pd.to_numeric(df["total_review"], errors="coerce")
                .fillna(0)
                .clip(lower=0)
                .astype(int)
            )
            df["rentang_harga"] = (
                df["rentang_harga"].fillna("non_applicable").astype(str).str.strip()
            )
            df["id"] = pd.to_numeric(df["id"], errors="coerce").fillna(0).astype(int)

            data_dir = get_data_dir()
            content_features = np.load(os.path.join(data_dir, "content_features.npy"))
            encoder = joblib.load(os.path.join(data_dir, "encoder.pkl"))
            scaler = joblib.load(os.path.join(data_dir, "scaler.pkl"))

            # Jika dimensi tidak cocok (misalnya ada perubahan file eksternal), paksa preprocess ulang
            if (
                encoder is None
                or content_features.ndim != 2
                or content_features.shape[0] != len(df)
            ):
                df = load_dataset(force_preprocess=True).copy().reset_index(drop=True)
                df["lokasi"] = df["lokasi"].apply(normalize_location)
                df["terminal"] = df["lokasi"].apply(extract_terminal)
                df["rating"] = pd.to_numeric(df["rating"], errors="coerce").fillna(0.0)
                df["total_review"] = (
                    pd.to_numeric(df["total_review"], errors="coerce")
                    .fillna(0)
                    .clip(lower=0)
                    .astype(int)
                )
                df["rentang_harga"] = (
                    df["rentang_harga"].fillna("non_applicable").astype(str).str.strip()
                )
                df["id"] = pd.to_numeric(df["id"], errors="coerce").fillna(0).astype(int)
                content_features = np.load(os.path.join(data_dir, "content_features.npy"))
                encoder = joblib.load(os.path.join(data_dir, "encoder.pkl"))
                scaler = joblib.load(os.path.join(data_dir, "scaler.pkl"))

            feature_weights = []
            for i, cats in enumerate(encoder.categories_):
                if i == 0:  # jenis_usaha
                    feature_weights.extend([WEIGHT_MAPPING["jenis_usaha"]] * len(cats))
                elif i == 1:  # lokasi
                    feature_weights.extend([WEIGHT_MAPPING["lokasi"]] * len(cats))
                elif i == 2:  # rentang_harga
                    feature_weights.extend([WEIGHT_MAPPING["rentang_harga"]] * len(cats))

            feature_weights.append(WEIGHT_MAPPING["rating"])
            feature_weights.append(WEIGHT_MAPPING["total_review"])
            feature_weights = np.array(feature_weights, dtype=float)

            if feature_weights.shape[0] != content_features.shape[1]:
                raise ValueError(
                    f"Mismatch: weights {feature_weights.shape[0]} vs features {content_features.shape[1]}"
                )

            weighted_features = content_features * feature_weights
            cosine_sim = cosine_similarity(weighted_features)

            self.df = df
            self.content_features = content_features
            self.encoder = encoder
            self.scaler = scaler
            self.weighted_features = weighted_features
            self.cosine_sim = cosine_sim
            self.cluster_cache = self._compute_clustering()
            self.last_reloaded_at = self._format_timestamp_now()

    def _compute_clustering(self):
        """
        Jalankan KMeans clustering sekali saat load/reload dan tentukan label semantik
        'popular' vs 'new' secara deterministik berdasarkan rata-rata total_review.
        """
        df = self.df
        if df.empty:
            return self._empty_cluster_result()

        cols = [c for c in TENANT_OUTPUT_COLS if c in df.columns]

        # Guard aman jika jumlah data < 2
        if len(df) < 2:
            popular_df = df[cols].sort_values(
                by=["total_review", "rating", "id"],
                ascending=[False, False, True],
            ).reset_index(drop=True)
            empty_df = pd.DataFrame(columns=cols)
            return {
                "kmeans_eval": {
                    "Silhouette": None,
                    "Calinski-Harabasz": None,
                    "Davies-Bouldin": None,
                },
                "clusters": {
                    "popular": popular_df,
                    "new": empty_df,
                },
                "all_kmeans": {
                    "popular": popular_df,
                    "new": empty_df,
                },
            }

        X = pd.DataFrame(
            {
                "rating": pd.to_numeric(df["rating"], errors="coerce").fillna(0.0),
                "total_review": np.log1p(
                    pd.to_numeric(df["total_review"], errors="coerce")
                    .fillna(0)
                    .clip(lower=0)
                ),
            }
        )

        kmeans = KMeans(n_clusters=2, random_state=0, n_init=50)
        labels = kmeans.fit_predict(X)
        unique_labels = np.unique(labels)

        if len(unique_labels) < 2:
            popular_df = df[cols].sort_values(
                by=["total_review", "rating", "id"],
                ascending=[False, False, True],
            ).reset_index(drop=True)
            empty_df = pd.DataFrame(columns=cols)
            return {
                "kmeans_eval": {
                    "Silhouette": None,
                    "Calinski-Harabasz": None,
                    "Davies-Bouldin": None,
                },
                "clusters": {
                    "popular": popular_df,
                    "new": empty_df,
                },
                "all_kmeans": {
                    "popular": popular_df,
                    "new": empty_df,
                },
            }

        kmeans_eval = {
            "Silhouette": float(silhouette_score(X, labels)),
            "Calinski-Harabasz": float(calinski_harabasz_score(X, labels)),
            "Davies-Bouldin": float(davies_bouldin_score(X, labels)),
        }

        # Tentukan label semantik 'popular' vs 'new' berdasarkan rata-rata total_review
        cluster_stats = []
        for cid in unique_labels:
            subset = df.iloc[np.flatnonzero(labels == cid)]
            mean_reviews = float(subset["total_review"].mean())
            mean_rating = float(subset["rating"].mean())
            cluster_stats.append((mean_reviews, mean_rating, int(cid)))

        # Urutkan descending -> cluster dengan mean total_review tertinggi adalah 'popular'
        cluster_stats.sort(key=lambda item: (-item[0], -item[1], item[2]))
        popular_cid = cluster_stats[0][2]
        new_cid = cluster_stats[1][2]

        popular_df = (
            df.iloc[np.flatnonzero(labels == popular_cid)][cols]
            .sort_values(
                by=["total_review", "rating", "id"],
                ascending=[False, False, True],
            )
            .reset_index(drop=True)
        )
        new_df = (
            df.iloc[np.flatnonzero(labels == new_cid)][cols]
            .sort_values(
                by=["total_review", "rating", "id"],
                ascending=[False, False, True],
            )
            .reset_index(drop=True)
        )

        return {
            "kmeans_eval": kmeans_eval,
            "clusters": {
                "popular": popular_df,
                "new": new_df,
            },
            "all_kmeans": {
                "popular": popular_df,
                "new": new_df,
            },
        }

    def get_clustering(self):
        """Kembalikan salinan aman dari hasil clustering yang di-cache."""
        with self._lock:
            cache = self.cluster_cache
            popular_copy = cache["clusters"]["popular"].copy()
            new_copy = cache["clusters"]["new"].copy()
            return {
                "kmeans_eval": dict(cache["kmeans_eval"]),
                "clusters": {
                    "popular": popular_copy,
                    "new": new_copy,
                },
                "all_kmeans": {
                    "popular": popular_copy.copy(),
                    "new": new_copy.copy(),
                },
            }

    def get_top_recommendation(self, top_n: int = 10):
        """
        Ambil top tenant dinamis dari cluster 'popular' yang di-cache,
        dengan variasi acak ringan agar hasil tetap segar.
        """
        with self._lock:
            df_popular = self.cluster_cache["clusters"].get("popular", pd.DataFrame())
            if df_popular.empty:
                df_popular = self.df[
                    [c for c in TENANT_OUTPUT_COLS if c in self.df.columns]
                ].copy()

            if df_popular.empty:
                return pd.DataFrame(columns=TENANT_OUTPUT_COLS)

            df_filtered = df_popular[
                (~df_popular["jenis_usaha"].astype(str).str.contains("Service", case=False, na=False))
                & (~df_popular["rentang_harga"].astype(str).str.lower().eq("mahal"))
            ].copy()

            if df_filtered.empty:
                df_filtered = df_popular.copy()

            safe_reviews = (
                pd.to_numeric(df_filtered["total_review"], errors="coerce")
                .fillna(0)
                .clip(lower=0)
            )
            safe_ratings = pd.to_numeric(df_filtered["rating"], errors="coerce").fillna(0.0)
            df_filtered["score"] = safe_ratings * np.log1p(safe_reviews)

            rng = np.random.default_rng()
            random_noise = rng.uniform(0.9, 1.1, size=len(df_filtered))
            df_filtered["score_randomized"] = df_filtered["score"] * random_noise

            top_candidates = df_filtered.sort_values(
                by=["score_randomized", "rating", "total_review", "id"],
                ascending=[False, False, False, True],
            ).head(max(top_n * 3, 30))

            sample_size = min(top_n, len(top_candidates))
            sampled = top_candidates.sample(n=sample_size)
            sampled = sampled.sort_values(
                by=["rating", "total_review", "id"],
                ascending=[False, False, True],
            )
            cols = [c for c in TENANT_OUTPUT_COLS if c in sampled.columns]
            return sampled[cols].reset_index(drop=True)

    def get_recommendations_by_filters(
        self,
        lokasi=None,
        aktivitas=None,
        rentang_harga=None,
        top_n: int = 10,
        seed_id=None,
        q=None,
    ):
        """
        Rekomendasi berbasis Content-Based Filtering yang mematuhi filter lokasi, aktivitas,
        dan kata kunci pencarian (q), dengan fallback eksplisit untuk rentang_harga,
        deterministic tie-breaking, dan match_score.
        """
        lokasi = str(lokasi).strip() if lokasi is not None else ""
        aktivitas = str(aktivitas).strip() if aktivitas is not None else ""
        rentang_harga = str(rentang_harga).strip() if rentang_harga is not None else ""
        q = str(q).strip() if q is not None else ""

        lokasi = lokasi or None
        aktivitas = aktivitas or None
        rentang_harga = rentang_harga or None
        q = q or None

        if not lokasi and not aktivitas and not rentang_harga and not q and seed_id is None:
            return None

        canonical_aktivitas = None
        if aktivitas:
            canonical_aktivitas = _AKTIVITAS_LOOKUP.get(aktivitas.lower())
            if not canonical_aktivitas:
                return f"Aktivitas {aktivitas} tidak dikenali!"

        with self._lock:
            df = self.df
            weighted_features = self.weighted_features
            cosine_sim = self.cosine_sim

            applied_filters = {
                "lokasi": lokasi,
                "aktivitas": canonical_aktivitas or aktivitas,
                "harga": rentang_harga,
                "q": q,
            }

            if df.empty:
                return {
                    "recommendations": [],
                    "total": 0,
                    "relaxed_filter": False,
                    "filter_note": "Belum ada data tenant yang tersedia.",
                    "applied_filters": applied_filters,
                }

            # 1. Hard filter: lokasi, aktivitas & kata kunci pencarian
            mask = np.ones(len(df), dtype=bool)

            if lokasi:
                target_terminal = extract_terminal(lokasi)
                if target_terminal != "Unknown":
                    mask &= (
                        df["terminal"].astype(str).str.upper() == target_terminal.upper()
                    ).to_numpy()
                else:
                    mask &= (
                        df["lokasi"]
                        .astype(str)
                        .str.contains(re.escape(lokasi), case=False, na=False)
                        .to_numpy()
                    )

            if canonical_aktivitas:
                allowed_categories = aktivitas_mapping[canonical_aktivitas]
                mask &= df["jenis_usaha"].isin(allowed_categories).to_numpy()

            if q:
                q_pattern = re.escape(q)
                q_mask = (
                    df["nama_brand"].astype(str).str.contains(q_pattern, case=False, na=False)
                    | df["lokasi"].astype(str).str.contains(q_pattern, case=False, na=False)
                    | df["jenis_usaha"].astype(str).str.contains(q_pattern, case=False, na=False)
                ).to_numpy()
                mask &= q_mask

            base_positions = np.flatnonzero(mask)

            if len(base_positions) == 0:
                return {
                    "recommendations": [],
                    "total": 0,
                    "relaxed_filter": False,
                    "filter_note": "Tidak ada tenant yang sesuai dengan kombinasi pencarian dan filter yang dipilih.",
                    "applied_filters": applied_filters,
                }

            # 2. Filter rentang_harga dengan fallback eksplisit
            relaxed_filter = False
            filter_note = None

            if rentang_harga:
                price_series = (
                    df.iloc[base_positions]["rentang_harga"].astype(str).str.lower()
                )
                price_positions = base_positions[
                    (price_series == rentang_harga.lower()).to_numpy()
                ]
                if len(price_positions) > 0:
                    candidate_positions = price_positions
                else:
                    relaxed_filter = True
                    filter_note = (
                        f"Tidak ditemukan tenant dengan rentang harga '{rentang_harga}' "
                        f"pada kriteria tersebut. Menampilkan tenant lain yang sesuai lokasi dan aktivitas."
                    )
                    candidate_positions = base_positions
            else:
                candidate_positions = base_positions

            # 3. Kecualikan seed bila relevan (saat seed_id diberikan)
            seed_pos = None
            if seed_id is not None:
                seed_matches = np.flatnonzero(df["id"].to_numpy() == int(seed_id))
                if len(seed_matches) > 0:
                    seed_pos = int(seed_matches[0])
                    if len(candidate_positions) > 1:
                        candidate_positions = candidate_positions[
                            candidate_positions != seed_pos
                        ]

            # 4. Hitung similarity strictly pada kandidat terpilih (menggunakan df.iloc & clamp total_review >= 0)
            if seed_pos is not None:
                sim_scores = cosine_sim[seed_pos, candidate_positions]
            else:
                reviews = np.clip(
                    pd.to_numeric(
                        df.iloc[candidate_positions]["total_review"], errors="coerce"
                    )
                    .fillna(0)
                    .to_numpy(dtype=float),
                    0.0,
                    None,
                )
                weights = reviews + 1.0
                cand_vectors = weighted_features[candidate_positions]
                query_vector = np.average(cand_vectors, axis=0, weights=weights).reshape(
                    1, -1
                )
                sim_scores = cosine_similarity(cand_vectors, query_vector).ravel()

            # 5. Deterministic tie-breaking: (-similarity, -rating, -total_review, id)
            ranked_items = []
            for pos, sim in zip(candidate_positions, sim_scores):
                row = df.iloc[int(pos)]
                sim_val = float(sim) if not np.isnan(sim) else 0.0
                rating_val = float(row["rating"]) if not pd.isna(row["rating"]) else 0.0
                review_val = max(0, int(row["total_review"]))
                tenant_id = int(row["id"])
                ranked_items.append(
                    (
                        -round(sim_val, 6),
                        -rating_val,
                        -review_val,
                        tenant_id,
                        int(pos),
                        sim_val,
                    )
                )

            ranked_items.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
            top_items = ranked_items[: max(1, int(top_n))]

            selected_positions = [item[4] for item in top_items]
            selected_sims = [item[5] for item in top_items]

            cols = [c for c in TENANT_OUTPUT_COLS if c in df.columns]
            result_df = df.iloc[selected_positions][cols].copy().reset_index(drop=True)
            result_df["match_score"] = [
                round(float(np.clip(s, 0.0, 1.0)) * 100.0, 1) for s in selected_sims
            ]

            return {
                "recommendations": result_df.to_dict(orient="records"),
                "total": len(result_df),
                "relaxed_filter": relaxed_filter,
                "filter_note": filter_note,
                "applied_filters": applied_filters,
            }

    def get_similar_tenants(self, tenant_id: int, top_n: int = 4):
        """
        Kembalikan top-N tenant paling mirip berdasarkan matriks cosine_sim,
        mengecualikan tenant asal, dengan deterministic tie-breaking & match_score.
        """
        with self._lock:
            df = self.df
            cosine_sim = self.cosine_sim

            if df.empty:
                return None

            seed_matches = np.flatnonzero(df["id"].to_numpy() == int(tenant_id))
            if len(seed_matches) == 0:
                return None

            seed_pos = int(seed_matches[0])
            candidate_positions = np.flatnonzero(np.arange(len(df)) != seed_pos)
            if len(candidate_positions) == 0:
                return []

            sim_scores = cosine_sim[seed_pos, candidate_positions]
            ranked_items = []
            for pos, sim in zip(candidate_positions, sim_scores):
                row = df.iloc[int(pos)]
                sim_val = float(sim) if not np.isnan(sim) else 0.0
                rating_val = float(row["rating"]) if not pd.isna(row["rating"]) else 0.0
                review_val = max(0, int(row["total_review"]))
                tid = int(row["id"])
                ranked_items.append(
                    (
                        -round(sim_val, 6),
                        -rating_val,
                        -review_val,
                        tid,
                        int(pos),
                        sim_val,
                    )
                )

            ranked_items.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
            limit = max(1, min(int(top_n), 8))
            top_items = ranked_items[:limit]

            selected_positions = [item[4] for item in top_items]
            selected_sims = [item[5] for item in top_items]

            cols = [c for c in TENANT_OUTPUT_COLS if c in df.columns]
            result_df = df.iloc[selected_positions][cols].copy().reset_index(drop=True)
            result_df["match_score"] = [
                round(float(np.clip(s, 0.0, 1.0)) * 100.0, 1) for s in selected_sims
            ]
            return result_df.to_dict(orient="records")

    def get_model_metrics(self) -> dict:
        """Kembalikan metrik evaluasi KMeans dan status reload model secara thread-safe."""
        with self._lock:
            cache = self.cluster_cache
            eval_dict = cache.get("kmeans_eval") or {}
            popular_df = cache.get("clusters", {}).get("popular")
            new_df = cache.get("clusters", {}).get("new")

            sil = eval_dict.get("Silhouette")
            ch = eval_dict.get("Calinski-Harabasz")
            db = eval_dict.get("Davies-Bouldin")

            return {
                "silhouette_score": round(float(sil), 4) if sil is not None else None,
                "calinski_harabasz_score": round(float(ch), 2) if ch is not None else None,
                "davies_bouldin_score": round(float(db), 4) if db is not None else None,
                "popular_count": int(len(popular_df)) if popular_df is not None else 0,
                "new_count": int(len(new_df)) if new_df is not None else 0,
                "total_tenants": int(len(self.df)),
                "last_reloaded_at": self.last_reloaded_at or "-",
            }


# Singleton engine yang thread-safe
engine = RecommenderEngine()


def reload_engine(force_preprocess: bool = False):
    """Muat ulang state ML engine setelah mutasi data."""
    engine.reload(force_preprocess=force_preprocess)


def get_recommendations_by_filters(
    lokasi=None, aktivitas=None, rentang_harga=None, top_n: int = 10, seed_id=None, q=None
):
    return engine.get_recommendations_by_filters(
        lokasi=lokasi,
        aktivitas=aktivitas,
        rentang_harga=rentang_harga,
        top_n=top_n,
        seed_id=seed_id,
        q=q,
    )


def get_similar_tenants(tenant_id: int, top_n: int = 4):
    return engine.get_similar_tenants(tenant_id=tenant_id, top_n=top_n)


def run_clustering():
    return engine.get_clustering()


def get_top_recommendation(top_n: int = 10):
    return engine.get_top_recommendation(top_n=top_n)


def get_model_metrics() -> dict:
    return engine.get_model_metrics()
