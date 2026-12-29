<div align="center">

<img src="static/images/logo-navbar.png" alt="InJourney Airports — Juanda Tenant Rekomendasi" height="64" />

# Juanda Tenant Rekomendasi (JTR)

**Sistem rekomendasi & direktori komersial tenant Bandar Udara Internasional Juanda (InJourney Airports) berbasis Flask, Weighted Content-Based Filtering, dan KMeans Clustering.**

[![CI](https://github.com/GhandiZero0X/sistem-rekomendasi-tenant/actions/workflows/ci.yml/badge.svg)](https://github.com/GhandiZero0X/sistem-rekomendasi-tenant/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-0B3C74?logo=python&logoColor=white)](https://www.python.org/)
[![Flask 3](https://img.shields.io/badge/Flask-3.0-0369A1?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![Scikit-Learn](https://img.shields.io/badge/Scikit--Learn-1.5-0F766E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![Security Hardened](https://img.shields.io/badge/Security-CSRF%20%C2%B7%20CSP%20%C2%B7%20Rate--Limit-047857)](#security--privacy-notes)
[![Bilingual](https://img.shields.io/badge/Language-ID%20%7C%20EN-0EA5A4)](#api--route-reference)
[![License](https://img.shields.io/badge/License-MIT-475569)](LICENSE)

<p>
  <a href="#visual-walkthrough">Visual Walkthrough</a> ·
  <a href="#overview">Overview</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#ml-architecture">ML Architecture</a> ·
  <a href="#api--route-reference">API Reference</a> ·
  <a href="#configuration-env">Configuration</a> ·
  <a href="#running-tests">Running Tests</a> ·
  <a href="#troubleshooting">Troubleshooting</a>
</p>

</div>

---

## Visual Walkthrough

<table>
  <thead>
    <tr>
      <th width="33%">1. Pencarian &amp; Match Score Publik</th>
      <th width="33%">2. Detail Tenant, Tenant Serupa &amp; Bandingkan</th>
      <th width="33%">3. Dashboard Analitik &amp; Evaluasi KMeans</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>
        <img src="docs/media/demo-recommendation.webp" alt="Halaman publik pencarian rekomendasi dan hasil match score" />
      </td>
      <td>
        <img src="docs/media/demo-compare-detail.webp" alt="Modal detail tenant dengan bagian Tenant Serupa dan Bandingkan" />
      </td>
      <td>
        <img src="docs/media/demo-admin-dashboard.webp" alt="Dashboard admin dengan grafik terminal, komposisi usaha, tren pencarian, dan metrik KMeans" />
      </td>
    </tr>
    <tr>
      <td>
        Penumpang memfilter berdasarkan <strong>Terminal</strong> (<code>T1</code>, <code>T2</code>, <code>Non-T1</code>, <code>Non-T2</code>), <strong>Aktivitas</strong>, <strong>Rentang Harga</strong>, atau kata kunci real-time, lengkap dengan <em>active filter chips</em> dan skor kecocokan (<code>match_score</code>).
      </td>
      <td>
        Modal detail menampilkan foto tenant, indikator kecocokan, atribut usaha, rekomendasi <strong>Tenant Serupa</strong> berbasis matriks <em>cosine similarity</em>, serta dukungan pilih hingga 3 tenant untuk dibandingkan berdampingan.
      </td>
      <td>
        Panel pengelola menyajikan grafik lokal SVG/CSS (tanpa CDN luar), ringkasan <strong>Top 5 Tren Pencarian Penumpang</strong> beserta indikator <code>relaxed_filter</code>, dan skor evaluasi <strong>KMeans</strong> real-time.
      </td>
    </tr>
  </tbody>
</table>

---

## Overview

Bandar Udara Internasional Juanda melayani ratusan gerai komersial yang tersebar di **Terminal 1**, **Terminal 2**, **Non Terminal 1**, dan **Non Terminal 2**. **Juanda Tenant Rekomendasi (JTR)** membantu penumpang menemukan restoran, ritel, lounge, maupun layanan yang sesuai dengan lokasi terminal, kebutuhan aktivitas, dan anggaran — sekaligus memberi pengelola bandara panel analitik komersial untuk memantau persebaran tenant dan permintaan penumpang yang belum terpenuhi.

### Architecture at a Glance

| Komponen | Modul Utama | Tanggung Jawab |
| :--- | :--- | :--- |
| **ML Recommender Engine** | `controllers/algoritmaController.py`, `services/preprocessing.py` | `RecommenderEngine` thread-safe (`threading.RLock`), Weighted Content-Based Filtering, Similar Tenants, KMeans cache (`popular` vs `new`), dan live reload setelah mutasi CRUD. |
| **Web SSR & REST API v1** | `routes/routes.py`, `app.py`, `wsgi.py` | Pemisahan rute web Jinja2 SSR, `/health`, API publik `/api/v1/...`, bilingual switcher (`translations/id.json`, `translations/en.json`), dan entry point produksi Gunicorn. |
| **Security & Auth Layer** | `extensions.py`, `middlewares/auth_middleware.py`, `utils/jwt_utils.py`, `utils/upload_utils.py` | Bcrypt + JWT (HS256) via cookie `HttpOnly` + `SameSite=Lax`, CSRF (`Flask-WTF`), Rate Limiting (`Flask-Limiter`), CSP & HTTP headers (`Flask-Talisman`), dan validasi biner gambar (`Pillow`). |
| **Data, CRUD & Export** | `controllers/datasetController.py`, `controllers/userController.py`, `utils/validators.py` | Validasi payload terpusat, *atomic CSV write* (`tempfile` + `os.replace`), pembersihan gambar orphan, serta ekspor CSV & Excel (`.xlsx`) terstandarisasi via `openpyxl`. |
| **Commercial Analytics** | `controllers/dashboardController.py`, `utils/search_logger.py`, `static/js/admin-charts.js` | Pencatatan tren pencarian ke `data/search_logs.csv`, deteksi *unmet demand* (`relaxed_filter`), evaluasi KMeans, dan visualisasi grafik lokal SVG/CSS bebas CDN. |
| **Testing & CI Pipeline** | `tests/`, `pytest.ini`, `.github/workflows/ci.yml` | 36 automated tests terisolasi dengan `tmp_path` (tidak menyentuh `data/` lokal) yang berjalan otomatis pada setiap `push` dan `pull_request` di Python 3.12. |

---

## ML Architecture

1. **Normalisasi Lokasi & Parser Terminal (`services/preprocessing.py`)**
   - `normalize_location()` menstandarkan variasi penulisan seperti `Lobby Arrival A Terminal 1` → `Arrival Lobby A Terminal 1` dan `Non-Terminal 2` → `Non Terminal 2`.
   - `extract_terminal()` mengevaluasi pola `Non Terminal 1/2` (`Non-T1`, `Non-T2`) **sebelum** mencocokkan `Terminal 1/2` (`T1`, `T2`), sehingga area non-terminal tidak pernah terklasifikasi sebagai terminal utama.

2. **Weighted Content-Based Filtering (`controllers/algoritmaController.py`)**
   - Fitur kategorikal (`jenis_usaha`, `lokasi`, `rentang_harga`) di-encode menggunakan `OneHotEncoder`, sedangkan fitur numerik (`rating`, `total_review`) dinormalisasi dengan `StandardScaler`.
   - Pembobotan fitur (`WEIGHT_MAPPING`):

   | Fitur | Bobot |
   | :--- | :---: |
   | `jenis_usaha` | `2.0` |
   | `rating` | `2.0` |
   | `lokasi` | `1.5` |
   | `total_review` | `1.5` |
   | `rentang_harga` | `1.0` |

   - Rekomendasi menerapkan filter ketat `lokasi`, `aktivitas`, dan kata kunci `q`, peringkat deterministik `(-similarity, -rating, -total_review, id)`, skor kecocokan `match_score` (`0–100%`), serta fallback eksplisit untuk `rentang_harga` (`relaxed_filter: true` + `filter_note`) jika kombinasi harga belum tersedia.

3. **KMeans Clustering & Live Reload**
   - `KMeans(n_clusters=2, random_state=0, n_init=50)` dijalankan terhadap `(rating, log1p(total_review))` sekali saat startup/reload lalu di-cache di `RecommenderEngine`.
   - Label semantik `popular` vs `new` ditetapkan secara deterministik dari rata-rata `total_review` tiap cluster (bukan ID cluster statis).
   - Metrik evaluasi (`Silhouette`, `Calinski-Harabasz`, `Davies-Bouldin`, jumlah anggota tiap cluster, dan waktu reload WIB) diekspos langsung ke dashboard pengelola.

---

## Quick Start

### Stage A — Localhost Quick Start (Windows PowerShell & Linux/macOS)

1. **Clone repositori & aktifkan virtual environment**

   ```powershell
   # Windows (PowerShell)
   git clone https://github.com/GhandiZero0X/sistem-rekomendasi-tenant.git
   cd sistem-rekomendasi-tenant
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   ```bash
   # Linux / macOS
   git clone https://github.com/GhandiZero0X/sistem-rekomendasi-tenant.git
   cd sistem-rekomendasi-tenant
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Instal dependensi Python**

   ```bash
   pip install -r requirements.txt
   # Opsional untuk menjalankan automated tests:
   pip install -r requirements-dev.txt
   ```

3. **Konfigurasi `.env` & generate secret key (`>= 32` karakter)**

   ```powershell
   # Windows PowerShell
   Copy-Item .env.example .env
   python services/keysecrets.py
   ```

   ```bash
   # Linux / macOS
   cp .env.example .env
   python services/keysecrets.py
   ```

   Salin nilai `FLASK_SECRET_KEY` dan `JWT_SECRET_KEY` yang dihasilkan ke file `.env`.

4. **Inisialisasi akun Superadmin awal (`data/users.csv`)**

   Isi `INIT_SUPERADMIN_EMAIL` dan `INIT_SUPERADMIN_PASSWORD` (minimal 8 karakter) di `.env`, lalu jalankan:

   ```bash
   python services/init_admin.py
   ```

   > `init_admin.py` dilengkapi proteksi *guard* sehingga tidak akan menimpa `data/users.csv` apabila file sudah ada.

5. **Bangun artefak preprocessing ML (opsional; otomatis dijalankan saat startup bila belum ada)**

   ```bash
   python services/preprocessing.py
   ```

6. **Jalankan server pengembangan lokal**

   ```bash
   python app.py
   ```

   - **Halaman Publik:** `http://127.0.0.1:5000/`
   - **Health Check:** `http://127.0.0.1:5000/health`
   - **Login Admin / Superadmin:** `http://127.0.0.1:5000/login`

---

### Stage B — Production Deployment (Linux / PaaS / Container)

1. Set environment variable produksi pada platform deploy (Railway, Render, Fly.io, VPS, atau Docker):
   - `FLASK_ENV=production` *(mengaktifkan `SESSION_COOKIE_SECURE=True`, HSTS, dan `force_https` via Flask-Talisman)*
   - `FLASK_DEBUG=False`
   - `ENABLE_FILE_WATCHER=False` *(mencegah konflik multi-worker)*
   - Rotasi `FLASK_SECRET_KEY` & `JWT_SECRET_KEY` baru minimal 32 karakter
   - Arahkan `DATA_DIR` dan `UPLOAD_DIR` ke **persistent volume** agar perubahan dataset CSV, log pencarian, dan unggahan gambar tenant tidak hilang saat container restart.
2. Jalankan via `wsgi.py` / `Procfile`:

   ```bash
   gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60
   ```

3. *(Opsional)* Kompresi aset gambar tenant `> 150 KB` sebelum deploy menggunakan utilitas bawaan:

   ```bash
   python scripts/optimize_images.py
   ```

---

## API & Route Reference

### Web SSR & Health Check

| Method | Endpoint | Akses | Deskripsi |
| :---: | :--- | :--- | :--- |
| `GET` | `/` | Publik | Halaman utama rekomendasi, pencarian real-time, perbandingan tenant, dan bilingual `ID \| EN`. |
| `GET` | `/health` | Publik | Liveness/readiness check (`status`, `tenants_loaded`, `clusters_ready`). |
| `GET` / `POST` | `/login` | Publik | Login admin/superadmin (dilindungi rate limit `5/menit` & CSRF). |
| `POST` | `/logout` | Terautentikasi | Menghapus sesi login secara aman (wajib CSRF token). |
| `GET` / `POST` | `/register` | Publik | Pendaftaran akun admin baru (`status_approval=0` hingga disetujui superadmin). |
| `GET` | `/dashboard` | Admin, Superadmin | Dashboard KPI, 3 grafik lokal, Top 5 tren pencarian, evaluasi KMeans, dan tenant unggulan. |
| `GET` | `/dashboardTenant` | Admin, Superadmin | Manajemen direktori tenant (pencarian, filter terminal/kategori/harga, ekspor). |
| `GET` / `POST` | `/addTenant`, `/editTenant` | Admin, Superadmin | Formulir tambah/ubah tenant dengan validasi & upload gambar `.webp`. |
| `GET` | `/dashboardUser` | Superadmin | Manajemen akun admin & approval pengguna. |
| `GET` / `POST` | `/addUser`, `/editUser` | Superadmin | Formulir tambah/ubah akun pengguna. |

### Public API v1

| Method | Endpoint | Alias | Deskripsi |
| :---: | :--- | :--- | :--- |
| `GET` | `/api/v1/recommendations` | `/recommend` | Rekomendasi CBF berdasarkan query `lokasi`, `aktivitas`, `harga`, dan/atau `q`; mencatat log ke `search_logs.csv`. |
| `GET` | `/api/v1/tenants/public` | — | Daftar tenant terpaginasi (`?section=popular\|new&page=1&per_page=8`) untuk *on-demand loading*. |
| `GET` | `/api/v1/tenants/<id>/similar` | — | Mengembalikan 3–4 tenant paling mirip berdasarkan matriks `cosine_sim` (`?limit=4`). |
| `GET` | `/api/v1/tenants/top` | `/toptenants` | Top 10 tenant dengan rating & ulasan tertinggi. |
| `GET` | `/api/v1/clustering` | `/clustering` | Hasil cluster `popular` & `new` beserta metrik evaluasi KMeans. |
| `POST` | `/api/v1/lang` | — | Mengubah preferensi bahasa publik (`{"lang": "id" \| "en"}`) via session & cookie `jtr_lang`. |

### Auth & Admin API v1

| Method | Endpoint | Peran | Deskripsi |
| :---: | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/login` | Publik | Autentikasi JSON & pembuatan JWT (`5 per minute`). |
| `POST` | `/api/v1/auth/register` | Publik | Registrasi JSON akun admin baru (`5 per minute`). |
| `PUT` | `/api/v1/auth/approve/<id>` | Superadmin | Menyetujui akun admin yang menunggu approval. |
| `GET` | `/api/v1/admin/stats` | Admin, Superadmin | Analitik tenant, metrik model KMeans, tren pencarian *(+ statistik user khusus superadmin)*. Alias: `/admin`. |
| `GET` / `POST` | `/api/v1/tenants` | Admin, Superadmin | Daftar seluruh tenant / tambah tenant baru (otomatis reload ML engine). |
| `GET` / `PUT` / `DELETE` | `/api/v1/tenants/<id>` | Admin, Superadmin | Detail, ubah, atau hapus tenant berdasarkan ID. |
| `POST` / `DELETE` | `/api/v1/tenants/batch` | Admin, Superadmin | Tambah atau hapus banyak tenant sekaligus. |
| `GET` | `/api/v1/tenants/export/csv`, `/api/v1/tenants/export/excel` | Admin, Superadmin | Ekspor dataset tenant ke CSV atau Excel (`.xlsx` via `openpyxl`). Alias: `/download/csv`, `/download/excel`. |
| `GET` / `POST` | `/api/v1/users` | Superadmin | Daftar seluruh user *(tanpa kolom password)* / tambah user baru. |
| `GET` / `PUT` / `DELETE` | `/api/v1/users/<id>` | Superadmin | Detail, ubah, atau nonaktifkan user (`status_approval=0`). |
| `POST` / `DELETE` | `/api/v1/users/batch` | Superadmin | Tambah atau nonaktifkan banyak user sekaligus. |
| `GET` | `/api/v1/users/export/csv`, `/api/v1/users/export/excel` | Superadmin | Ekspor daftar user *(tanpa kolom password)* ke CSV / `.xlsx`. Alias: `/download/users/csv`, `/download/users/excel`. |

---

## Configuration (`.env`)

<details>
<summary><strong>Lihat daftar lengkap variabel environment (12 variabel)</strong></summary>

| Variabel | Wajib | Default | Fungsi |
| :--- | :---: | :--- | :--- |
| `FLASK_SECRET_KEY` | Ya | *(kosong)* | Kunci enkripsi session & CSRF Flask (minimal 32 karakter; *fail-fast* saat startup jika kosong/pendek). |
| `JWT_SECRET_KEY` | Ya | *(kosong)* | Kunci penandatanganan token JWT HS256 (minimal 32 karakter; *fail-fast* saat startup). |
| `HOST` | Tidak | `127.0.0.1` | Host bind saat menjalankan `python app.py`. |
| `PORT` | Tidak | `5000` | Port HTTP saat menjalankan `python app.py` maupun `Procfile` (`$PORT`). |
| `FLASK_ENV` | Tidak | `development` | Set ke `production` untuk mengaktifkan HTTPS redirect, HSTS, dan `SESSION_COOKIE_SECURE=True`. |
| `FLASK_DEBUG` | Tidak | `False` | Mode debug Flask (selalu `False` di produksi). |
| `ENABLE_FILE_WATCHER` | Tidak | `False` | Aktifkan `services/watcher.py` secara opt-in (`true`) untuk memantau perubahan CSV eksternal di dev lokal. |
| `DATA_DIR` | Tidak | `data` | Direktori penyimpanan CSV dataset, artefak ML (`.npy`, `.pkl`), `users.csv`, dan `search_logs.csv`. |
| `UPLOAD_DIR` | Tidak | `static/images/tenant` | Direktori penyimpanan gambar tenant hasil unggahan WebP. |
| `INIT_SUPERADMIN_EMAIL` | Opsional | *(kosong)* | Username/email akun superadmin awal yang dibaca oleh `services/init_admin.py`. |
| `INIT_SUPERADMIN_PASSWORD` | Opsional | *(kosong)* | Password superadmin awal (min. 8 karakter) untuk `services/init_admin.py`. |
| `LOKY_MAX_CPU_COUNT` | Tidak | `cpu_count // 2` | Otomatis di-set oleh `app.py`, `algoritmaController.py`, dan `preprocessing.py` untuk mencegah warning `wmic` di Windows. |

</details>

---

## Project Structure

```text
sistem-rekomendasi-tenant/
├── .github/
│   └── workflows/
│       └── ci.yml                 # GitHub Actions CI (Python 3.12, compileall & pytest)
├── controllers/
│   ├── algoritmaController.py     # RecommenderEngine, CBF, Similar Tenants, KMeans cache & metrics
│   ├── authController.py          # Register, Login (anti-enumeration), Approve, Logout
│   ├── dashboardController.py     # Analitik komersial terminal, kategori, KMeans & search demand
│   ├── dataController.py          # Deteksi perubahan dataset & trigger preprocessing otomatis
│   ├── datasetController.py       # CRUD tenant (atomic CSV + sync engine) & ekspor openpyxl
│   └── userController.py          # CRUD user (tanpa expose password) & ekspor openpyxl
├── data/
│   └── processed_tenant_data.csv  # Dataset dasar tenant (artefak ter-generate & users.csv di-gitignore)
├── docs/
│   └── media/                     # Aset WebP 1280x800 untuk Visual Walkthrough
├── middlewares/
│   └── auth_middleware.py         # @token_required & @role_required (JSON API vs HTML 403)
├── routes/
│   └── routes.py                  # Rute Web SSR, /health, dan REST API /api/v1/...
├── scripts/
│   └── optimize_images.py         # Utilitas kompresi gambar tenant & logo (> 150 KB) via Pillow
├── services/
│   ├── init_admin.py              # Inisialisasi akun superadmin awal via env var
│   ├── keysecrets.py              # Generator FLASK_SECRET_KEY & JWT_SECRET_KEY acak
│   ├── preprocessing.py           # Normalisasi lokasi, extract_terminal, atomic_write_csv, encoding
│   └── watcher.py                 # Watchdog file watcher opt-in (ENABLE_FILE_WATCHER=true)
├── static/
│   ├── css/                       # design-tokens.css, jtr-public.css, jtr-admin.css, Bootstrap 5.3.3
│   ├── images/                    # Logo InJourney Airports & direktori gambar tenant
│   └── js/                        # rekomendasi.js, modal.js, compare.js, i18n.js, admin-charts.js, utils.js
├── templates/
│   ├── index.html                 # Halaman publik rekomendasi & perbandingan tenant
│   ├── layout/                    # baseAdmin.html, baseAuthAdmin.html, baseEditAddAdmin.html
│   ├── pages/                     # dashboard*, add/edit tenant & user, login, register, 403
│   └── partials/                  # headerAdmin.html, adminSidebar.html, adminProfileMenu.html
├── tests/
│   ├── conftest.py                # Isolasi tmp_path (DATA_DIR, UPLOAD_DIR), fixture & helper CSRF
│   ├── test_ml_engine.py          # Uji parser terminal, CBF, fallback harga, /similar & live reload
│   ├── test_security.py           # Uji rate limit 429, CSRF, RBAC 401/403, upload & zero hash leak
│   ├── test_crud_export.py        # Uji CRUD tenant/user, validasi, atomic CSV & ekspor CSV/XLSX
│   └── test_routes_i18n.py        # Uji /health, pagination publik, /admin/stats & bilingual ID/EN
├── translations/
│   ├── id.json                    # Kamus antarmuka publik Bahasa Indonesia
│   └── en.json                    # Kamus antarmuka publik Bahasa Inggris
├── utils/
│   ├── config.py                  # Resolver path DATA_DIR/UPLOAD_DIR & validasi secret key
│   ├── i18n.py                    # Loader kamus terjemahan publik dengan cache
│   ├── jwt_utils.py               # Generate & decode JWT (UTC timezone-aware)
│   ├── search_logger.py           # Logger thread-safe tren pencarian penumpang & agregasi Top 5
│   ├── upload_utils.py            # Validasi biner Pillow, konversi WebP unik & cleanup orphan
│   └── validators.py              # Validasi payload terpusat untuk Tenant & User
├── .dockerignore                  # Pengecualian konteks build container
├── .env.example                   # Template konfigurasi environment variable
├── .gitignore                     # Aturan pengecualian secrets, cache, artefak ML & log
├── LICENSE                        # Lisensi MIT
├── Procfile                       # Perintah start produksi Gunicorn
├── app.py                         # App factory create_app(), Talisman CSP & error handlers
├── extensions.py                  # Inisialisasi Flask-Limiter & CSRFProtect
├── pytest.ini                     # Konfigurasi test runner pytest
├── requirements.txt               # Dependensi runtime (lintas Windows & Linux)
├── requirements-dev.txt           # Dependensi pengujian (pytest)
└── wsgi.py                        # Entry point WSGI untuk Gunicorn
```

---

## Running Tests

Seluruh pengujian menggunakan `pytest` dengan isolasi penuh pada `tmp_path` (`tests/conftest.py`), sehingga menjalankan test **tidak pernah mengubah file CSV atau gambar lokal** di folder `data/` maupun `static/images/tenant/`.

```bash
# 1. Instal dependensi test (sekali saja)
pip install -r requirements-dev.txt

# 2. Pengecekan sintaks Python seluruh modul
python -m compileall -q app.py extensions.py wsgi.py controllers middlewares routes services utils tests

# 3. Jalankan seluruh suite pengujian
pytest -v
```

### Cakupan Modul Pengujian (`36` tests)

| Modul Test | Jumlah | Cakupan Utama |
| :--- | :---: | :--- |
| `tests/test_ml_engine.py` | 10 | Parser `Non Terminal 1/2`, akurasi filter CBF bebas kebocoran lintas terminal/kategori, fallback harga (`relaxed_filter=True`), `/api/v1/tenants/<id>/similar`, live reload `RecommenderEngine` setelah add/update/delete, dan metrik KMeans. |
| `tests/test_security.py` | 11 | Rate limiting login (`429` pada percobaan ke-6), penolakan mutasi tanpa token CSRF (`400`/`403`), proteksi `401`/`403` untuk anonim & role tidak sah, penolakan file bukan gambar & ukuran `> 5 MB` (`413`), serta verifikasi zero kebocoran hash password & JWT. |
| `tests/test_crud_export.py` | 8 | Siklus CRUD Tenant & User via API v1, penolakan input tidak valid (`rating > 5`, duplikat username, password `< 8`, role ilegal), uji integritas `atomic_write_csv`, serta ekspor CSV & `.xlsx` via `openpyxl`. |
| `tests/test_routes_i18n.py` | 7 | Endpoint `/health`, render halaman `/` beserta HTTP security headers, pagination `/api/v1/tenants/public`, `/api/v1/admin/stats` (superadmin vs admin + logging pencarian terisolasi), dan pergantian bahasa `ID` / `EN`. |

---

## Troubleshooting

| Gejala / Error | Penyebab | Solusi |
| :--- | :--- | :--- |
| **`Activate.ps1 cannot be loaded because running scripts is disabled`** *(Windows PowerShell)* | Execution Policy Windows memblokir skrip lokal. | Jalankan `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`, lalu ulangi `.\.venv\Scripts\Activate.ps1`. |
| **`RuntimeError: Konfigurasi secret key tidak valid`** | `.env` belum dibuat atau `FLASK_SECRET_KEY` / `JWT_SECRET_KEY` kosong atau `< 32` karakter. | Salin `.env.example` ke `.env`, jalankan `python services/keysecrets.py`, lalu tempel kedua key ke `.env`. |
| **`Address already in use` / Port `5000` bentrok** | Proses lain sudah memakai port `5000` (atau AirPlay Receiver di macOS). | Ubah `PORT=5050` di `.env`, lalu jalankan ulang `python app.py` dan buka `http://127.0.0.1:5050/`. |
| **Warning `Could not find the number of physical cores` / `wmic`** *(Windows)* | Library `joblib`/`loky` mencoba memanggil utilitas `wmic` yang deprecated di Windows 11. | Aplikasi sudah otomatis menetapkan `LOKY_MAX_CPU_COUNT`. Jika tetap muncul saat menjalankan skrip terpisah, set `$env:LOKY_MAX_CPU_COUNT="4"`. |
| **`ModuleNotFoundError: No module named 'utils'`** | Menjalankan skrip di subdirektori tanpa `PROJECT_ROOT` di `PYTHONPATH`. | Jalankan dari root repositori (`python services/preprocessing.py` atau `python -m services.preprocessing`). |
| **Data rekomendasi terasa tidak sinkron setelah edit CSV manual** | Artefak `.npy`/`.pkl` atau snapshot `processed_tenant_last.csv` perlu dibangun ulang. | Hapus artefak ter-generate di `data/` (`tenant_preprocessed.csv`, `processed_tenant_last.csv`, `*.npy`, `*.pkl`) — **jangan hapus** `processed_tenant_data.csv` & `users.csv` — lalu jalankan `python services/preprocessing.py`. |

---

## Security & Privacy Notes

- **Kredensial & Rahasia:** `.env`, `data/users.csv`, dan `data/search_logs.csv` dikecualikan di `.gitignore`. Hash password `bcrypt` tidak pernah diserialisasikan ke respons API JSON, ekspor CSV/Excel, maupun template HTML.
- **Anti Brute-Force & CSRF:** Endpoint autentikasi dibatasi `5 per minute` per IP via `Flask-Limiter`; seluruh form HTML dan mutasi `fetch()` (`POST`, `PUT`, `DELETE`, termasuk `POST /logout`) dilindungi token CSRF (`Flask-WTF`).
- **Sanitasi DOM & CSP:** Seluruh rendering dinamis pada JavaScript menggunakan DOM API (`textContent`, `createElement`, `createElementNS`) dan `escapeHtml()`, mematuhi Content Security Policy (`Flask-Talisman`) tanpa CDN eksternal untuk grafik admin.
- **Validasi Unggahan:** Gambar tenant dibatasi maksimal `5 MB`, diverifikasi integritas binernya dengan `Pillow` (`Image.open().verify()`), dikonversi ke `.webp` ber-UUID unik di dalam `UPLOAD_DIR`, dan dibersihkan otomatis ketika tenant diperbarui atau dihapus.

---

## Roadmap

- [x] **Core ML Engine & Windows Compatibility** — Thread-safe `RecommenderEngine`, parser `Non Terminal 1/2`, fallback harga eksplisit, live reload CRUD, dan migrasi tunggal ke `openpyxl`.
- [x] **Backend & Security Hardening** — CSRF, Rate Limiting `429`, `Flask-Talisman` CSP, validasi upload `Pillow`, atomic CSV write, dan zero password/JWT exposure.
- [x] **InJourney Airports Design System & Accessibility** — Token warna WCAG AA (`>= 4.5:1`), `Plus Jakarta Sans`, Bootstrap 5.3.3 tunggal, `:focus-visible`, dan responsivitas mobile (`390px`).
- [x] **Public UX Enhancements** — Endpoint & UI *"Tenant Serupa"*, pencarian brand real-time, perbandingan side-by-side hingga 3 tenant, serta dukungan bilingual `ID | EN`.
- [x] **Commercial Airport Analytics** — Pencatatan tren pencarian penumpang (`search_logs.csv`), deteksi *relaxed filter*, metrik evaluasi KMeans real-time, dan 3 grafik lokal SVG/CSS.
- [x] **Automated Testing & CI** — 36 automated tests terisolasi (`pytest`) dan workflow GitHub Actions Python 3.12.

---

## License

Proyek ini didistribusikan untuk keperluan pengembangan, evaluasi akademik, dan operasional sistem direktori tenant di bawah lisensi **[MIT License](LICENSE)**.
