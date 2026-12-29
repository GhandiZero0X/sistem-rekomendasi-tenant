# utils/search_logger.py
import csv
from datetime import datetime, timezone
import os
import threading

import pandas as pd

from services.preprocessing import extract_terminal
from utils.config import get_search_logs_path

SEARCH_LOG_LOCK = threading.Lock()
SEARCH_LOG_COLUMNS = [
    "timestamp",
    "lokasi",
    "aktivitas",
    "rentang_harga",
    "result_count",
    "relaxed_filter",
]


def _norm_field(val) -> str:
    text = str(val or "").strip()
    return text if text else "-"


def _norm_lokasi(val) -> str:
    text = _norm_field(val)
    if text == "-":
        return "-"
    code = extract_terminal(text)
    return code if code != "Unknown" else text


def log_search_event(
    lokasi=None,
    aktivitas=None,
    rentang_harga=None,
    result_count: int = 0,
    relaxed_filter: bool = False,
):
    """Catat event pencarian rekomendasi ke data/search_logs.csv secara thread-safe."""
    log_path = get_search_logs_path()
    row = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "lokasi": _norm_lokasi(lokasi),
        "aktivitas": _norm_field(aktivitas),
        "rentang_harga": _norm_field(rentang_harga).lower() if rentang_harga else "-",
        "result_count": max(0, int(result_count or 0)),
        "relaxed_filter": "true" if bool(relaxed_filter) else "false",
    }

    with SEARCH_LOG_LOCK:
        os.makedirs(os.path.dirname(os.path.abspath(log_path)), exist_ok=True)
        need_header = not os.path.exists(log_path) or os.path.getsize(log_path) == 0
        with open(log_path, mode="a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=SEARCH_LOG_COLUMNS)
            if need_header:
                writer.writeheader()
            writer.writerow(row)


def get_search_demand_summary(top_n: int = 5) -> dict:
    """
    Hitung ringkasan tren pencarian penumpang:
    - Total pencarian & tingkat relaxed_filter keseluruhan
    - Top-N kombinasi filter paling sering dicari + relaxed_rate
    - Distribusi kategori aktivitas paling banyak dicari (Makanan, Belanja, Service)
    """
    log_path = get_search_logs_path()
    empty_summary = {
        "total_searches": 0,
        "overall_relaxed_rate": 0.0,
        "top_combinations": [],
        "by_aktivitas": {
            "Makanan": 0,
            "Belanja": 0,
            "Service": 0,
        },
    }

    with SEARCH_LOG_LOCK:
        if not os.path.exists(log_path) or os.path.getsize(log_path) == 0:
            return empty_summary
        try:
            df = pd.read_csv(log_path, dtype=str, keep_default_na=False)
        except Exception:
            return empty_summary

    if df.empty:
        return empty_summary

    for col in SEARCH_LOG_COLUMNS:
        if col not in df.columns:
            df[col] = "-"

    df["result_count_num"] = (
        pd.to_numeric(df["result_count"], errors="coerce").fillna(0).astype(int)
    )
    df["relaxed_bool"] = (
        df["relaxed_filter"].astype(str).str.strip().str.lower().isin({"true", "1", "yes"})
    )

    total_searches = int(len(df))
    overall_relaxed_rate = round(float(df["relaxed_bool"].mean() * 100.0), 1)

    # Komposisi pencarian per kategori aktivitas utama
    by_aktivitas = {
        "Makanan": int((df["aktivitas"] == "Makanan").sum()),
        "Belanja": int((df["aktivitas"] == "Belanja").sum()),
        "Service": int((df["aktivitas"] == "Service").sum()),
    }
    other_cnt = int((~df["aktivitas"].isin(["Makanan", "Belanja", "Service"])).sum())
    if other_cnt > 0:
        by_aktivitas["Semua / Lainnya"] = other_cnt

    # Agregasi top-N kombinasi filter
    grouped = (
        df.groupby(["lokasi", "aktivitas", "rentang_harga"], as_index=False)
        .agg(
            search_count=("timestamp", "count"),
            relaxed_count=("relaxed_bool", "sum"),
            avg_results=("result_count_num", "mean"),
        )
    )

    grouped["relaxed_rate"] = (
        (grouped["relaxed_count"] / grouped["search_count"]) * 100.0
    ).round(1)
    grouped["avg_results"] = grouped["avg_results"].round(1)

    grouped = grouped.sort_values(
        by=["search_count", "relaxed_rate", "lokasi", "aktivitas", "rentang_harga"],
        ascending=[False, False, True, True, True],
    ).head(max(1, int(top_n)))

    top_combinations = []
    for _, r in grouped.iterrows():
        top_combinations.append(
            {
                "lokasi": str(r["lokasi"]),
                "aktivitas": str(r["aktivitas"]),
                "rentang_harga": str(r["rentang_harga"]),
                "search_count": int(r["search_count"]),
                "relaxed_count": int(r["relaxed_count"]),
                "relaxed_rate": float(r["relaxed_rate"]),
                "avg_results": float(r["avg_results"]),
            }
        )

    return {
        "total_searches": total_searches,
        "overall_relaxed_rate": overall_relaxed_rate,
        "top_combinations": top_combinations,
        "by_aktivitas": by_aktivitas,
    }
