# AGENTS.md — DMS Backend API

Guidance for agentic coding agents working in this repository.

---

## Repository Layout

```
dms_api/
├── AGENTS.md
├── backend/                  # All source code lives here
│   ├── app/
│   │   ├── main.py           # FastAPI entry point
│   │   ├── config.py         # Pydantic-settings configuration
│   │   ├── database.py       # Async engine + session factory
│   │   ├── api/
│   │   │   ├── deps.py       # Auth + RBAC FastAPI dependencies
│   │   │   └── v1/           # Route handlers (one file per domain)
│   │   ├── models/           # SQLAlchemy 2.0 ORM models
│   │   ├── schemas/          # Pydantic v2 request/response schemas
│   │   ├── services/         # Business logic layer
│   │   ├── repositories/     # Data access layer (SQL queries)
│   │   ├── core/             # Security, logging, permissions, exceptions
│   │   └── utils/            # File validation, checksums, parsing
│   ├── tests/
│   │   ├── conftest.py       # Fixtures (in-memory SQLite, AsyncClient)
│   │   ├── helpers.py        # Seed helpers shared across tests
│   │   ├── unit/             # Pure logic tests (no DB/HTTP)
│   │   └── integration/      # Full HTTP round-trip tests
│   ├── alembic/              # Database migrations
│   ├── scripts/seed.py       # Dev DB seed
│   ├── pyproject.toml        # Tool config (pytest, ruff, mypy, coverage)
│   ├── requirements.txt
│   └── requirements-dev.txt
```

All commands below assume the working directory is `backend/`.

---

## Environment Setup

```bash
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux / macOS

pip install -r requirements-dev.txt

# Copy and populate .env (SECRET_KEY is required)
cp .env.example .env
```

`SECRET_KEY` must be at least 32 characters. Generate one with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## Development Server

```bash
uvicorn app.main:app --reload --port 8000
```

Swagger UI available at `http://localhost:8000/docs` (dev only).

---

## Testing

All commands run from `backend/`.

```bash
# Run the full test suite
python -m pytest

# Run a single test file
python -m pytest tests/integration/test_auth.py -v

# Run a single test by name
python -m pytest tests/integration/test_auth.py::TestAuthLogin::test_login_success -v

# Unit tests only
python -m pytest tests/unit/ -v

# Integration tests only
python -m pytest tests/integration/ -v

# With coverage (must reach 80%)
python -m pytest --cov=app --cov-report=term-missing

# Stop on first failure
python -m pytest -x
```

pytest configuration is in `pyproject.toml`:
- `asyncio_mode = "auto"` — all async test functions run automatically
- `testpaths = ["tests"]`
- `addopts = "-v --tb=short"`

---

## Linting and Type Checking

```bash
# Lint (ruff — line length 120, Python 3.11 target)
ruff check app/ tests/

# Auto-fix lint issues
ruff check --fix app/ tests/

# Type checking
mypy app/

# Format check (ruff also handles formatting)
ruff format --check app/ tests/

# Format in place
ruff format app/ tests/
```

Ruff rule sets enabled: `E`, `W`, `F`, `I` (isort), `N` (naming), `UP` (pyupgrade), `B` (bugbear), `SIM` (simplify). `E501` (line too long) is ignored — line length 120 is enforced separately.

---

## Database Migrations

```bash
# Auto-generate a migration after model changes
alembic revision --autogenerate -m "short description"

# Apply all pending migrations
alembic upgrade head

# Rollback one step
alembic downgrade -1
```

---

## Code Style Guidelines

### General

- Python **3.11+** syntax and features only.
- All files start with `from __future__ import annotations`.
- Every module has a one-line docstring: `"""DMS Backend API - <Module Name>."""`
- Maximum line length: **120 characters**.
- Use **type annotations everywhere** — `mypy` runs with `disallow_untyped_defs = true`.

### Imports

Follow isort with `known-first-party = ["app"]`. Ordering:
1. Standard library
2. Third-party packages
3. `app.*` internal imports

Avoid star imports. For `TYPE_CHECKING`-only imports use the guard:

```python
from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from app.models.role import Role
```

Avoid circular imports by using `TYPE_CHECKING` guards or local imports inside methods (see `user_repo.py` importing `Role` inside a method body).

### Naming Conventions

| Artifact | Convention | Example |
|---|---|---|
| Files | `snake_case` | `auth_service.py` |
| Classes | `PascalCase` | `AuthService`, `UserRepository` |
| Functions / methods | `snake_case` | `get_by_username` |
| Variables | `snake_case` | `access_token` |
| Constants | `UPPER_SNAKE_CASE` | `MAX_FAILED_ATTEMPTS` |
| Pydantic schemas | `PascalCase` + suffix | `UserCreate`, `UserResponse`, `UserListResponse` |
| ORM models | `PascalCase` (singular) | `User`, `RefreshToken` |

### Pydantic Schemas

- Separate schemas for create (`*Create`), update (`*Update`), and response (`*Response`, `*ListResponse`).
- Response schemas include `model_config = {"from_attributes": True}` for ORM serialization.
- All responses are wrapped in `SingleResponse[T]` or `PaginatedResponse[T]` from `app.schemas.common`.
- Errors use `ErrorResponse` with `ErrorDetail(code, message, detail)`.

### SQLAlchemy Models

- Use `Mapped[T]` / `mapped_column()` (SQLAlchemy 2.0 style) exclusively. No legacy `Column()`.
- Inherit from `AsyncAttrs, Base`.
- Soft relationships use `lazy="selectin"` and `TYPE_CHECKING` imports.
- Boolean comparisons in `.where()` clauses use `== True` / `== False` with `# noqa: E712`.
- Timestamps use `DateTime(timezone=True)` with `server_default=func.now()`.

### Services and Repositories

- **Repository** (`*Repository`): only raw SQL / ORM operations, no business logic. Takes `AsyncSession` in `__init__`.
- **Service** (`*Service`): business logic, orchestrates repositories, raises domain exceptions, writes audit logs.
- **Routers** (`app/api/v1/*.py`): instantiate the service from `db` session, call it, and return a response envelope. No business logic in routers.

### Error Handling

Use the custom exception hierarchy from `app.core.exceptions`:

| Exception | HTTP | Code |
|---|---|---|
| `NotFoundException` | 404 | `NOT_FOUND` |
| `ForbiddenException` | 403 | `FORBIDDEN` |
| `UnauthorizedException` | 401 | `UNAUTHORIZED` |
| `ConflictException` | 409 | `CONFLICT` |
| `BadRequestException` | 400 | `BAD_REQUEST` |
| `AccountLockedException` | 423 | `ACCOUNT_LOCKED` |
| `FileTooLargeException` | 413 | `FILE_TOO_LARGE` |

Never raise raw `HTTPException`. Always raise a `DmsException` subclass. Global handlers in `register_exception_handlers` convert them to the standard `ErrorResponse` envelope.

### Logging

Use `structlog` everywhere. Never use the standard `logging` module directly.

```python
import structlog
logger = structlog.get_logger()

# Structured key=value style — no f-strings in log messages
logger.info("user_logged_in", user_id=user.id, username=user.username)
logger.warning("account_locked", user_id=user.id)
logger.error("database_error", error=str(exc), exc_info=True)
```

### Async

All DB interactions are async. Use `await session.flush()` inside a transaction (not `commit()`); the session is committed automatically by `get_db()` on success and rolled back on exception.

### Configuration

All settings come from `app.config.get_settings()` (cached via `lru_cache`). Never hard-code secrets or environment-specific values. Computed properties (e.g. `is_production`, `cors_origins_list`) belong on the `Settings` class.

---

## Testing Conventions

- Tests are `async def` functions; `asyncio_mode = "auto"` handles the event loop.
- Integration tests use the `client` fixture (ASGI `AsyncClient` backed by in-memory SQLite).
- The `db_session` fixture provides a session for direct DB seeding.
- Seed helpers are in `tests/helpers.py` (`seed_role_and_user`, `get_auth_token`, `auth_headers`).
- Tables are created before each test and dropped after (via `autouse` fixture in `conftest.py`).
- Rate limiting is disabled in tests via `limiter.enabled = False` in `conftest.py`.
- Group related tests in a class named `Test<Endpoint>` with a docstring indicating the HTTP method and path.
- Assert both the HTTP status code and the relevant fields in `resp.json()`.
- Coverage minimum is **80%** (`fail_under = 80` in `pyproject.toml`).

---

## Docker

### File Layout

```
dms_api/
├── docker-compose.yml          # Development (hot-reload, SQLite)
├── docker-compose.prod.yml     # Production (gunicorn, PostgreSQL, Redis)
├── .env.docker.example         # Template — copy to .env.docker and fill in
└── backend/
    ├── Dockerfile              # Multi-stage: base → development | production
    ├── .dockerignore
    └── docker-entrypoint.sh    # Runs alembic upgrade head then starts the server
```

### Quick Start — Development

```bash
cp .env.docker.example .env.docker
# Set SECRET_KEY in .env.docker (minimum 32 chars)

# First run — also seed the database
$env:SEED_DB="true"; docker compose up --build    # Windows
# SEED_DB=true docker compose up --build          # Linux / macOS

# Subsequent runs
docker compose up
```

API available at `http://localhost:8000`. Swagger UI at `http://localhost:8000/docs`.

### Quick Start — Production

```bash
cp .env.docker.example .env.docker
# Set SECRET_KEY, POSTGRES_PASSWORD, ALLOWED_ORIGINS in .env.docker

# First deploy — run with SEED_DB=true to create roles and admin user
$env:SEED_DB="true"; docker compose -f docker-compose.prod.yml up -d --build
# SEED_DB=true docker compose -f docker-compose.prod.yml up -d --build

# After seed succeeds, set SEED_DB=false and redeploy
docker compose -f docker-compose.prod.yml up -d
```

Default admin credentials after seed: `admin` / `Admin@123!` — **change immediately**.

### Useful Docker Commands

```bash
# View logs
docker compose logs -f api

# Run migrations manually
docker compose exec api alembic upgrade head

# Run tests inside the dev container
docker compose exec api python -m pytest

# Open a shell
docker compose exec api bash

# Stop and remove containers (keeps volumes)
docker compose down

# Stop and remove containers AND volumes (destructive)
docker compose down -v
```

### Architecture Notes

- **`python-magic-bin`** (Windows-only) is overridden in the Dockerfile: it is uninstalled and replaced with `python-magic` + the `libmagic1` system package.
- **`alembic/env.py`** reads `DATABASE_URL` from the environment, overriding `alembic.ini`. This allows the same migration command to work with both SQLite (dev) and PostgreSQL (prod).
- **`docker-entrypoint.sh`** runs `alembic upgrade head` before every startup, ensuring migrations are always applied.
- **Uploads** are stored in a named Docker volume (`dms_uploads` in prod, `dms_dev_uploads` in dev) so files survive container restarts and rebuilds.
- In production, `db` and `redis` are on an `internal` network and not exposed to the host. Only `api` is reachable externally.
