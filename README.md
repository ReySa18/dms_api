# DMS API — Document Management System

Backend API untuk sistem manajemen dokumen berbasis organisasi. Dibangun dengan **FastAPI**, **SQLAlchemy 2.0**, dan **Redis**, mendukung upload dokumen, alur persetujuan, kontrol akses berbasis peran, audit log, dan notifikasi.

---

## Daftar Isi

- [Fitur Utama](#fitur-utama)
- [Tech Stack](#tech-stack)
- [Cara Menjalankan dengan Docker](#cara-menjalankan-dengan-docker)
  - [Prasyarat](#prasyarat)
  - [Mode Development](#mode-development-paling-mudah)
  - [Mode Production](#mode-production)
- [Akun Default](#akun-default)
- [API Endpoints](#api-endpoints)
- [Struktur Folder](#struktur-folder)
- [Variabel Lingkungan](#variabel-lingkungan)
- [Roles dan Permissions](#roles-dan-permissions)
- [Menjalankan Test](#menjalankan-test)
- [Perintah Docker Berguna](#perintah-docker-berguna)

---

## Fitur Utama

| Fitur | Deskripsi |
|-------|-----------|
| **Upload Dokumen** | Upload file PDF, DOCX, XLSX dengan validasi tipe, ukuran, dan deteksi duplikat (SHA-256) |
| **Alur Persetujuan** | File yang diupload berstatus `pending` hingga disetujui atau ditolak oleh approver |
| **RBAC** | Kontrol akses berbasis Role dan Permission yang granular per modul |
| **Hirarki Folder** | Folder bertingkat tak terbatas, scoped per Divisi |
| **Divisi** | Setiap user dan dokumen terikat pada satu Divisi |
| **Audit Log** | Rekaman immutable setiap aksi penting, bisa diexport ke CSV |
| **Notifikasi** | Notifikasi in-app untuk upload, persetujuan, penolakan, dan perubahan akun |
| **Preview Dokumen** | Ekstraksi teks dari PDF, DOCX, dan XLSX |
| **Redis Cache** | Cache opsional untuk user, permissions, dan statistik divisi |
| **Rate Limiting** | Perlindungan per-IP dengan SlowAPI |
| **Keamanan** | JWT, bcrypt, account lockout setelah 5 kali gagal login |

---

## Tech Stack

| Komponen | Teknologi |
|----------|-----------|
| Framework | FastAPI 0.115 |
| Database (dev) | SQLite (via aiosqlite) |
| Database (prod) | PostgreSQL 16 (via asyncpg) |
| ORM | SQLAlchemy 2.0 (async) |
| Migrasi | Alembic |
| Cache & Rate Limit | Redis 7 |
| Auth | JWT (python-jose) + bcrypt |
| Validasi | Pydantic v2 |
| Server (dev) | Uvicorn (hot-reload) |
| Server (prod) | Gunicorn + Uvicorn workers |
| Logging | structlog |

---

## Cara Menjalankan dengan Docker

### Prasyarat

Pastikan sudah terinstall di komputer Anda:

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) — untuk Windows/Mac
- Atau [Docker Engine + Docker Compose](https://docs.docker.com/engine/install/) — untuk Linux

Verifikasi instalasi dengan membuka terminal dan ketik:

```bash
docker --version
docker compose version
```

Jika muncul nomor versi, Docker sudah siap digunakan.

---

### Mode Development (Paling Mudah)

Mode ini menggunakan SQLite (tidak perlu database terpisah) dan mendukung hot-reload (kode berubah langsung terdeteksi tanpa restart).

#### Langkah 1 — Clone dan masuk ke folder project

```bash
git clone https://github.com/ReySa18/dms_api.git
cd dms_api
```

#### Langkah 2 — Buat file konfigurasi

```bash
# Salin template konfigurasi
cp .env.docker.example .env.docker
```

Buka file `.env.docker` dengan teks editor, lalu isi nilai `SECRET_KEY`:

```env
SECRET_KEY=isi-dengan-string-acak-minimal-32-karakter
```

Untuk membuat `SECRET_KEY` yang aman, jalankan perintah ini di terminal:

```bash
# Windows (PowerShell)
python -c "import secrets; print(secrets.token_hex(32))"

# Linux / macOS
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Salin hasilnya ke dalam `.env.docker`.

#### Langkah 3 — Jalankan (pertama kali — dengan seed data)

```bash
# Windows (PowerShell)
$env:SEED_DB="true"; docker compose up --build

# Linux / macOS
SEED_DB=true docker compose up --build
```

Proses ini akan:
1. Mendownload image Python
2. Menginstall semua dependensi
3. Menjalankan migrasi database
4. Membuat data awal (admin user, roles, permissions, divisi)
5. Menjalankan server

Tunggu hingga muncul pesan:
```
INFO:     Application startup complete.
```

#### Langkah 4 — Akses API

| URL | Keterangan |
|-----|-----------|
| `http://localhost:8000/docs` | Swagger UI — coba semua endpoint langsung dari browser |
| `http://localhost:8000/redoc` | Dokumentasi API alternatif |
| `http://localhost:8000/api/v1/health` | Health check |

#### Menjalankan berikutnya (tanpa rebuild)

```bash
docker compose up
```

---

### Mode Production

Mode ini menggunakan PostgreSQL, Redis, dan Gunicorn. Cocok untuk deployment ke server.

#### Langkah 1 — Siapkan konfigurasi

```bash
cp .env.docker.example .env.docker
```

Edit `.env.docker` dan isi setidaknya variabel berikut:

```env
SECRET_KEY=string-acak-sangat-panjang-minimal-32-karakter
POSTGRES_PASSWORD=password-database-yang-kuat
ALLOWED_ORIGINS=https://domain-frontend-anda.com
```

#### Langkah 2 — Deploy pertama kali (dengan seed data)

```bash
# Windows (PowerShell)
$env:SEED_DB="true"; docker compose -f docker-compose.prod.yml --env-file .env.docker up -d --build

# Linux / macOS
SEED_DB=true docker compose -f docker-compose.prod.yml --env-file .env.docker up -d --build
```

#### Langkah 3 — Setelah seed berhasil, matikan SEED_DB

Edit `.env.docker`, ubah atau hapus baris `SEED_DB`, lalu restart:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.docker up -d
```

> **Penting:** Jangan jalankan `SEED_DB=true` lebih dari sekali. Script seed bersifat idempoten (aman dijalankan ulang), namun sebaiknya dinonaktifkan setelah deployment pertama.

---

## Akun Default

Setelah seed berhasil, akun berikut tersedia:

| Field | Nilai |
|-------|-------|
| Username | `admin` |
| Password | `Admin@123!` |
| Role | Superadmin (akses penuh) |
| Divisi | General |

> **Ganti password admin segera setelah login pertama!**

---

## API Endpoints

Base URL: `/api/v1`

### Autentikasi

| Method | Endpoint | Deskripsi | Auth |
|--------|----------|-----------|------|
| `POST` | `/auth/login` | Login, mendapatkan access + refresh token | Tidak |
| `POST` | `/auth/logout` | Logout, mencabut refresh token | Ya |
| `POST` | `/auth/refresh` | Memperbarui access token | Tidak |
| `GET` | `/auth/me` | Profil pengguna saat ini | Ya |
| `PUT` | `/auth/me/password` | Ganti password | Ya |

### Users

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/users` | Daftar user (filter, sort, paginasi) |
| `POST` | `/users` | Buat user baru |
| `GET` | `/users/{id}` | Detail user |
| `PUT` | `/users/{id}` | Update user |
| `DELETE` | `/users/{id}` | Nonaktifkan user |

### Roles & Permissions

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/roles` | Daftar role |
| `POST` | `/roles` | Buat role baru |
| `GET` | `/roles/{id}` | Detail role |
| `PUT` | `/roles/{id}` | Update role & permissions |
| `DELETE` | `/roles/{id}` | Hapus role |
| `GET` | `/roles/permissions/list` | Semua permissions dikelompokkan per modul |

### Divisi

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/divisions` | Daftar divisi |
| `POST` | `/divisions` | Buat divisi |
| `GET` | `/divisions/{id}` | Detail divisi |
| `PUT` | `/divisions/{id}` | Update divisi |
| `DELETE` | `/divisions/{id}` | Hapus divisi |

### Folder

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/folders` | Daftar folder di divisi pengguna |
| `POST` | `/folders` | Buat folder baru |
| `GET` | `/folders/{id}` | Detail folder |
| `PUT` | `/folders/{id}` | Rename / pindah folder |
| `DELETE` | `/folders/{id}` | Hapus folder beserta isinya |
| `GET` | `/folders/{id}/tree` | Pohon subfolder lengkap |
| `GET` | `/folders/{id}/contents` | Isi langsung folder (subfolder + file) |

### File

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/files` | Daftar file (filter, paginasi) |
| `POST` | `/files/upload` | Upload file (multipart) |
| `GET` | `/files/recent` | 20 file terbaru di divisi |
| `GET` | `/files/search` | Cari file berdasarkan nama |
| `GET` | `/files/my-uploads` | File yang diupload pengguna ini |
| `GET` | `/files/{id}` | Detail file |
| `PUT` | `/files/{id}` | Rename / pindah file |
| `DELETE` | `/files/{id}` | Hapus file |
| `GET` | `/files/{id}/download` | Download file |
| `GET` | `/files/{id}/preview` | Preview teks dokumen |

### Persetujuan

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/approvals/pending` | Daftar file menunggu persetujuan |
| `POST` | `/approvals/{id}/approve` | Setujui file |
| `POST` | `/approvals/{id}/reject` | Tolak file (wajib isi alasan) |
| `GET` | `/approvals/history` | Riwayat persetujuan |

### Audit Log

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/audit-logs` | Daftar audit log (filter berdasarkan user, aksi, tanggal) |
| `GET` | `/audit-logs/export` | Export audit log ke CSV |
| `GET` | `/audit-logs/{id}` | Detail satu log |

### Notifikasi

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/notifications` | Daftar notifikasi pengguna |
| `GET` | `/notifications/count` | Jumlah notifikasi belum dibaca |
| `PUT` | `/notifications/{id}/read` | Tandai satu notifikasi sudah dibaca |
| `PUT` | `/notifications/read-all` | Tandai semua sudah dibaca |
| `DELETE` | `/notifications/{id}` | Hapus satu notifikasi |
| `DELETE` | `/notifications/clear-all` | Hapus semua notifikasi |

---

## Struktur Folder

```
dms_api/
├── docker-compose.yml           # Konfigurasi Docker mode development
├── docker-compose.prod.yml      # Konfigurasi Docker mode production
├── .env.docker.example          # Template variabel lingkungan untuk Docker
└── backend/
    ├── .env.example             # Template variabel lingkungan untuk lokal
    ├── Dockerfile               # Multi-stage build (dev & prod)
    ├── docker-entrypoint.sh     # Entrypoint: migrasi → seed (opsional) → server
    ├── requirements.txt         # Dependensi utama
    ├── requirements-dev.txt     # Dependensi pengembangan & testing
    ├── pyproject.toml           # Konfigurasi pytest, ruff, mypy, coverage
    ├── alembic/                 # Migrasi database
    ├── scripts/seed.py          # Script pengisian data awal
    ├── app/
    │   ├── main.py              # Entry point FastAPI
    │   ├── config.py            # Konfigurasi dari environment variables
    │   ├── database.py          # Koneksi database async
    │   ├── api/
    │   │   ├── deps.py          # Dependency injection (auth, RBAC)
    │   │   └── v1/              # Route handler per domain
    │   ├── models/              # ORM models (SQLAlchemy 2.0)
    │   ├── schemas/             # Pydantic request/response schemas
    │   ├── services/            # Business logic
    │   ├── repositories/        # Query database
    │   ├── core/                # Security, logging, cache, exceptions
    │   └── utils/               # File handling, validasi, checksum
    └── tests/
        ├── conftest.py          # Fixtures test (in-memory SQLite, AsyncClient)
        ├── helpers.py           # Helper seed data untuk test
        ├── unit/                # Unit test
        └── integration/         # Integration test (HTTP round-trip)
```

---

## Variabel Lingkungan

Salin `.env.docker.example` ke `.env.docker` dan sesuaikan nilainya.

| Variabel | Default | Wajib | Keterangan |
|----------|---------|-------|------------|
| `SECRET_KEY` | — | **Ya** | Kunci JWT, minimal 32 karakter |
| `ENVIRONMENT` | `development` | Tidak | `development` atau `production` |
| `DEBUG` | `false` | Tidak | Aktifkan log query SQL |
| `DATABASE_URL` | SQLite | Tidak | URL koneksi database |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Tidak | Masa berlaku access token |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Tidak | Masa berlaku refresh token |
| `UPLOAD_DIR` | `./uploads` | Tidak | Direktori penyimpanan file |
| `MAX_UPLOAD_SIZE_MB` | `10` | Tidak | Ukuran maksimal upload (MB) |
| `ALLOWED_EXTENSIONS` | `pdf,docx,xlsx` | Tidak | Ekstensi file yang diizinkan |
| `RATE_LIMIT_STORAGE_URI` | `memory://` | Tidak | `redis://redis:6379/0` untuk production |
| `CACHE_URI` | `""` | Tidak | `redis://redis:6379/1` untuk cache; kosong = nonaktif |
| `ALLOWED_ORIGINS` | `http://localhost:3000` | Tidak | CORS origins, pisahkan dengan koma |
| `LOG_LEVEL` | `INFO` | Tidak | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `LOG_FORMAT` | `json` | Tidak | `json` (prod) atau `console` (dev) |
| `WORKERS` | `4` | Tidak | Jumlah worker Gunicorn (production) |
| `POSTGRES_PASSWORD` | — | Prod only | Password PostgreSQL |
| `SEED_DB` | `false` | Tidak | Set `true` **hanya pada deploy pertama** |

---

## Roles dan Permissions

### Role Bawaan

| Role | Deskripsi | Superadmin? |
|------|-----------|:-----------:|
| `Superadmin` | Akses penuh ke semua fitur | Ya |
| `Staff` | Upload dan lihat dokumen saja | Tidak |

### Permissions Staff (bawaan)

| Permission | Keterangan |
|-----------|-----------|
| `file.browse` | Lihat daftar file |
| `file.create` | Upload file |
| `file.search` | Cari file |
| `folder.browse` | Lihat folder |
| `division.browse` | Lihat divisi |
| `notification.browse` | Lihat notifikasi |

Superadmin **tidak dicek permission-nya** — otomatis bisa melakukan semua aksi.

### Membuat Role Kustom

Gunakan endpoint `POST /api/v1/roles` dengan daftar `permission_ids` yang diinginkan. Lihat semua permission yang tersedia via `GET /api/v1/roles/permissions/list`.

---

## Menjalankan Test

Test hanya bisa dijalankan di dalam container atau environment lokal dengan dependensi terinstall.

```bash
# Masuk ke dalam container
docker compose exec api bash

# Jalankan semua test
python -m pytest

# Dengan laporan coverage
python -m pytest --cov=app --cov-report=term-missing

# Test spesifik
python -m pytest tests/integration/test_auth.py -v
```

Coverage minimum yang diwajibkan: **80%**.

---

## Perintah Docker Berguna

```bash
# Lihat log secara realtime
docker compose logs -f api

# Masuk ke dalam container
docker compose exec api bash

# Jalankan migrasi database secara manual
docker compose exec api alembic upgrade head

# Hentikan semua container (data tetap tersimpan)
docker compose down

# Hentikan dan hapus semua data (hati-hati: destruktif)
docker compose down -v

# Rebuild image (setelah perubahan Dockerfile atau requirements)
docker compose up --build
```

---

## Alur Penggunaan Singkat

```
1. Login → dapatkan access_token
2. Upload file ke folder dalam divisi Anda
3. File berstatus "pending"
4. Approver menyetujui atau menolak file
5. Pengunggah mendapat notifikasi hasil
6. File yang disetujui bisa didownload / dipreview
```

---

## Lisensi

Proyek ini dibuat untuk keperluan internal organisasi.
