# Juanda Tenant Rekomendasi (JTR) — Airport Tenant Recommendation System

Sistem Rekomendasi Tenant Bandara Internasional Juanda (**InJourney Airports**) berbasis **Python, Flask, dan Machine Learning** (*KMeans Clustering* + *Weighted Content-Based Filtering*).

---

## Fitur Utama

### Machine Learning & Rekomendasi
- **Thread-Safe `RecommenderEngine`** (`controllers/algoritmaController.py`) dengan reload otomatis setelah mutasi CRUD tenant.
- **Content-Based Filtering (CBF)** yang mematuhi filter **Lokasi** (`T1`, `T2`, `Non-T1`, `Non-T2`), **Aktivitas** (`Makanan`, `Belanja`, `Service`), dan **Rentang Harga** (`murah`, `sedang`, `mahal`, `non_applicable`) dengan fallback harga eksplisit (`relaxed_filter`, `filter_note`), *deterministic tie-breaking*, serta `match_score` (0–100%).
- **KMeans Clustering** dengan label semantik deterministik (`popular` vs `new`) yang di-cache di memori.
- **Normalisasi Lokasi & Parser Terminal** (`services/preprocessing.py`) yang memisahkan `Non Terminal 1/2` sebelum `Terminal 1/2`.

### Keamanan & Autentikasi
- **Bcrypt + JWT (HS256)** dengan cookie session aman (`HttpOnly`, `SameSite=Lax`, `Secure` otomatis di produksi).
- **Rate Limiting (`Flask-Limiter`)**: membatasi `POST /login`, `POST /api/v1/auth/login`, dan `POST /api/v1/auth/register` maksimal `5 per minute` per IP (HTTP `429`).
- **Proteksi CSRF (`Flask-WTF`)**: token CSRF pada seluruh form HTML, `POST /logout`, dan header `X-CSRFToken` pada seluruh request mutasi `fetch()`.
- **HTTP Security Headers (`Flask-Talisman`)**: CSP, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, dan `force_https` kondisional (nonaktif di localhost).
- **Validasi Upload Gambar (`Pillow`)**: batas ukuran maksimal `5 MB`, verifikasi konten biner gambar, konversi `.webp` unik bebas collision, dan pembersihan otomatis gambar lama.
- **Zero Password/JWT Exposure**: hash password dihapus dari seluruh API/ekspor/DOM; autentikasi AJAX mengandalkan session cookie same-origin.

### Manajemen Data & Ekspor
- CRUD Tenant & User dengan validasi skema terpusat (`utils/validators.py`) serta *atomic CSV write* (`tempfile` + `os.replace`) dan thread lock.
- Ekspor CSV dan Excel (`.xlsx`) terstandarisasi menggunakan `openpyxl`.

---

## Struktur Direktori

```text
sistem-rekomendasi-tenant/
├── app.py                     # App factory create_app(), security headers, error handlers
├── wsgi.py                    # WSGI entry point untuk Gunicorn (gunicorn wsgi:app)
├── extensions.py              # Inisialisasi Flask-Limiter & CSRFProtect
├── requirements.txt           # Dependensi Python (lintas Windows & Linux)
├── Procfile / .dockerignore   # Konfigurasi deploy produksi
├── .env.example               # Template environment variable
├── controllers/
│   ├── algoritmaController.py # RecommenderEngine, CBF, KMeans cache, Top-N
│   ├── authController.py      # Register, Login (anti-enumeration), Approve, Logout
│   ├── dashboardController.py # Statistik dashboard admin & superadmin
│   ├── dataController.py      # Deteksi perubahan dataset & trigger preprocessing
│   ├── datasetController.py   # CRUD tenant (atomic CSV + sync engine) & ekspor openpyxl
│   └── userController.py      # CRUD user (tanpa expose password) & ekspor openpyxl
├── middlewares/
│   └── auth_middleware.py     # @token_required & @role_required (JSON API vs HTML 403)
├── routes/
│   └── routes.py              # Rute web SSR, /health, dan REST API /api/v1/...
├── scripts/
│   └── optimize_images.py     # Utilitas kompresi gambar tenant & logo (> 150 KB) via Pillow
├── services/
│   ├── preprocessing.py       # Normalisasi lokasi, extract_terminal, encoding & scaling
│   ├── init_admin.py          # Inisialisasi superadmin awal via env var
│   ├── keysecrets.py          # Generator secret key acak
│   └── watcher.py             # File watcher opt-in (ENABLE_FILE_WATCHER=true)
├── utils/
│   ├── config.py              # Konfigurasi DATA_DIR, UPLOAD_DIR & validasi secret key
│   ├── jwt_utils.py           # Encode/decode JWT (UTC timezone-aware)
│   ├── upload_utils.py        # Validasi Pillow, simpan WebP unik & hapus orphan
│   └── validators.py          # Validator terpusat payload tenant & user
├── static/                    # Aset CSS, JS (termasuk utils.js), dan gambar
└── templates/                 # Template Jinja2 (publik, admin, auth, 403)
```

---

## Ringkasan Endpoint Utama

### Web & Health
- `GET /` — Halaman publik rekomendasi tenant
- `GET /health` — Health check (`status`, `tenants_loaded`, `clusters_ready`)
- `GET/POST /login`, `POST /logout`, `GET /register`
- `GET /dashboard`, `GET /dashboardTenant`, `GET /dashboardUser`
- `GET/POST /addTenant`, `GET/POST /editTenant`, `GET/POST /addUser`, `GET/POST /editUser`

### API v1 (`/api/v1/...`)
- **Publik:** `GET /api/v1/recommendations` *(alias `/recommend`)*, `GET /api/v1/tenants/public?section=popular|new&page=1&per_page=8`, `GET /api/v1/tenants/top` *(alias `/toptenants`)*, `GET /api/v1/clustering` *(alias `/clustering`)*
- **Auth:** `POST /api/v1/auth/login`, `POST /api/v1/auth/register`, `PUT /api/v1/auth/approve/<id>`
- **Admin Stats:** `GET /api/v1/admin/stats` *(alias `/admin`)*
- **Tenant CRUD & Export:** `GET/POST /api/v1/tenants`, `GET/PUT/DELETE /api/v1/tenants/<id>`, `POST/DELETE /api/v1/tenants/batch`, `GET /api/v1/tenants/export/csv`, `GET /api/v1/tenants/export/excel`
- **User CRUD & Export (Superadmin):** `GET/POST /api/v1/users`, `GET/PUT/DELETE /api/v1/users/<id>`, `POST/DELETE /api/v1/users/batch`, `GET /api/v1/users/export/csv`, `GET /api/v1/users/export/excel`

---

## Instalasi & Menjalankan di Localhost

1. Clone repositori & buat virtual environment:
   ```bash
   git clone https://github.com/GhandiZero0X/sistem-rekomendasi-tenant.git
   cd sistem-rekomendasi-tenant
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   ```
2. Instal dependensi:
   ```bash
   pip install -r requirements.txt
   ```
3. Siapkan file `.env` dari `.env.example` dan buat secret key (`>= 32` karakter):
   ```bash
   cp .env.example .env
   python services/keysecrets.py
   ```
   Isi `FLASK_SECRET_KEY` dan `JWT_SECRET_KEY` di `.env`.
4. (Opsional, untuk setup baru tanpa `data/users.csv`) Isi `INIT_SUPERADMIN_EMAIL` & `INIT_SUPERADMIN_PASSWORD` di `.env`, lalu jalankan:
   ```bash
   python services/init_admin.py
   ```
5. Jalankan preprocessing (jika artefak di `data/` belum ada):
   ```bash
   python services/preprocessing.py
   ```
6. Jalankan server Flask:
   ```bash
   python app.py
   # Publik : http://127.0.0.1:5000/
   # Health : http://127.0.0.1:5000/health
   # Admin  : http://127.0.0.1:5000/login
   ```
7. Produksi (Linux / PaaS):
   ```bash
   gunicorn wsgi:app --bind 0.0.0.0:$PORT --workers 2 --threads 4
   ```
