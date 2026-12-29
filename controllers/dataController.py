# controllers/dataController.py
import os
import pandas as pd
from services.preprocessing import _PREPROCESS_LOCK, atomic_write_csv, run_preprocessing
from utils.config import (
    get_preprocessed_tenant_path,
    get_raw_tenant_path,
    get_snapshot_tenant_path,
)

RAW_PATH = get_raw_tenant_path()
PREPROCESSED_PATH = get_preprocessed_tenant_path()
LAST_SNAPSHOT_PATH = get_snapshot_tenant_path()


def dataset_changed(df_raw, df_last):
    """Bandingkan apakah ada perubahan data"""
    if df_raw.shape[0] != df_last.shape[0]:
        return True

    if list(df_raw.columns) != list(df_last.columns):
        return True

    if not df_raw.equals(df_last):
        return True

    return False


def load_dataset(force_preprocess: bool = False):
    """Load dataset terbaru + auto jalankan preprocessing kalau ada perubahan."""
    raw_path = get_raw_tenant_path()
    pre_path = get_preprocessed_tenant_path()
    snap_path = get_snapshot_tenant_path()

    if not os.path.exists(raw_path):
        return pd.DataFrame(columns=[
            "id", "nama_brand", "jenis_usaha", "lokasi",
            "rating", "total_review", "rentang_harga", "gambar",
        ])

    with _PREPROCESS_LOCK:
        df_raw = pd.read_csv(raw_path)

        need_preprocess = (
            force_preprocess
            or not os.path.exists(snap_path)
            or not os.path.exists(pre_path)
        )

        if not need_preprocess:
            df_last = pd.read_csv(snap_path)
            if dataset_changed(df_raw, df_last):
                need_preprocess = True

        if need_preprocess:
            print("⚡ Data berubah atau dipaksa reload, jalankan preprocessing ulang...")
            run_preprocessing()
            atomic_write_csv(df_raw, snap_path)

        df_pre = pd.read_csv(pre_path)

    if df_pre.empty:
        return df_pre

    # Pastikan ID valid & int
    if "id" not in df_pre.columns or df_pre["id"].isna().any():
        if "id" in df_pre.columns:
            df_pre = df_pre.drop(columns=["id"])
        df_pre.insert(0, "id", range(1, len(df_pre) + 1))

    df_pre["id"] = pd.to_numeric(df_pre["id"], errors="coerce").fillna(0).astype(int)
    return df_pre.reset_index(drop=True)
