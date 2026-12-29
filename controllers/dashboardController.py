# controllers/dashboardController.py
import os
import pandas as pd

from controllers.algoritmaController import get_model_metrics
from services.preprocessing import extract_terminal
from utils.config import get_preprocessed_tenant_path, get_users_path
from utils.search_logger import get_search_demand_summary


def _group_aktivitas(jenis_usaha: str) -> str:
    """Kelompokkan jenis_usaha tenant ke 3 kategori pencarian penumpang utama."""
    raw = str(jenis_usaha or "").strip()
    mapping = {
        "Food & Beverage": "Makanan",
        "Lounge": "Makanan",
        "Retail": "Belanja",
        "Event & Promotion": "Belanja",
        "Services": "Service",
    }
    if raw in mapping:
        return mapping[raw]

    low = raw.lower()
    if any(k in low for k in ("food", "beverage", "makan", "minum", "cafe", "lounge")):
        return "Makanan"
    if any(k in low for k in ("retail", "event", "promo", "belanja", "toko", "shop")):
        return "Belanja"
    return "Service"


def _get_tenant_analytics() -> dict:
    """Helper terpusat untuk statistik tenant pada dashboard admin & superadmin."""
    tenant_file = get_preprocessed_tenant_path()
    empty_terminal_codes = {"T1": 0, "T2": 0, "Non-T1": 0, "Non-T2": 0}
    empty_aktivitas = {"Makanan": 0, "Belanja": 0, "Service": 0}

    if not os.path.exists(tenant_file):
        return {
            "error": "Tenant dataset not found",
            "total_tenants": 0,
            "by_jenis_usaha": {},
            "by_terminal": {},
            "by_terminal_code": empty_terminal_codes,
            "by_aktivitas_group": empty_aktivitas,
            "by_rentang_harga": {},
            "avg_rating": 0.0,
            "total_review": 0,
        }

    tenants = pd.read_csv(tenant_file)
    if tenants.empty:
        return {
            "total_tenants": 0,
            "by_jenis_usaha": {},
            "by_terminal": {},
            "by_terminal_code": empty_terminal_codes,
            "by_aktivitas_group": empty_aktivitas,
            "by_rentang_harga": {},
            "avg_rating": 0.0,
            "total_review": 0,
        }

    terminal_counts = dict(empty_terminal_codes)
    for loc in tenants["lokasi"].fillna(""):
        code = extract_terminal(loc)
        if code in terminal_counts:
            terminal_counts[code] += 1
        else:
            terminal_counts["Lainnya"] = terminal_counts.get("Lainnya", 0) + 1

    aktivitas_counts = dict(empty_aktivitas)
    for ju in tenants["jenis_usaha"].fillna(""):
        grp = _group_aktivitas(ju)
        aktivitas_counts[grp] = aktivitas_counts.get(grp, 0) + 1

    return {
        "total_tenants": int(len(tenants)),
        "by_jenis_usaha": tenants["jenis_usaha"].value_counts().to_dict(),
        "by_terminal": tenants["lokasi"].value_counts().to_dict(),
        "by_terminal_code": terminal_counts,
        "by_aktivitas_group": aktivitas_counts,
        "by_rentang_harga": tenants["rentang_harga"].value_counts().to_dict(),
        "avg_rating": round(float(tenants["rating"].mean()), 2),
        "total_review": int(tenants["total_review"].sum()),
    }


def _get_user_analytics() -> dict:
    user_file = get_users_path()
    if not os.path.exists(user_file):
        return {"error": "User dataset not found"}
    users = pd.read_csv(user_file)
    return {
        "total_users": int(len(users)),
        "approved": int((users["status_approval"] == 1).sum()),
        "pending": int((users["status_approval"] == 0).sum()),
        "by_role": users["role"].value_counts().to_dict(),
    }


def get_dashboard_analytics(is_superadmin: bool = False) -> dict:
    """Kumpulkan seluruh metrik operasional, model KMeans, dan tren pencarian."""
    payload = {
        "tenant": _get_tenant_analytics(),
        "model_metrics": get_model_metrics(),
        "search_demand": get_search_demand_summary(top_n=5),
    }
    if is_superadmin:
        payload["user"] = _get_user_analytics()
    return payload


def get_superadmin_dashboard() -> dict:
    """Get analytics untuk superadmin (tenant, model, search demand, dan users)."""
    return get_dashboard_analytics(is_superadmin=True)


def get_admin_dashboard() -> dict:
    """Get analytics untuk admin (tenant, model, dan search demand)."""
    return get_dashboard_analytics(is_superadmin=False)
