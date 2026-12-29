# utils/validators.py
import re
from services.preprocessing import normalize_location

ALLOWED_PRICE_RANGES = {"murah", "sedang", "mahal", "non_applicable"}
ALLOWED_USER_ROLES = {"admin", "superadmin"}
USERNAME_REGEX = re.compile(r"^[A-Za-z0-9@._-]{3,120}$")


def validate_tenant_payload(data: dict, partial: bool = False):
    """
    Validasi payload CRUD Tenant secara terpusat.
    Mengembalikan (cleaned_dict, None) jika valid, atau (None, error_msg) jika tidak valid.
    """
    if not isinstance(data, dict):
        return None, "Payload tenant harus berupa objek JSON/form yang valid."

    cleaned = {}

    # nama_brand
    if not partial or "nama_brand" in data:
        nama = str(data.get("nama_brand", "") or "").strip()
        if not nama:
            return None, "Nama brand wajib diisi."
        if len(nama) > 150:
            return None, "Nama brand maksimal 150 karakter."
        cleaned["nama_brand"] = nama

    # jenis_usaha
    if not partial or "jenis_usaha" in data:
        jenis = str(data.get("jenis_usaha", "") or "").strip()
        if not jenis:
            return None, "Jenis usaha wajib diisi."
        if len(jenis) > 100:
            return None, "Jenis usaha maksimal 100 karakter."
        cleaned["jenis_usaha"] = jenis

    # lokasi
    if not partial or "lokasi" in data:
        raw_lokasi = str(data.get("lokasi", "") or "").strip()
        if not raw_lokasi:
            return None, "Lokasi tenant wajib diisi."
        lokasi = normalize_location(raw_lokasi)
        if len(lokasi) > 200:
            return None, "Lokasi maksimal 200 karakter."
        cleaned["lokasi"] = lokasi

    # rating (float 0.0 - 5.0)
    if not partial or "rating" in data:
        raw_rating = data.get("rating")
        if raw_rating in (None, ""):
            if not partial:
                cleaned["rating"] = 0.0
        else:
            try:
                rating = float(raw_rating)
            except (TypeError, ValueError):
                return None, "Rating harus berupa angka desimal antara 0.0 dan 5.0."
            if rating < 0.0 or rating > 5.0:
                return None, "Rating harus berada dalam rentang 0.0 hingga 5.0."
            cleaned["rating"] = round(rating, 2)

    # total_review (int >= 0)
    if not partial or "total_review" in data:
        raw_review = data.get("total_review")
        if raw_review in (None, ""):
            if not partial:
                cleaned["total_review"] = 0
        else:
            try:
                f_val = float(raw_review)
                if not f_val.is_integer():
                    return None, "Total review harus berupa bilangan bulat >= 0."
                review = int(f_val)
            except (TypeError, ValueError):
                return None, "Total review harus berupa bilangan bulat >= 0."
            if review < 0:
                return None, "Total review tidak boleh bernilai negatif."
            cleaned["total_review"] = review

    # rentang_harga
    if not partial or "rentang_harga" in data:
        raw_harga = str(data.get("rentang_harga", "") or "").strip().lower()
        if not raw_harga:
            cleaned["rentang_harga"] = "non_applicable"
        elif raw_harga not in ALLOWED_PRICE_RANGES:
            return (
                None,
                f"Rentang harga tidak valid. Pilihan: {', '.join(sorted(ALLOWED_PRICE_RANGES))}.",
            )
        else:
            cleaned["rentang_harga"] = raw_harga

    # gambar (opsional pada partial / API)
    if "gambar" in data and data.get("gambar") not in (None, ""):
        gambar = str(data.get("gambar")).strip()
        if "/" in gambar or "\\" in gambar or ".." in gambar:
            return None, "Nama file gambar tidak valid."
        cleaned["gambar"] = gambar

    return cleaned, None


def validate_user_payload(
    data: dict,
    partial: bool = False,
    existing_usernames=None,
    current_username: str | None = None,
):
    """
    Validasi payload CRUD User secara terpusat:
    - Cek format & duplikasi username
    - Password minimal 8 karakter (wajib saat create, opsional saat update)
    - Role ketat {'admin', 'superadmin'}
    - status_approval dalam {0, 1}
    """
    if not isinstance(data, dict):
        return None, "Payload user harus berupa objek JSON/form yang valid."

    cleaned = {}
    existing_lower = {str(u).strip().lower() for u in (existing_usernames or [])}
    current_lower = (
        str(current_username).strip().lower() if current_username is not None else None
    )

    # username
    if not partial or ("username" in data and data.get("username") not in (None, "")):
        username = str(data.get("username", "") or "").strip()
        if not username:
            return None, "Username wajib diisi."
        if not USERNAME_REGEX.match(username):
            return (
                None,
                "Format username tidak valid (3-120 karakter: huruf, angka, @, ., _, -).",
            )
        if username.lower() in existing_lower and username.lower() != current_lower:
            return None, f"Username '{username}' sudah terdaftar."
        cleaned["username"] = username

    # password
    raw_password = data.get("password")
    if not partial:
        password = str(raw_password or "").strip()
        if not password:
            return None, "Password wajib diisi."
        if len(password) < 8:
            return None, "Password minimal harus 8 karakter."
        cleaned["password"] = password
    elif raw_password not in (None, ""):
        password = str(raw_password).strip()
        if password:
            if len(password) < 8:
                return None, "Password baru minimal harus 8 karakter."
            cleaned["password"] = password

    # role
    if not partial or ("role" in data and data.get("role") not in (None, "")):
        role = str(data.get("role", "admin") or "").strip().lower()
        if role not in ALLOWED_USER_ROLES:
            return None, "Role tidak valid. Hanya diperbolehkan 'admin' atau 'superadmin'."
        cleaned["role"] = role

    # status_approval
    if "status_approval" in data and data.get("status_approval") not in (None, ""):
        try:
            status_val = int(data.get("status_approval"))
        except (TypeError, ValueError):
            return None, "Status approval harus bernilai 0 atau 1."
        if status_val not in (0, 1):
            return None, "Status approval harus bernilai 0 atau 1."
        cleaned["status_approval"] = status_val
    elif not partial:
        cleaned["status_approval"] = 1

    return cleaned, None
