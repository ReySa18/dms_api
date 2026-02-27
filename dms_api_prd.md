# Product Requirements Document
## Backend Document Management System (DMS)

**Version:** 2.0  
**Date:** February 22, 2026  
**Scope:** Backend API Only — File Management, MVP Production-Ready (No AI Integration)

---

## Table of Contents

1. [Overview](#1-overview)
2. [Goals & Non-Goals](#2-goals--non-goals)
3. [Tech Stack](#3-tech-stack)
4. [Database Schema](#4-database-schema)
5. [Project Structure](#5-project-structure)
6. [API Endpoints Specification](#6-api-endpoints-specification)
7. [Core Business Logic](#7-core-business-logic)
8. [Request & Response Conventions](#8-request--response-conventions)
9. [Security & Rate Limiting](#9-security--rate-limiting)
10. [Error Handling & Logging](#10-error-handling--logging)
11. [API Documentation](#11-api-documentation)
12. [Environment Configuration](#12-environment-configuration)
13. [Cloud Deployment (AWS/GCP/Azure)](#13-cloud-deployment-awsgcpazure)
14. [Development Phases](#14-development-phases)
15. [Testing Strategy](#15-testing-strategy)
16. [Performance Targets](#16-performance-targets)
17. [MVP Launch Checklist](#17-mvp-launch-checklist)
18. [Seed Data](#18-seed-data)
---

## 1. Overview

This document defines the requirements for building a **backend-only, production-ready Document Management System (DMS)** using FastAPI. The system provides secure, role-based file storage and organization with a hierarchical structure (Division → Folder → Files), an approval workflow, a full audit trail, and robust infrastructure for cloud deployment. AI/RAGFlow integration is explicitly **out of scope**.

---

## 2. Goals & Non-Goals

### Goals
- Provide a RESTful API for managing documents, folders, and divisions
- Enforce role-based access control (RBAC) with granular permissions
- Implement an approval workflow for uploaded files
- Support hierarchical folder organization within divisions
- Maintain a complete, tamper-proof audit trail of all system actions
- Deliver in-app notifications for key events
- Ship production-ready with rate limiting, structured logging, and cloud deployment support

### Non-Goals
- Any AI/ML integration (RAGFlow, LLM, embeddings, chat)
- Frontend UI
- Real-time features (WebSockets, SSE)
- Email/SMS notifications — in-app only
- Multi-tenancy beyond division-level isolation

---

## 3. Tech Stack

| Layer | Technology | Notes |
|---|---|---|
| Language | Python 3.11+ | Use 3.11 for performance gains |
| Framework | FastAPI 0.110+ | Async-capable, OpenAPI built-in |
| ORM | SQLAlchemy 2.0 | Async ORM support |
| Database (dev) | SQLite | Simple local dev, file-based |
| Database (prod) | PostgreSQL 15+ | Recommended for cloud MVP |
| DB Driver | `asyncpg` (Postgres) / `aiosqlite` (SQLite) | Async drivers |
| Migrations | Alembic | Supports both SQLite and PostgreSQL |
| Auth | `python-jose` + `passlib[bcrypt]` | JWT + secure password hashing |
| Validation | Pydantic v2 | Request/response models |
| File Parsing | `python-docx`, `PyPDF2`, `openpyxl` | Text extraction for preview |
| Rate Limiting | `slowapi` | Built on limits library, FastAPI-native |
| Logging | `structlog` | Structured JSON logs for cloud ingestion |
| HTTP Client | `httpx` | For internal service calls if needed |
| Config | `pydantic-settings` | Type-safe env var parsing |
| Testing | `pytest` + `httpx` AsyncClient | Async-compatible test client |
| API Docs | Swagger UI (built-in) + Postman Collection | Auto-generated + manually exported |
| Process Manager | `gunicorn` + `uvicorn` workers | Production server |

---

## 4. Database Schema

### 4.1 Tables

**`roles`** — Defines user roles
```
id, name (unique), description, is_superadmin (bool), created_at, updated_at
```

**`permissions`** — Granular permission actions per module
```
id, module (Division/Folder/File/User/Role/AuditLog/Notification),
action (Create/Browse/Edit/Delete/Search/Approve/Export), description, created_at
```

**`role_permissions`** — Many-to-many join between roles and permissions
```
role_id (FK), permission_id (FK), created_at
PRIMARY KEY (role_id, permission_id)
```

**`divisions`** — Top-level organizational unit
```
id, name (unique), description, created_by (FK → users), created_at, updated_at
```

**`users`** — Application users
```
id, username (unique), email (unique), password_hash, full_name,
role_id (FK → roles), division_id (FK → divisions),
is_active (bool, default true), last_login_at,
failed_login_attempts (int, default 0), locked_until (timestamp, nullable),
created_at, updated_at
```
> `last_login_at`, `failed_login_attempts`, `locked_until` are added for brute-force lockout support.

**`refresh_tokens`** — Server-side refresh token registry for revocation
```
id, user_id (FK → users), token_hash (unique), expires_at,
revoked (bool, default false), ip_address, user_agent, created_at
```

**`folders`** — Hierarchical folders within a division
```
id, name, description, division_id (FK → divisions),
parent_folder_id (FK → folders, nullable for root),
path (computed e.g. "/Root/Legal/Contracts"),
created_by (FK → users), created_at, updated_at
UNIQUE (name, parent_folder_id, division_id)
```

**`files`** — Uploaded documents
```
id, name, original_filename, file_type (PDF/DOCX/XLSX),
file_path (server-side only, never exposed in API), file_size (bytes),
folder_id (FK → folders), division_id (FK → divisions),
uploaded_by (FK → users), status (pending/approved/rejected),
approved_by (FK → users, nullable), approved_at (nullable),
rejection_reason (nullable), checksum (SHA-256 of file content),
created_at, updated_at
```
> `checksum` enables duplicate file detection and integrity verification.

**`audit_logs`** — Immutable activity log (no UPDATE/DELETE on this table)
```
id, user_id (FK → users, nullable for system events), action (enum),
entity_type, entity_id, details (JSONB/JSON), ip_address, user_agent, created_at
```

**`notifications`** — In-app notification queue
```
id, user_id (FK → users), type (enum), title, message,
related_entity_type, related_entity_id (nullable),
is_read (bool, default false), created_at
```

### 4.2 Key Indexes
```sql
-- Users
CREATE INDEX idx_users_username ON users(username);
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_division ON users(division_id);
CREATE INDEX idx_users_role ON users(role_id);

-- Files
CREATE INDEX idx_files_division ON files(division_id);
CREATE INDEX idx_files_folder ON files(folder_id);
CREATE INDEX idx_files_status ON files(status);
CREATE INDEX idx_files_uploaded_by ON files(uploaded_by);
CREATE INDEX idx_files_created_at ON files(created_at DESC);

-- Folders
CREATE INDEX idx_folders_division ON folders(division_id);
CREATE INDEX idx_folders_parent ON folders(parent_folder_id);

-- Audit logs
CREATE INDEX idx_audit_user ON audit_logs(user_id);
CREATE INDEX idx_audit_action ON audit_logs(action);
CREATE INDEX idx_audit_entity ON audit_logs(entity_type, entity_id);
CREATE INDEX idx_audit_created ON audit_logs(created_at DESC);

-- Notifications
CREATE INDEX idx_notif_user ON notifications(user_id);
CREATE INDEX idx_notif_read ON notifications(user_id, is_read);

-- Refresh tokens
CREATE INDEX idx_rtoken_user ON refresh_tokens(user_id);
CREATE INDEX idx_rtoken_hash ON refresh_tokens(token_hash);
```

---

## 5. Project Structure

```
backend/
├── app/
│   ├── main.py                  # FastAPI app init, middleware, router registration
│   ├── config.py                # pydantic-settings BaseSettings, env parsing
│   ├── database.py              # Async SQLAlchemy engine, session factory
│   │
│   ├── models/                  # SQLAlchemy ORM models
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── role.py
│   │   ├── permission.py
│   │   ├── refresh_token.py
│   │   ├── division.py
│   │   ├── folder.py
│   │   ├── file.py
│   │   ├── audit_log.py
│   │   └── notification.py
│   │
│   ├── schemas/                 # Pydantic v2 request/response models
│   │   ├── __init__.py
│   │   ├── common.py            # PaginatedResponse, ErrorResponse
│   │   ├── auth.py
│   │   ├── user.py
│   │   ├── role.py
│   │   ├── division.py
│   │   ├── folder.py
│   │   ├── file.py
│   │   └── audit_log.py
│   │
│   ├── api/
│   │   ├── deps.py              # get_db, get_current_user, require_permission
│   │   └── v1/
│   │       ├── __init__.py
│   │       ├── router.py        # Aggregates all v1 routers
│   │       ├── auth.py
│   │       ├── users.py
│   │       ├── roles.py
│   │       ├── divisions.py
│   │       ├── folders.py
│   │       ├── files.py
│   │       ├── approvals.py
│   │       ├── audit_logs.py
│   │       └── notifications.py
│   │
│   ├── services/                # Business logic — no direct DB queries here
│   │   ├── auth_service.py
│   │   ├── user_service.py
│   │   ├── role_service.py
│   │   ├── division_service.py
│   │   ├── folder_service.py
│   │   ├── file_service.py
│   │   ├── approval_service.py
│   │   ├── notification_service.py
│   │   └── audit_service.py
│   │
│   ├── repositories/            # Data access layer (DB queries only)
│   │   ├── user_repo.py
│   │   ├── file_repo.py
│   │   ├── folder_repo.py
│   │   ├── audit_repo.py
│   │   └── notification_repo.py
│   │
│   ├── core/
│   │   ├── security.py          # JWT create/verify, bcrypt, token blacklist
│   │   ├── permissions.py       # RBAC check dependency
│   │   ├── rate_limiter.py      # slowapi limiter instance & strategies
│   │   ├── logging.py           # structlog configuration, request_id middleware
│   │   └── exceptions.py        # Custom exception classes + global handlers
│   │
│   └── utils/
│       ├── file_handler.py      # Secure upload path generation, storage, deletion
│       ├── document_parser.py   # PDF/DOCX/XLSX text extraction
│       ├── checksum.py          # SHA-256 file hashing
│       └── validators.py        # File type/size validation
│
├── alembic/
│   ├── versions/                # Migration files (one per schema change)
│   └── env.py                   # Async-compatible Alembic env
│
├── tests/
│   ├── conftest.py              # Async test client, test DB setup/teardown
│   ├── factories/               # Test data factories (factory_boy or manual)
│   ├── unit/
│   │   ├── test_security.py
│   │   ├── test_file_validator.py
│   │   └── test_permission_logic.py
│   └── integration/
│       ├── test_auth.py
│       ├── test_users.py
│       ├── test_files.py
│       ├── test_approvals.py
│       ├── test_folders.py
│       ├── test_divisions.py
│       ├── test_audit_logs.py
│       └── test_notifications.py
│
├── scripts/
│   ├── seed.py                  # Initial roles, permissions, admin user
│   └── generate_postman.py      # Auto-export Postman collection from OpenAPI spec
│
├── uploads/                     # Local file storage (bind-mounted in Docker)
├── logs/                        # Structured log output (bind-mounted in Docker)
│
├── docker/
│   ├── Dockerfile               # Production-optimized image
│   ├── Dockerfile.dev           # Dev image with hot-reload
│   └── entrypoint.sh            # Runs migrations + seed before server start
│
├── .env.example                 # Template for all required env vars
├── .env                         # Local dev (git-ignored)
├── requirements.txt             # Pinned production dependencies
├── requirements-dev.txt         # Dev + test extras
├── alembic.ini
├── pyproject.toml               # Tool config (pytest, ruff, mypy)
└── README.md
```

---

## 6. API Endpoints Specification

All endpoints are prefixed with `/api/v1`. All protected routes require `Authorization: Bearer <access_token>`.

### 6.1 Authentication

| Method | Path | Description | Auth | Rate Limit |
|---|---|---|---|---|
| POST | `/auth/login` | Login, returns access + refresh tokens | No | 10 req/min per IP |
| POST | `/auth/logout` | Revoke refresh token | Yes | — |
| POST | `/auth/refresh` | Get new access token via refresh token | Refresh token | 20 req/min per IP |
| GET | `/auth/me` | Current user profile | Yes | — |
| PUT | `/auth/me/password` | Change own password | Yes | 5 req/min per user |

### 6.2 Users (Superadmin only)

| Method | Path | Description |
|---|---|---|
| GET | `/users` | List users — paginated, filter by division/role/status/search |
| POST | `/users` | Create user with role and division assignment |
| GET | `/users/{id}` | Get user detail |
| PUT | `/users/{id}` | Update name, role, division, active status |
| DELETE | `/users/{id}` | Soft-delete (set is_active=false) |

### 6.3 Roles & Permissions (Superadmin only)

| Method | Path | Description |
|---|---|---|
| GET | `/roles` | List roles with assigned user count |
| POST | `/roles` | Create role, assign permissions |
| GET | `/roles/{id}` | Get role with full permissions list |
| PUT | `/roles/{id}` | Update name, description, permissions |
| DELETE | `/roles/{id}` | Delete role — blocked if users are assigned |
| GET | `/permissions` | List all permissions grouped by module |

### 6.4 Divisions

| Method | Path | Description | Access |
|---|---|---|---|
| GET | `/divisions` | List divisions (users see only their own) | Authenticated |
| POST | `/divisions` | Create division | Superadmin |
| GET | `/divisions/{id}` | Division detail + file/folder count | Own division |
| PUT | `/divisions/{id}` | Rename/update description | Superadmin |
| DELETE | `/divisions/{id}` | Delete division (blocked if folders/files exist) | Superadmin |

### 6.5 Folders

| Method | Path | Description |
|---|---|---|
| GET | `/folders` | List folders in user's division, filter by `parent_folder_id` |
| POST | `/folders` | Create folder (root or nested under parent) |
| GET | `/folders/{id}` | Folder metadata |
| PUT | `/folders/{id}` | Rename or move to different parent |
| DELETE | `/folders/{id}` | Delete folder + all descendants + files (cascading) |
| GET | `/folders/{id}/tree` | Full subtree as nested JSON |
| GET | `/folders/{id}/contents` | Direct children only (subfolders + files list) |

### 6.6 Files

| Method | Path | Description |
|---|---|---|
| GET | `/files` | List files in division — paginated, sortable, filterable by status/type/folder/date |
| POST | `/files/upload` | Upload file via multipart/form-data |
| GET | `/files/{id}` | File metadata (no physical path in response) |
| PUT | `/files/{id}` | Update display name or move to different folder |
| DELETE | `/files/{id}` | Delete file record + remove from storage |
| GET | `/files/{id}/download` | Stream file as attachment (authenticated) |
| GET | `/files/{id}/preview` | Return extracted text content |
| GET | `/files/recent` | Last 20 files uploaded in user's division |
| GET | `/files/search` | Search by filename within user's division |
| GET | `/files/my-uploads` | Paginated list of files uploaded by current user |

### 6.7 Approvals (Superadmin only)

| Method | Path | Description |
|---|---|---|
| GET | `/approvals/pending` | Pending files in superadmin's division, paginated |
| POST | `/approvals/{file_id}/approve` | Approve file, trigger notification |
| POST | `/approvals/{file_id}/reject` | Reject with mandatory `reason` field, trigger notification |
| GET | `/approvals/history` | All past decisions, filter by decision/date/approver |

### 6.8 Audit Logs (Superadmin only)

| Method | Path | Description |
|---|---|---|
| GET | `/audit-logs` | Paginated list, filter by user/action/entity/date range |
| GET | `/audit-logs/{id}` | Single log entry detail |
| GET | `/audit-logs/export` | Export as CSV, max 30-day range per export |

### 6.9 Notifications

| Method | Path | Description |
|---|---|---|
| GET | `/notifications` | Current user's notifications, paginated, filter by `is_read` |
| GET | `/notifications/count` | Unread count only (for notification badge) |
| PUT | `/notifications/{id}/read` | Mark one as read |
| PUT | `/notifications/read-all` | Mark all as read |
| DELETE | `/notifications/{id}` | Delete single notification |
| DELETE | `/notifications/clear-all` | Delete all current user's notifications |

### 6.10 Health & Observability

| Method | Path | Description | Auth |
|---|---|---|---|
| GET | `/health` | Basic liveness probe — returns `{"status": "ok"}` | No |
| GET | `/health/ready` | Readiness probe — checks DB connection | No |

> These endpoints are used by cloud load balancers and container orchestrators.

---

## 7. Core Business Logic

### 7.1 Authentication & Authorization

- Passwords hashed with bcrypt cost factor 12 minimum
- Access tokens: JWT (HS256), TTL 30 minutes, contains `user_id`, `role_id`, `division_id`, `jti` (unique token ID)
- Refresh tokens: JWT (HS256), TTL 7 days; hash of token stored in `refresh_tokens` table for revocation
- On logout: refresh token entry marked `revoked = true` in DB
- On access token use: no DB hit needed (stateless); on refresh: DB lookup to verify not revoked
- Division isolation: enforced in the service layer on every query — `division_id` from token is injected as filter, never taken from request body for data access

### 7.2 Account Lockout (Brute-Force Protection)

- Track `failed_login_attempts` per user in DB
- After **5 consecutive failures**: lock account for 15 minutes (`locked_until = now + 15min`)
- On successful login: reset `failed_login_attempts = 0`, set `last_login_at`
- Lockout status checked before password verification, returns HTTP 423 (Locked) with `retry_after` seconds
- This is in addition to (not replacing) IP-based rate limiting at the route level

### 7.3 RBAC Permission Model

Permissions follow `{module}.{action}` naming: `file.upload`, `file.approve`, `folder.create`, `audit_log.export`, etc. The `require_permission("file.upload")` FastAPI dependency resolves the current user's role permissions from DB and returns HTTP 403 if not present. Superadmin roles (`is_superadmin = true`) bypass all permission checks.

### 7.4 File Upload Flow

1. `POST /files/upload` receives `multipart/form-data` with binary file + fields: `folder_id`, `display_name`
2. Validate: file extension (PDF/DOCX/XLSX), MIME type verification, file size ≤ 10 MB
3. Compute SHA-256 checksum; check for duplicate within same folder (same checksum + folder_id = HTTP 409)
4. Save to `uploads/{division_id}/{folder_id}/{uuid4}_{sanitized_original_name}`
5. Create `files` record with `status = pending`
6. Write `UPLOAD_FILE` audit log entry
7. Create notifications for all active superadmin users in same division

### 7.5 Approval Workflow State Machine

```
pending ──[approve]──▶ approved
pending ──[reject]───▶ rejected
approved / rejected    (terminal — no further transitions)
```

- Attempting to approve/reject a non-pending file returns HTTP 409 Conflict
- `reject` requires a non-empty `reason` string (validated by Pydantic, min 10 chars)
- Both actions write an audit log and create a notification for the original uploader

### 7.6 Folder Hierarchy

- Folders can be nested to unlimited depth within a division
- `path` is computed on create/rename/move: parent's path + "/" + folder name, stored as denormalized string for fast breadcrumb rendering
- On folder rename or move: all descendant `path` values are updated in a single transaction
- Deleting a folder is a cascading hard delete of all descendants and their files (DB + filesystem), wrapped in a DB transaction with filesystem cleanup on commit
- Folder name uniqueness enforced per `(parent_folder_id, division_id)` pair

### 7.7 Audit Logging

`audit_service.log()` is called inside the service layer after every successful mutation. It runs in the same DB transaction so audit entries are never orphaned. The `audit_logs` table has no application-level UPDATE or DELETE permissions — it is append-only.

Logged action constants: `LOGIN`, `LOGOUT`, `LOGIN_FAILED`, `ACCOUNT_LOCKED`, `CREATE_USER`, `UPDATE_USER`, `DELETE_USER`, `CREATE_ROLE`, `UPDATE_ROLE`, `DELETE_ROLE`, `CREATE_DIVISION`, `UPDATE_DIVISION`, `DELETE_DIVISION`, `CREATE_FOLDER`, `UPDATE_FOLDER`, `DELETE_FOLDER`, `UPLOAD_FILE`, `UPDATE_FILE`, `DELETE_FILE`, `APPROVE_FILE`, `REJECT_FILE`, `EXPORT_AUDIT_LOG`.

---

## 8. Request & Response Conventions

### Standard Response Envelope

**Single item:**
```json
{
  "data": { ... },
  "meta": { "request_id": "uuid" }
}
```

**Paginated list:**
```json
{
  "data": [ ... ],
  "meta": {
    "page": 1,
    "per_page": 20,
    "total": 154,
    "total_pages": 8,
    "request_id": "uuid"
  }
}
```

**Error:**
```json
{
  "error": {
    "code": "FILE_ALREADY_EXISTS",
    "message": "A file with identical content already exists in this folder.",
    "detail": null
  },
  "meta": { "request_id": "uuid" }
}
```

### Query Parameters for List Endpoints

All list endpoints support: `page` (default 1), `per_page` (default 20, max 100), `sort_by`, `sort_order` (asc/desc), plus resource-specific filters documented per endpoint.

### HTTP Status Codes

| Code | Usage |
|---|---|
| 200 | Success (GET, PUT, DELETE) |
| 201 | Resource created (POST) |
| 204 | No content (DELETE with no body) |
| 400 | Bad request / invalid input |
| 401 | Missing or invalid token |
| 403 | Authenticated but insufficient permission |
| 404 | Resource not found |
| 409 | Conflict (duplicate, wrong state) |
| 413 | File too large |
| 422 | Pydantic validation error |
| 423 | Account locked |
| 429 | Rate limit exceeded |
| 500 | Internal server error |
| 503 | Service temporarily unavailable |

---

## 9. Security & Rate Limiting

### 9.1 Rate Limiting

Implemented via `slowapi` (Redis-backed in production, in-memory for dev).

| Endpoint / Scope | Limit | Key |
|---|---|---|
| `POST /auth/login` | 10 req / 1 min | IP address |
| `POST /auth/refresh` | 20 req / 1 min | IP address |
| `PUT /auth/me/password` | 5 req / 1 min | User ID |
| `POST /files/upload` | 30 req / 1 min | User ID |
| All other endpoints | 200 req / 1 min | User ID |
| Global fallback | 500 req / 1 min | IP address |

Rate limit response: HTTP 429 with `Retry-After` header (seconds until reset) and body:
```json
{ "error": { "code": "RATE_LIMIT_EXCEEDED", "message": "Too many requests. Retry after 45 seconds." } }
```

### 9.2 Security Hardening Checklist

**Input & Storage**
- File type validated by both extension AND MIME type (`python-magic`), not filename alone
- All upload paths generated server-side (UUID-based); original filename sanitized and stored separately in DB only
- No filesystem paths exposed in any API response — files served exclusively through `/files/{id}/download`
- Path traversal prevention: `pathlib.Path.resolve()` used to validate all constructed paths stay within `UPLOAD_DIR`
- SQL injection: 100% SQLAlchemy ORM — no raw SQL string interpolation

**Headers (production)**
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Strict-Transport-Security: max-age=31536000; includeSubDomains` (HTTPS enforced at LB level)
- `Content-Security-Policy: default-src 'none'` (API-only, no HTML)

**Auth**
- JWT `SECRET_KEY` minimum 32 bytes, generated with `secrets.token_hex(32)`
- JWT `exp` (expiry) and `iat` (issued-at) claims always set and validated
- Refresh tokens stored only as SHA-256 hash — plaintext never persisted
- Passwords never returned in any response — enforced at Pydantic schema level with `model_config = {"exclude": {"password_hash"}}`

**CORS**
- In production: `allow_origins` set to specific frontend domain only, never `"*"`
- `allow_credentials = True` only when needed; cookie-based auth not used (JWT header only)

---

## 10. Error Handling & Logging

### 10.1 Structured Logging

All logs output as **JSON** (production) or human-readable (dev) using `structlog`. Each log entry includes:

```json
{
  "timestamp": "2026-02-22T10:30:00.000Z",
  "level": "info",
  "event": "file.uploaded",
  "request_id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
  "user_id": 42,
  "division_id": 3,
  "file_id": 101,
  "file_size": 204800,
  "duration_ms": 312,
  "ip": "203.0.113.45"
}
```

**Request ID middleware**: A UUID is generated per request, attached to the request state, included in all log lines during that request lifecycle, and returned in every response as `X-Request-ID` header and in the `meta.request_id` response field. This enables full request tracing in cloud log aggregators.

### 10.2 Log Levels

| Level | Usage |
|---|---|
| `DEBUG` | Dev only — query details, internal state |
| `INFO` | Normal operations: login, upload, approval |
| `WARNING` | Failed login attempts, rate limit approaching, validation errors |
| `ERROR` | Exceptions caught, 5xx responses, filesystem errors |
| `CRITICAL` | DB connection lost, startup failures |

### 10.3 Global Exception Handlers

Registered on FastAPI app startup:

- `RequestValidationError` → HTTP 422, structured error body
- `HTTPException` → Pass-through with standard error envelope
- `SQLAlchemyError` → HTTP 503 in prod (detail hidden), full trace in logs
- `OSError` (filesystem) → HTTP 500, alert logged, detail hidden from client
- `Exception` (catch-all) → HTTP 500, alert logged with full traceback

No raw Python exceptions or tracebacks ever reach the client in production (`ENVIRONMENT=production`).

### 10.4 Cloud Log Destinations

| Cloud | Service |
|---|---|
| AWS | CloudWatch Logs (via stdout → awslogs driver) |
| GCP | Cloud Logging (stdout JSON auto-ingested) |
| Azure | Azure Monitor / Log Analytics (via stdout) |

All three work with stdout JSON logging — no additional agent required when using managed container services (ECS, Cloud Run, Container Apps).

---

## 11. API Documentation

### 11.1 Swagger / OpenAPI (Built-in)

FastAPI auto-generates interactive Swagger UI at `/docs` and ReDoc at `/redoc`.

Requirements for every endpoint:

- `summary` and `description` defined on each route
- `response_model` set with proper Pydantic schema
- Error responses documented via `responses={403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}}`
- Request body examples defined via `openapi_examples` in Pydantic models
- All query parameters annotated with `Query(description="...")` and example values
- Tags assigned per module for grouping: `auth`, `users`, `roles`, `divisions`, `folders`, `files`, `approvals`, `audit-logs`, `notifications`, `health`

In production: Swagger UI disabled (`docs_url=None`) and re-enabled only behind internal VPN or with a secret path to avoid exposing endpoint details.

### 11.2 Postman Collection

A Postman Collection v2.1 JSON is auto-generated from the OpenAPI spec via `scripts/generate_postman.py` (uses `openapi-to-postmanv2` logic) and committed to the repo at `docs/DMS_API.postman_collection.json`.

The collection includes:

- All 44+ endpoints organized in folders matching API modules
- Environment variables: `{{base_url}}`, `{{access_token}}`, `{{refresh_token}}`, `{{admin_username}}`, `{{admin_password}}`
- Pre-request scripts: auto-refresh access token if expired
- Test scripts on key endpoints: assert HTTP status, validate response schema, save token to environment variable on login
- Example request bodies for all POST/PUT endpoints
- Example file upload request (binary body for upload endpoint)

**Collection environments provided:**
- `DMS_Local.postman_environment.json` — `base_url = http://localhost:8000`
- `DMS_Production.postman_environment.json` — `base_url = https://api.yourdomain.com`

---

## 12. Environment Configuration

### 12.1 `.env.example` (full)

```env
# ── App ──────────────────────────────────────────────
ENVIRONMENT=development           # development | production
APP_NAME=DMS Backend
APP_VERSION=1.0.0
DEBUG=false

# ── Database ─────────────────────────────────────────
DATABASE_URL=sqlite+aiosqlite:///./dms.db
# For PostgreSQL (production):
# DATABASE_URL=postgresql+asyncpg://user:password@host:5432/dms_db
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20

# ── Auth ─────────────────────────────────────────────
SECRET_KEY=replace-with-secrets-token-hex-32-output
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# ── File Storage ─────────────────────────────────────
UPLOAD_DIR=./uploads
MAX_UPLOAD_SIZE_MB=10
ALLOWED_EXTENSIONS=pdf,docx,xlsx

# ── Rate Limiting ────────────────────────────────────
RATE_LIMIT_STORAGE_URI=memory://
# For Redis (production): redis://localhost:6379/0

# ── CORS ─────────────────────────────────────────────
ALLOWED_ORIGINS=http://localhost:3000
# Production: ALLOWED_ORIGINS=https://app.yourdomain.com

# ── Logging ──────────────────────────────────────────
LOG_LEVEL=INFO
LOG_FORMAT=json                  # json | console

# ── Server ───────────────────────────────────────────
HOST=0.0.0.0
PORT=8000
WORKERS=4                        # Gunicorn worker count
```

### 12.2 Config Module

`app/config.py` uses `pydantic-settings` `BaseSettings`:
- Parses all values from env with type coercion
- Validates required fields at startup — app refuses to start if `SECRET_KEY` is missing or too short (<32 chars)
- Provides computed properties: `is_production`, `database_is_postgres`, `cors_origins_list`

---

## 13. Cloud Deployment (AWS / GCP / Azure)

### 13.1 Docker Image

**`docker/Dockerfile`** (production):
```dockerfile
FROM python:3.11-slim AS builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim
WORKDIR /app
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY . .
RUN adduser --disabled-password --gecos '' appuser && chown -R appuser /app
USER appuser
EXPOSE 8000
ENTRYPOINT ["./docker/entrypoint.sh"]
```

**`docker/entrypoint.sh`**:
```bash
#!/bin/sh
set -e
echo "Running database migrations..."
alembic upgrade head
echo "Seeding initial data (idempotent)..."
python scripts/seed.py
echo "Starting server..."
exec gunicorn app.main:app \
  -k uvicorn.workers.UvicornWorker \
  --workers ${WORKERS:-4} \
  --bind 0.0.0.0:${PORT:-8000} \
  --access-logfile - \
  --error-logfile - \
  --log-level ${LOG_LEVEL:-info}
```

### 13.2 AWS Deployment (Recommended)

**Option A — ECS Fargate (Recommended for MVP)**

```
Route 53 → ALB (HTTPS) → ECS Fargate (DMS container)
                                ↓
                          RDS PostgreSQL
                                ↓
                           EFS (uploads volume)
```

- **ECS Task**: 1 vCPU, 2GB RAM per task; target 2 tasks minimum for HA
- **RDS**: PostgreSQL 15, `db.t3.medium`, Multi-AZ optional for MVP
- **EFS**: Elastic File System mounted at `/app/uploads` for persistent file storage shared across tasks
- **ALB**: HTTPS termination, SSL cert via ACM (free), HTTP → HTTPS redirect
- **ECR**: Docker image registry; CI/CD pushes on merge to main
- **Secrets Manager**: Store `SECRET_KEY`, `DATABASE_URL` — injected as env vars in task definition
- **CloudWatch**: Logs auto-ingested from stdout (awslogs log driver)

**Option B — App Runner** (simpler, good for early MVP with single task)

**Environment variables**: Set in ECS Task Definition from Secrets Manager references — never hardcoded in image.

### 13.3 GCP Deployment

```
Cloud DNS → Cloud Load Balancer (HTTPS) → Cloud Run
                                               ↓
                                      Cloud SQL PostgreSQL
                                               ↓
                                          Cloud Storage (uploads)
```

- **Cloud Run**: Auto-scaling, 1 vCPU / 2GB, min instances = 1 to avoid cold starts
- **Cloud SQL**: PostgreSQL 15, `db-g1-small`
- **Cloud Storage**: GCS bucket for file uploads (requires switching `file_handler.py` from local to GCS client — see note below)
- **Secret Manager**: Store all secrets, mounted as env vars in Cloud Run
- **Cloud Logging**: stdout JSON auto-ingested

### 13.4 Azure Deployment

```
Azure DNS → Application Gateway (HTTPS) → Azure Container Apps
                                                ↓
                                       Azure Database for PostgreSQL
                                                ↓
                                          Azure Blob Storage (uploads)
```

- **Container Apps**: Serverless containers, auto-scale, min replicas = 1
- **Azure DB for PostgreSQL**: Flexible Server, `Burstable B2s`
- **Key Vault**: Secrets management
- **Azure Monitor + Log Analytics**: Log ingestion from stdout

### 13.5 File Storage Note for Cloud

The default local filesystem storage works fine for **single-instance** deployments (App Runner, single Cloud Run revision, single ECS task). For **multi-instance** horizontal scaling, files must be stored on shared storage:

- **AWS**: EFS (recommended) or S3 with `boto3` in `file_handler.py`
- **GCP**: GCS with `google-cloud-storage`
- **Azure**: Azure Blob with `azure-storage-blob`

The `file_handler.py` interface is designed with an abstract backend so the storage layer can be swapped without changing service code:

```python
# app/utils/file_handler.py
class FileStorageBackend(ABC):
    async def save(self, file: UploadFile, path: str) -> str: ...
    async def delete(self, path: str) -> None: ...
    async def stream(self, path: str) -> AsyncGenerator[bytes, None]: ...

class LocalFileStorage(FileStorageBackend): ...   # default
class S3FileStorage(FileStorageBackend): ...      # AWS
class GCSFileStorage(FileStorageBackend): ...     # GCP
```

Backend selected at startup based on `FILE_STORAGE_BACKEND` env var (`local` | `s3` | `gcs` | `azure`).

### 13.6 CI/CD Pipeline (GitHub Actions)

```yaml
# .github/workflows/deploy.yml
on:
  push:
    branches: [main]

jobs:
  test:       # Run pytest, fail if coverage < 80%
  lint:       # ruff + mypy type checking
  build:      # docker build + push to registry (ECR/GCR/ACR)
  deploy:     # Update ECS service / Cloud Run / Container App
```

---

## 14. Development Phases

### Phase 1 — Foundation (Days 1–5)
- Project scaffold with all directories, `pyproject.toml`, `requirements.txt`
- SQLAlchemy async models for all tables + Alembic initial migration
- `pydantic-settings` config with startup validation
- JWT auth endpoints: login, logout, refresh, me, change-password
- RBAC `require_permission` dependency
- Account lockout logic (failed attempts tracking)
- `structlog` + request ID middleware
- Database seed script (idempotent)

**Exit criteria:** Login returns tokens; `GET /auth/me` returns user; protected route returns 403 without token; 6th failed login locks account; all log lines are JSON with request_id.

### Phase 2 — File Management (Days 6–12)
- File upload with MIME type + extension + size validation
- SHA-256 checksum + duplicate detection
- `LocalFileStorage` backend with abstract interface
- File CRUD, download (streaming), preview (text extraction)
- Approval workflow endpoints + state machine validation
- Notification creation on upload and approval events
- Rate limiting on upload endpoint

**Exit criteria:** Upload → appears pending → superadmin approves → uploader notification created → file downloadable; duplicate upload returns 409; oversized upload returns 413.

### Phase 3 — Folder & Division Management (Days 13–17)
- Division CRUD
- Folder CRUD with path computation
- Folder tree and contents endpoints
- Cascade delete (folder → subfolders → files + filesystem)
- Division isolation enforced and tested

**Exit criteria:** Nested folder tree correctly returned; Division A user gets 403 on Division B folder; folder delete cascades correctly.

### Phase 4 — Users, Roles & Admin (Days 18–22)
- User CRUD (superadmin only)
- Role CRUD with permission assignment
- Permission list endpoint
- Audit log list + CSV export endpoint
- Notification management endpoints
- `GET /health` and `GET /health/ready`

**Exit criteria:** Superadmin creates user with custom role; role permission change reflected on next request; audit log CSV downloads correctly; health endpoints return 200.

### Phase 5 — MVP Hardening (Days 23–30)
- Security headers middleware
- `slowapi` rate limiting on all configured routes (with Redis in prod)
- Abstract file storage backends (S3/GCS/Azure stubs)
- Docker image (production + dev)
- `docker/entrypoint.sh` with migration + seed
- `scripts/generate_postman.py` + export Postman collection
- Full Swagger annotation pass (all routes documented with examples)
- Unit tests for all service methods
- Integration tests for all routes (target >80% coverage)
- `pyproject.toml` CI config (ruff lint, mypy, pytest with coverage)
- `README.md` with local dev setup + deployment guide

**Exit criteria:** All tests passing, coverage ≥ 80%; Docker image builds and runs with migrations applied; Postman collection imports and login flow works; all rate limit rules enforced.

---

## 15. Testing Strategy

### 15.1 Unit Tests (`tests/unit/`)
- JWT token creation, expiry, and validation
- bcrypt password hashing and verification
- File type/MIME/size validators
- Permission logic (superadmin bypass, module.action matching)
- Checksum computation
- Path traversal prevention in file handler

### 15.2 Integration Tests (`tests/integration/`)
Full request/response cycle using `httpx.AsyncClient` with an async in-memory SQLite test DB, reset between each test module.

**Critical flows to cover:**

Full upload → approval flow:
```
POST /auth/login (admin)
→ POST /files/upload
→ GET /approvals/pending (verify file appears)
→ POST /approvals/{id}/approve
→ GET /notifications (verify uploader notified)
→ GET /files/{id}/download (verify accessible)
```

RBAC enforcement:
```
Login as Staff user
→ GET /users → expect 403
→ GET /approvals/pending → expect 403
→ POST /files/upload → expect 201 (if permitted)
→ GET /files (other division) → expect empty results or 403
```

Rate limit:
```
POST /auth/login × 11 within 1 minute → 11th returns 429 with Retry-After
```

Account lockout:
```
POST /auth/login with wrong password × 6 → returns 423 with retry_after
```

### 15.3 Coverage Requirements

| Area | Minimum |
|---|---|
| Services (business logic) | 90% |
| API routes | 85% |
| Utils (validators, file handler) | 85% |
| Overall | 80% |

---

## 16. Performance Targets

| Metric | Target |
|---|---|
| API response time (list, paginated) | < 300ms (p95) |
| File upload (10MB) | < 10 seconds |
| File download (10MB, streaming) | < 5 seconds to first byte |
| Concurrent users | 50+ without degradation |
| Audit log export (10k rows, CSV) | < 5 seconds |
| DB connection pool exhaustion | Never — pool_size=10, max_overflow=20 |
| Health check response | < 50ms |

---

## 17. MVP Launch Checklist

### Infrastructure
- [ ] PostgreSQL provisioned on chosen cloud (RDS/Cloud SQL/Azure DB)
- [ ] Container registry set up (ECR/GCR/ACR) and image pushed
- [ ] Container service deployed (ECS Fargate / Cloud Run / Container Apps)
- [ ] HTTPS enabled with valid SSL certificate (ACM/GCP-managed/Azure-managed)
- [ ] Custom domain configured and DNS propagated
- [ ] Shared file storage configured for multi-instance (EFS/GCS/Blob) OR single-instance confirmed
- [ ] Secrets stored in secrets manager (not in env file on server)
- [ ] `ENVIRONMENT=production` set — Swagger UI disabled or restricted

### Security
- [ ] `SECRET_KEY` is 32+ bytes, randomly generated, stored in secrets manager
- [ ] `ALLOWED_ORIGINS` set to specific frontend domain only
- [ ] Rate limiting using Redis (not in-memory) for multi-instance correctness
- [ ] All uploaded files require authentication to access — no public URLs
- [ ] DB not publicly accessible — only reachable from container's VPC/subnet
- [ ] `DEBUG=false` in production

### Observability
- [ ] Logs flowing to cloud log aggregator (CloudWatch/Cloud Logging/Azure Monitor)
- [ ] Health check endpoints responding correctly (`/health`, `/health/ready`)
- [ ] Load balancer health checks configured against `GET /health`
- [ ] Alert configured on 5xx error rate > 1% or health check failures

### Documentation
- [ ] Swagger available at internal/restricted URL for frontend team
- [ ] Postman collection exported and shared with team (`docs/DMS_API.postman_collection.json`)
- [ ] Both environment files provided (`DMS_Local` and `DMS_Production`)
- [ ] `README.md` includes: local dev setup, env var reference, deployment steps

### Data
- [ ] Seed script run and verified in production (superadmin account active)
- [ ] Initial divisions and roles created for launch
- [ ] Superadmin password changed from default on first login

### Testing
- [ ] All integration tests passing against production DB (staging run)
- [ ] Manual Postman smoke test: login → upload → approve → download
- [ ] Rate limiting verified (attempt 11 logins → get 429)
- [ ] File size limit verified (upload > 10MB → get 413)
- [ ] Cross-division isolation verified (user in Div A cannot see Div B files)

---

## 18. Seed Data

`scripts/seed.py` is idempotent — safe to run multiple times. Uses `get or create` pattern. Creates:

**Permissions** (all module × action combinations):
- Modules: Division, Folder, File, User, Role, AuditLog, Notification
- Actions: Create, Browse, Edit, Delete, Search, Approve, Export

**Roles:**
- `Superadmin` — `is_superadmin=true`, all permissions
- `Staff` — `file.upload`, `file.browse`, `file.search`, `file.download`, `folder.browse`, `division.browse`, `notification.browse`

**Division:** `General`

**User:** `admin` / `admin@dms.local` / `Admin@123!` — Superadmin role, General division

> **Action required post-deploy:** Log in as admin and change password immediately.

---
