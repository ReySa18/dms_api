# DMS Backend API

A **production-ready Document Management System** backend built with **FastAPI**, **SQLAlchemy 2.0**, and **async Python**.

## Features

- **JWT Authentication** — access + refresh tokens with brute-force lockout (5 attempts → 15-min lock)
- **Role-Based Access Control** — `module.action` permissions with superadmin bypass
- **File Management** — upload, download, preview (PDF/DOCX/XLSX text extraction), SHA-256 checksums
- **Approval Workflow** — pending → approved/rejected state machine with audit trail
- **Folder Hierarchy** — unlimited nesting with path computation and cascade delete
- **Division Isolation** — queries scoped by division via JWT claims
- **Audit Logging** — append-only event log with CSV export
- **In-App Notifications** — triggered on upload, approval, and rejection events
- **Rate Limiting** — IP-based with configurable limits per endpoint
- **Structured Logging** — JSON (production) or console (dev) via `structlog`

## Tech Stack

| Component | Library |
|---|---|
| Framework | FastAPI 0.115 |
| ORM | SQLAlchemy 2.0 (async) |
| Auth | python-jose (JWT) + bcrypt |
| Validation | Pydantic v2 + email-validator |
| Database | SQLite (dev) / PostgreSQL (prod) |
| Rate Limiting | slowapi |
| Logging | structlog |
| Testing | pytest + pytest-asyncio + httpx |

## Quick Start (Docker) — Recommended

Cara paling mudah menjalankan API. **Hanya perlu install Docker**, tidak perlu Python, PostgreSQL, atau dependensi lain.

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows/Mac) — pastikan sudah running

### Langkah

```bash
# 1. Clone repository
git clone <REPO_URL>
cd dms_api

# 2. Buat file environment dari template
cp .env.docker.example .env.docker

# 3. Jalankan API (dev mode — SQLite, hot-reload)
docker compose --env-file .env.docker up --build
```

Tunggu sampai muncul log `Uvicorn running on http://0.0.0.0:8000` — API siap digunakan! 🚀

### Akses

| URL | Keterangan |
|---|---|
| http://localhost:8000/docs | Swagger UI (interactive API docs) |
| http://localhost:8000/redoc | ReDoc (alternative docs) |
| http://localhost:8000/api/v1/health | Health check |

### Login

**Default admin:** `admin` / `Admin@123!`

> ⚠️ Ganti password admin setelah login pertama!

### Perintah Docker Umum

```bash
# Jalankan di background
docker compose --env-file .env.docker up --build -d

# Lihat logs
docker compose logs -f api

# Stop
docker compose down

# Rebuild setelah ada perubahan requirements
docker compose --env-file .env.docker up --build
```

### Production Mode (PostgreSQL + Redis)

Untuk menjalankan dengan PostgreSQL (mirip environment production):

```bash
# Edit .env.docker — set POSTGRES_PASSWORD yang kuat
# Lalu jalankan:
docker compose -f docker-compose.prod.yml --env-file .env.docker up -d --build
```

Ini akan menjalankan 3 container: PostgreSQL 16, Redis 7, dan API dengan Gunicorn.

---

## Local Development (Tanpa Docker)

Jika lebih suka menjalankan langsung tanpa Docker:

```bash
# 1. Navigate ke backend
cd backend

# 2. Buat virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac

# 3. Install dependencies
pip install -r requirements.txt

# 4. Seed database (buat tables, roles, permissions, admin user)
python scripts/seed.py

# 5. Jalankan dev server
uvicorn app.main:app --reload --port 8000
```

**Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)

**Default admin:** `admin` / `Admin@123!`
> ⚠️ Ganti password admin setelah login pertama!

## Project Structure

```
backend/
├── app/
│   ├── main.py                  # FastAPI app entry point
│   ├── config.py                # Environment configuration
│   ├── database.py              # Async engine + session factory
│   ├── models/     (10 files)   # SQLAlchemy ORM models
│   ├── schemas/     (8 files)   # Pydantic v2 request/response schemas
│   ├── api/
│   │   ├── deps.py              # Auth + RBAC dependencies
│   │   └── v1/    (10 files)    # API route handlers
│   ├── services/    (9 files)   # Business logic layer
│   ├── repositories/ (5 files)  # Data access layer
│   ├── core/        (5 files)   # Security, logging, permissions
│   └── utils/       (4 files)   # File validation, checksums, parsing
├── alembic/                     # Database migrations
├── tests/                       # Test suite (unit + integration)
├── scripts/seed.py              # Database seed script
├── requirements.txt             # Production dependencies
├── requirements-dev.txt         # Development dependencies
└── pyproject.toml               # Tool configuration
```

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/auth/login` | Login → JWT tokens |
| POST | `/api/v1/auth/logout` | Revoke refresh token |
| POST | `/api/v1/auth/refresh` | Refresh access token |
| GET | `/api/v1/auth/me` | Current user profile |
| PUT | `/api/v1/auth/me/password` | Change password |

### Users (Superadmin)
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/users` | List users (paginated) |
| POST | `/api/v1/users` | Create user |
| GET | `/api/v1/users/{id}` | User detail |
| PUT | `/api/v1/users/{id}` | Update user |
| DELETE | `/api/v1/users/{id}` | Soft-delete user |

### Roles & Permissions
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/roles` | List roles |
| POST | `/api/v1/roles` | Create role |
| GET | `/api/v1/roles/{id}` | Role detail |
| PUT | `/api/v1/roles/{id}` | Update role |
| DELETE | `/api/v1/roles/{id}` | Delete role |
| GET | `/api/v1/roles/permissions/list` | All permissions (grouped) |

### Divisions
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/divisions` | List divisions |
| POST | `/api/v1/divisions` | Create division |
| GET | `/api/v1/divisions/{id}` | Division detail |
| PUT | `/api/v1/divisions/{id}` | Update division |
| DELETE | `/api/v1/divisions/{id}` | Delete division |

### Files
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/files` | List files (paginated) |
| POST | `/api/v1/files/upload` | Upload file (multipart) |
| GET | `/api/v1/files/recent` | Last 20 files |
| GET | `/api/v1/files/search?q=` | Search files |
| GET | `/api/v1/files/my-uploads` | User's uploads |
| GET | `/api/v1/files/{id}` | File metadata |
| PUT | `/api/v1/files/{id}` | Rename/move file |
| DELETE | `/api/v1/files/{id}` | Delete file |
| GET | `/api/v1/files/{id}/download` | Download file |
| GET | `/api/v1/files/{id}/preview` | Text preview |

### Approvals
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/approvals/pending` | Pending files |
| POST | `/api/v1/approvals/{id}/approve` | Approve file |
| POST | `/api/v1/approvals/{id}/reject` | Reject file |
| GET | `/api/v1/approvals/history` | Approval history |

### Folders
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/folders` | List folders |
| POST | `/api/v1/folders` | Create folder |
| GET | `/api/v1/folders/{id}` | Folder metadata |
| PUT | `/api/v1/folders/{id}` | Rename/move folder |
| DELETE | `/api/v1/folders/{id}` | Delete folder (cascade) |
| GET | `/api/v1/folders/{id}/tree` | Subtree as nested JSON |
| GET | `/api/v1/folders/{id}/contents` | Direct children |

### Audit Logs & Notifications
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/audit-logs` | List audit logs |
| GET | `/api/v1/audit-logs/export` | CSV export |
| GET | `/api/v1/notifications` | List notifications |
| GET | `/api/v1/notifications/count` | Unread count |
| PUT | `/api/v1/notifications/{id}/read` | Mark as read |
| PUT | `/api/v1/notifications/read-all` | Mark all read |

## Configuration

All configuration is via environment variables (`.env` file). See `.env.example` for all options:

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | — | JWT signing key (min 32 chars) |
| `DATABASE_URL` | `sqlite+aiosqlite:///./dms.db` | Database connection URL |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | JWT access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | JWT refresh token lifetime |
| `MAX_UPLOAD_SIZE_MB` | `50` | Maximum file upload size |
| `ALLOWED_EXTENSIONS` | `pdf,docx,xlsx` | Allowed file types |
| `LOG_LEVEL` | `INFO` | Logging level |
| `LOG_FORMAT` | `console` | `json` or `console` |

## Testing

```bash
# Install dev dependencies
pip install -r requirements-dev.txt

# Run all tests
python -m pytest tests/ -v

# Run with coverage
python -m pytest tests/ --cov=app --cov-report=term-missing

# Unit tests only
python -m pytest tests/unit/ -v

# Integration tests only
python -m pytest tests/integration/ -v
```

## Database Migrations

```bash
# Generate migration after model changes
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback one step
alembic downgrade -1
```

## License

Proprietary — Internal use only.
