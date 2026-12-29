# controllers/dashboardController.py
import os
import pandas as pd

from utils.config import get_preprocessed_tenant_path, get_users_path


def _get_tenant_analytics() -> dict:
    """Helper terpusat untuk statistik tenant pada dashboard admin & superadmin."""
    tenant_file = get_preprocessed_tenant_path()
    if not os.path.exists(tenant_file):
        return {"error": "Tenant dataset not found"}

    tenants = pd.read_csv(tenant_file)
    if tenants.empty:
        return {
            "total_tenants": 0,
            "by_jenis_usaha": {},
            "by_terminal": {},
            "by_rentang_harga": {},
            "avg_rating": 0.0,
            "total_review": 0,
        }

    return {
        "total_tenants": int(len(tenants)),
        "by_jenis_usaha": tenants["jenis_usaha"].value_counts().to_dict(),
        "by_terminal": tenants["lokasi"].value_counts().to_dict(),
        "by_rentang_harga": tenants["rentang_harga"].value_counts().to_dict(),
        "avg_rating": round(float(tenants["rating"].mean()), 2),
        "total_review": int(tenants["total_review"].sum()),
    }


def get_superadmin_dashboard() -> dict:
    """Get analytics untuk superadmin (tenant dan users)."""
    result = {"tenant": _get_tenant_analytics()}

    user_file = get_users_path()
    if os.path.exists(user_file):
        users = pd.read_csv(user_file)
        result["user"] = {
            "total_users": int(len(users)),
            "approved": int((users["status_approval"] == 1).sum()),
            "pending": int((users["status_approval"] == 0).sum()),
            "by_role": users["role"].value_counts().to_dict(),
        }
    else:
        result["user"] = {"error": "User dataset not found"}

    return result


def get_admin_dashboard() -> dict:
    """Get analytics untuk admin (tenant only)."""
    return {"tenant": _get_tenant_analytics()}
