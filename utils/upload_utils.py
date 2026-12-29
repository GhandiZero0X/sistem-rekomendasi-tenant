# utils/upload_utils.py
import io
import os
import re
import uuid

from PIL import Image, UnidentifiedImageError

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
ALLOWED_PIL_FORMATS = {"PNG", "JPEG", "WEBP"}
MAX_IMAGE_DIMENSION = 1600


def allowed_image_extension(filename: str) -> bool:
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_IMAGE_EXTENSIONS


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(text or "tenant").lower()).strip("-")
    return (slug[:40] or "tenant")


def save_validated_image(file_storage, brand_name: str, upload_dir: str):
    """
    Validasi biner gambar menggunakan Pillow (Image.open().verify()),
    konversi aman ke WebP dengan nama file unik (slug-uuid.webp),
    dan pastikan target path berada di dalam upload_dir.
    """
    if not file_storage or not getattr(file_storage, "filename", ""):
        return None, "File gambar wajib diunggah."

    if not allowed_image_extension(file_storage.filename):
        return None, "Format gambar tidak valid. Gunakan PNG, JPG, JPEG, atau WEBP."

    raw_bytes = file_storage.read()
    if not raw_bytes:
        return None, "File gambar kosong."

    # 1. Verifikasi integritas & jenis biner gambar
    try:
        verify_buf = io.BytesIO(raw_bytes)
        with Image.open(verify_buf) as img_check:
            img_format = (img_check.format or "").upper()
            img_check.verify()
        if img_format not in ALLOWED_PIL_FORMATS:
            return None, "Isi file bukan gambar PNG, JPEG, atau WEBP yang valid."
    except (UnidentifiedImageError, OSError, ValueError):
        return None, "File yang diunggah rusak atau bukan file gambar yang valid."

    # 2. Re-open, resize ringan jika terlalu besar, dan simpan ke .webp dengan nama unik
    abs_upload_dir = os.path.abspath(upload_dir)
    os.makedirs(abs_upload_dir, exist_ok=True)

    unique_name = f"{_slugify(brand_name)}-{uuid.uuid4().hex[:8]}.webp"
    abs_target = os.path.abspath(os.path.join(abs_upload_dir, unique_name))

    if os.path.commonpath([abs_upload_dir, abs_target]) != abs_upload_dir:
        return None, "Target path penyimpanan gambar tidak valid."

    try:
        process_buf = io.BytesIO(raw_bytes)
        with Image.open(process_buf) as img:
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
            img.thumbnail((MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION), Image.Resampling.LANCZOS)
            img.save(abs_target, format="WEBP", quality=85, method=4)
    except Exception:
        return None, "Gagal memproses dan menyimpan file gambar."

    return unique_name, None


def delete_unused_image(filename: str, upload_dir: str, remaining_filenames: set[str]):
    """Hapus file gambar lama dari upload_dir jika sudah tidak direferensikan tenant lain."""
    if not filename or filename in ("default.png", ""):
        return
    if filename in remaining_filenames:
        return
    if "/" in filename or "\\" in filename or ".." in filename:
        return

    abs_upload_dir = os.path.abspath(upload_dir)
    abs_target = os.path.abspath(os.path.join(abs_upload_dir, filename))
    if os.path.commonpath([abs_upload_dir, abs_target]) != abs_upload_dir:
        return

    if os.path.isfile(abs_target):
        try:
            os.remove(abs_target)
        except OSError:
            pass
