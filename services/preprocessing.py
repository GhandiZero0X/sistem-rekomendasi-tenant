# services/preprocessing.py
import os
import re
import sys
import tempfile
import threading

os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(max(1, (os.cpu_count() or 4) // 2)))

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import joblib
import numpy as np
import pandas as pd
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from utils.config import get_data_dir

DATA_DIR = get_data_dir()

_PREPROCESS_LOCK = threading.RLock()


def atomic_write_csv(df: pd.DataFrame, target_path: str):
    """Tulis DataFrame ke CSV secara atomik (temp file + os.replace) agar bebas race condition."""
    target_dir = os.path.dirname(os.path.abspath(target_path))
    os.makedirs(target_dir, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".csv", dir=target_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            df.to_csv(f, index=False)
        os.replace(tmp_path, target_path)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def normalize_location(lokasi) -> str:
    """Normalisasi penulisan lokasi agar konsisten saat encoding dan tampilan."""
    if lokasi is None or (isinstance(lokasi, float) and np.isnan(lokasi)):
        return ""
    text = re.sub(r"\s+", " ", str(lokasi).strip())
    if not text:
        return ""

    # Standarkan "Lobby Arrival A/B Terminal 1" -> "Arrival Lobby A/B Terminal 1"
    text = re.sub(r"(?i)^lobby\s+arrival\b", "Arrival Lobby", text)
    # Standarkan "Non-Terminal 1" / "Non  Terminal 1" -> "Non Terminal 1"
    text = re.sub(r"(?i)\bnon[\s-]+terminal\b", "Non Terminal", text)
    # Standarkan spasi setelah kata Terminal
    text = re.sub(r"(?i)\bterminal\s*(\d+)\b", r"Terminal \1", text)
    return text


def extract_terminal(lokasi) -> str:
    """
    Ekstrak kode terminal secara akurat.
    Memisahkan 'Non Terminal 1/2' (Non-T1/Non-T2) SEBELUM mencocokkan 'Terminal 1/2' (T1/T2).
    """
    if lokasi is None or (isinstance(lokasi, float) and np.isnan(lokasi)):
        return "Unknown"
    text = re.sub(r"\s+", " ", str(lokasi).strip())
    if not text:
        return "Unknown"

    # 1. Cek Non Terminal terlebih dahulu agar tidak salah cocok sebagai Terminal 1/2
    non_term_match = re.search(r"\bnon[\s-]*terminal\s*(\d+)\b", text, re.IGNORECASE)
    if non_term_match:
        return f"Non-T{non_term_match.group(1)}"

    non_t_match = re.search(r"\bnon[\s-]*t(\d+)\b", text, re.IGNORECASE)
    if non_t_match:
        return f"Non-T{non_t_match.group(1)}"

    if re.search(r"\bnon[\s-]*terminal\b", text, re.IGNORECASE):
        return "Non-Terminal"

    # 2. Baru cocokkan Terminal 1/2 atau T1/T2
    term_match = re.search(r"\bterminal\s*(\d+)\b", text, re.IGNORECASE)
    if term_match:
        return f"T{term_match.group(1)}"

    short_t_match = re.search(r"\bt(\d+)\b", text, re.IGNORECASE)
    if short_t_match:
        return f"T{short_t_match.group(1)}"

    return "Unknown"


def run_preprocessing():
    """Preprocessing dataset tenant secara thread-safe."""
    with _PREPROCESS_LOCK:
        data_dir = get_data_dir()
        raw_path = os.path.join(data_dir, "processed_tenant_data.csv")
        df = pd.read_csv(raw_path)

        expected_cols = [
            "id", "nama_brand", "jenis_usaha", "lokasi",
            "rating", "total_review", "rentang_harga", "gambar",
        ]
        for col in expected_cols:
            if col not in df.columns:
                df[col] = np.nan

        if df.empty:
            atomic_write_csv(df, os.path.join(data_dir, "tenant_preprocessed.csv"))
            np.save(
                os.path.join(data_dir, "content_features.npy"),
                np.empty((0, 0), dtype=float),
            )
            joblib.dump(None, os.path.join(data_dir, "encoder.pkl"))
            joblib.dump(None, os.path.join(data_dir, "scaler.pkl"))
            print("✅ Preprocessing selesai (dataset kosong).")
            return

        # Normalisasi & Handle Missing Values
        df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
        rating_mean = df["rating"].mean()
        df["rating"] = df["rating"].fillna(0.0 if pd.isna(rating_mean) else float(rating_mean))

        df["total_review"] = (
            pd.to_numeric(df["total_review"], errors="coerce")
            .fillna(0)
            .clip(lower=0)
            .astype(int)
        )
        df["rentang_harga"] = df["rentang_harga"].fillna("non_applicable").astype(str).str.strip()
        df.loc[df["rentang_harga"] == "", "rentang_harga"] = "non_applicable"

        df["jenis_usaha"] = df["jenis_usaha"].fillna("Unknown").astype(str).str.strip()
        df["lokasi"] = df["lokasi"].apply(normalize_location)
        df.loc[df["lokasi"] == "", "lokasi"] = "Unknown"

        # Tentukan kolom
        categorical_cols = ["jenis_usaha", "lokasi", "rentang_harga"]
        numeric_cols = ["rating", "total_review"]

        # OneHot Encode
        encoder = OneHotEncoder(sparse_output=False, handle_unknown="ignore")
        cat_encoded = encoder.fit_transform(df[categorical_cols])

        # Scale numeric
        scaler = StandardScaler()
        num_scaled = scaler.fit_transform(df[numeric_cols])

        # Gabung fitur
        content_features = np.hstack([cat_encoded, num_scaled])

        # Simpan hasil secara atomik
        atomic_write_csv(df, os.path.join(data_dir, "tenant_preprocessed.csv"))
        np.save(os.path.join(data_dir, "content_features.npy"), content_features)
        joblib.dump(encoder, os.path.join(data_dir, "encoder.pkl"))
        joblib.dump(scaler, os.path.join(data_dir, "scaler.pkl"))

        print("✅ Preprocessing otomatis selesai. Data terbaru sudah disimpan!")


if __name__ == "__main__":
    run_preprocessing()
