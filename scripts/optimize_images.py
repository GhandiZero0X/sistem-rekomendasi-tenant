# scripts/optimize_images.py
"""
Utilitas optimasi gambar tenant & aset statis menggunakan Pillow.
Mengompres gambar > 150 KB in-place tanpa mengubah nama file sehingga referensi CSV tetap valid.
"""
import io
import os
import sys

from PIL import Image

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TENANT_IMG_DIR = os.path.join(BASE_DIR, "static", "images", "tenant")
LOGO_FILES = [
    os.path.join(BASE_DIR, "static", "images", "logo-navbar.png"),
    os.path.join(BASE_DIR, "static", "images", "logo_footer.png"),
    os.path.join(BASE_DIR, "static", "images", "logo.png"),
]

SIZE_THRESHOLD_BYTES = 150 * 1024  # 150 KB
MAX_TENANT_DIM = 960
MAX_LOGO_DIM = 512


def optimize_single_image(path: str, max_dim: int = MAX_TENANT_DIM) -> tuple[int, int, bool]:
    orig_size = os.path.getsize(path)
    if orig_size <= SIZE_THRESHOLD_BYTES:
        return orig_size, orig_size, False

    ext = os.path.splitext(path)[1].lower()
    with Image.open(path) as img:
        img.load()
        working = img.copy()

    working.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

    best_bytes = None
    if ext == ".webp":
        if working.mode not in ("RGB", "RGBA"):
            working = working.convert("RGBA" if "A" in working.getbands() else "RGB")
        for quality in (80, 72, 64):
            buf = io.BytesIO()
            working.save(buf, format="WEBP", quality=quality, method=6)
            candidate = buf.getvalue()
            best_bytes = candidate
            if len(candidate) <= SIZE_THRESHOLD_BYTES:
                break
    elif ext in (".jpg", ".jpeg"):
        if working.mode != "RGB":
            working = working.convert("RGB")
        for quality in (80, 72, 64):
            buf = io.BytesIO()
            working.save(buf, format="JPEG", quality=quality, optimize=True, progressive=True)
            candidate = buf.getvalue()
            best_bytes = candidate
            if len(candidate) <= SIZE_THRESHOLD_BYTES:
                break
    elif ext == ".png":
        buf = io.BytesIO()
        working.save(buf, format="PNG", optimize=True, compress_level=9)
        best_bytes = buf.getvalue()
    else:
        return orig_size, orig_size, False

    if best_bytes and len(best_bytes) < orig_size:
        tmp_path = path + ".opt_tmp"
        with open(tmp_path, "wb") as f:
            f.write(best_bytes)
        os.replace(tmp_path, path)
        return orig_size, len(best_bytes), True

    return orig_size, orig_size, False


def main():
    if not os.path.isdir(TENANT_IMG_DIR):
        print(f"Direktori tidak ditemukan: {TENANT_IMG_DIR}")
        sys.exit(1)

    total_before = 0
    total_after = 0
    optimized_count = 0
    remaining_over = 0

    for fname in sorted(os.listdir(TENANT_IMG_DIR)):
        fpath = os.path.join(TENANT_IMG_DIR, fname)
        if not os.path.isfile(fpath):
            continue
        before, after, changed = optimize_single_image(fpath, MAX_TENANT_DIM)
        total_before += before
        total_after += after
        if changed:
            optimized_count += 1
        if after > SIZE_THRESHOLD_BYTES:
            remaining_over += 1

    print(
        f"Tenant images optimized: {optimized_count} files | "
        f"Before: {total_before / (1024 * 1024):.2f} MB -> "
        f"After: {total_after / (1024 * 1024):.2f} MB "
        f"(saved {(total_before - total_after) / (1024 * 1024):.2f} MB) | "
        f"Still >150KB: {remaining_over}"
    )

    logo_before = 0
    logo_after = 0
    for lpath in LOGO_FILES:
        if os.path.isfile(lpath):
            b, a, changed = optimize_single_image(lpath, MAX_LOGO_DIM)
            logo_before += b
            logo_after += a
            print(
                f"Logo {os.path.basename(lpath)}: {b / 1024:.1f} KB -> {a / 1024:.1f} KB "
                f"({'optimized' if changed else 'unchanged'})"
            )
    print(
        f"Logos total: {logo_before / (1024 * 1024):.2f} MB -> {logo_after / (1024 * 1024):.2f} MB"
    )


if __name__ == "__main__":
    main()
