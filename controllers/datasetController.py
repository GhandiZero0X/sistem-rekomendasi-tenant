# controllers/datasetController.py
import io
import os
import pandas as pd
from flask import Response, send_file

from services.preprocessing import _PREPROCESS_LOCK, atomic_write_csv
from utils.config import get_raw_tenant_path, get_upload_dir
from utils.upload_utils import delete_unused_image
from utils.validators import validate_tenant_payload

TENANT_COLUMNS = [
    "id",
    "nama_brand",
    "jenis_usaha",
    "lokasi",
    "rating",
    "total_review",
    "rentang_harga",
    "gambar",
]


def _sync_ml_engine():
    """Sinkronkan preprocessing dan state in-memory RecommenderEngine setelah mutasi CRUD."""
    from controllers.algoritmaController import reload_engine

    reload_engine(force_preprocess=True)


# Get all tenants
def get_all_tenants():
    """Menampilkan semua tenant."""
    raw_path = get_raw_tenant_path()
    if not os.path.exists(raw_path):
        return []
    df = pd.read_csv(raw_path)
    return df.to_dict(orient="records")


# Get tenant by ID
def get_tenant_by_id(tenant_id: int):
    """Menampilkan satu tenant berdasarkan ID."""
    raw_path = get_raw_tenant_path()
    if not os.path.exists(raw_path):
        return {"error": "Dataset tidak ditemukan."}
    df = pd.read_csv(raw_path)
    tenant = df[df["id"].astype(int) == tenant_id]
    if tenant.empty:
        return {"error": f"Tenant dengan id {tenant_id} tidak ditemukan."}
    return tenant.to_dict(orient="records")[0]


# Add tenant
def add_tenant(tenant_data: dict):
    cleaned, err = validate_tenant_payload(tenant_data, partial=False)
    if err:
        return {"error": err}

    if "gambar" not in cleaned or not cleaned["gambar"]:
        cleaned["gambar"] = "default.png"

    raw_path = get_raw_tenant_path()
    with _PREPROCESS_LOCK:
        df = (
            pd.read_csv(raw_path)
            if os.path.exists(raw_path)
            else pd.DataFrame(columns=TENANT_COLUMNS)
        )
        next_id = 1 if df.empty else int(df["id"].max()) + 1
        cleaned["id"] = int(next_id)

        df = pd.concat([df, pd.DataFrame([cleaned])], ignore_index=True)
        atomic_write_csv(df, raw_path)
        _sync_ml_engine()

    return {
        "success": f"Tenant baru dengan id {next_id} berhasil ditambahkan.",
        "id": int(next_id),
    }


# Add tenant batch
def add_batch_tenants(tenants_data: list):
    """Tambah banyak tenant sekaligus."""
    if not tenants_data or not isinstance(tenants_data, list):
        return {"error": "Input harus berupa list of tenant data."}

    validated_rows = []
    for idx, tenant in enumerate(tenants_data, start=1):
        cleaned, err = validate_tenant_payload(tenant, partial=False)
        if err:
            return {"error": f"Baris ke-{idx}: {err}"}
        if "gambar" not in cleaned or not cleaned["gambar"]:
            cleaned["gambar"] = "default.png"
        validated_rows.append(cleaned)

    raw_path = get_raw_tenant_path()
    with _PREPROCESS_LOCK:
        df = (
            pd.read_csv(raw_path)
            if os.path.exists(raw_path)
            else pd.DataFrame(columns=TENANT_COLUMNS)
        )
        next_id = 1 if df.empty else int(df["id"].max()) + 1

        for i, row in enumerate(validated_rows):
            row["id"] = int(next_id + i)

        new_df = pd.DataFrame(validated_rows)
        df = pd.concat([df, new_df], ignore_index=True)
        atomic_write_csv(df, raw_path)
        _sync_ml_engine()

    return {"success": f"{len(validated_rows)} tenant berhasil ditambahkan."}


# Update tenant
def update_tenant(tenant_id: int, update_data: dict):
    """Merubah data tenant berdasarkan ID."""
    raw_path = get_raw_tenant_path()
    if not os.path.exists(raw_path):
        return {"error": "Dataset tidak ditemukan."}

    cleaned, err = validate_tenant_payload(update_data, partial=True)
    if err:
        return {"error": err}

    old_image = None
    remaining_images = set()

    with _PREPROCESS_LOCK:
        df = pd.read_csv(raw_path)

        if tenant_id not in df["id"].astype(int).values:
            return {"error": f"Tenant dengan id {tenant_id} tidak ditemukan."}

        mask = df["id"].astype(int) == tenant_id
        if "gambar" in cleaned and "gambar" in df.columns:
            current_img = str(df.loc[mask, "gambar"].iloc[0] or "").strip()
            if current_img and current_img != cleaned["gambar"]:
                old_image = current_img

        for key, value in cleaned.items():
            if key in df.columns and key != "id" and value is not None:
                df.loc[mask, key] = value

        if old_image and "gambar" in df.columns:
            remaining_images = set(df["gambar"].dropna().astype(str).str.strip().tolist())

        atomic_write_csv(df, raw_path)
        _sync_ml_engine()

    if old_image:
        delete_unused_image(old_image, get_upload_dir(), remaining_images)

    return {"success": f"Tenant dengan id {tenant_id} berhasil diperbarui."}


# Hapus tenant berdasarkan ID
def delete_tenant(tenant_id: int):
    """Hapus tenant berdasarkan ID dan bersihkan gambar yang tidak terpakai."""
    raw_path = get_raw_tenant_path()
    if not os.path.exists(raw_path):
        return {"error": "Dataset tidak ditemukan."}

    removed_images = []
    remaining_images = set()

    with _PREPROCESS_LOCK:
        df = pd.read_csv(raw_path)

        if "id" not in df.columns:
            return {"error": "Kolom 'id' tidak ada di dataset."}

        if tenant_id not in df["id"].astype(int).values:
            return {"error": f"Tenant dengan id {tenant_id} tidak ditemukan."}

        if "gambar" in df.columns:
            removed_images = (
                df.loc[df["id"].astype(int) == tenant_id, "gambar"]
                .dropna()
                .astype(str)
                .str.strip()
                .tolist()
            )

        df = df[df["id"].astype(int) != tenant_id]

        if "id" in df.columns:
            df = df.drop(columns=["id"])
        df = df.reset_index(drop=True)
        df.insert(0, "id", range(1, len(df) + 1))
        df["id"] = df["id"].astype(int)

        if "gambar" in df.columns:
            remaining_images = set(df["gambar"].dropna().astype(str).str.strip().tolist())

        atomic_write_csv(df, raw_path)
        _sync_ml_engine()

    upload_dir = get_upload_dir()
    for img in removed_images:
        delete_unused_image(img, upload_dir, remaining_images)

    return {"success": f"Tenant dengan id {tenant_id} berhasil dihapus."}


# Hapus tenant berdasarkan list of ID
def delete_batch_tenants(tenant_ids: list):
    """Hapus banyak tenant berdasarkan list of ID dan bersihkan gambar tidak terpakai."""
    raw_path = get_raw_tenant_path()
    if not os.path.exists(raw_path):
        return {"error": "Dataset tidak ditemukan."}

    if not tenant_ids or not isinstance(tenant_ids, list):
        return {"error": "Input harus berupa list of tenant IDs."}

    try:
        parsed_ids = [int(tid) for tid in tenant_ids]
    except (TypeError, ValueError):
        return {"error": "Seluruh ID tenant harus berupa angka."}

    removed_images = []
    remaining_images = set()

    with _PREPROCESS_LOCK:
        df = pd.read_csv(raw_path)

        if "id" not in df.columns:
            return {"error": "Kolom 'id' tidak ada di dataset."}

        existing_ids = set(df["id"].astype(int).tolist())
        invalid_ids = [tid for tid in parsed_ids if tid not in existing_ids]
        if invalid_ids:
            return {"error": f"Tenant dengan id {invalid_ids} tidak ditemukan."}

        if "gambar" in df.columns:
            removed_images = (
                df.loc[df["id"].astype(int).isin(parsed_ids), "gambar"]
                .dropna()
                .astype(str)
                .str.strip()
                .tolist()
            )

        df = df[~df["id"].astype(int).isin(parsed_ids)]

        if "id" in df.columns:
            df = df.drop(columns=["id"])
        df = df.reset_index(drop=True)
        df.insert(0, "id", range(1, len(df) + 1))
        df["id"] = df["id"].astype(int)

        if "gambar" in df.columns:
            remaining_images = set(df["gambar"].dropna().astype(str).str.strip().tolist())

        atomic_write_csv(df, raw_path)
        _sync_ml_engine()

    upload_dir = get_upload_dir()
    for img in removed_images:
        delete_unused_image(img, upload_dir, remaining_images)

    return {"success": f"{len(parsed_ids)} tenant berhasil dihapus."}


# Download dataset dalam format CSV
def download_dataset_csv():
    """Download dataset dalam format CSV."""
    raw_path = get_raw_tenant_path()
    if not os.path.exists(raw_path):
        return {"error": "Dataset tidak ditemukan."}, 404

    df = pd.read_csv(raw_path)

    csv_buffer = io.StringIO()
    df.to_csv(csv_buffer, index=False)
    csv_buffer.seek(0)

    return Response(
        csv_buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=tenant_dataset.csv"},
    )


# Download dataset dalam format Excel (openpyxl)
def download_dataset_excel():
    """Download dataset dalam format Excel (.xlsx) menggunakan openpyxl."""
    raw_path = get_raw_tenant_path()
    if not os.path.exists(raw_path):
        return {"error": "Dataset tidak ditemukan."}, 404

    df = pd.read_csv(raw_path).fillna("")

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Tenant Data")
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name="tenant_dataset.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
