# DMS Backend API — Frontend Developer Documentation

**Base URL:** `http://localhost:8000/api/v1`
**API Version:** 1.0.0
**Swagger UI (dev only):** `http://localhost:8000/docs`

---

## Table of Contents

1. [Authentication & Authorization](#1-authentication--authorization)
2. [Universal Response Envelope](#2-universal-response-envelope)
3. [Universal Error Response](#3-universal-error-response)
4. [Error Code Reference](#4-error-code-reference)
5. [Enum & Constant Reference](#5-enum--constant-reference)
6. [Permission Reference (RBAC)](#6-permission-reference-rbac)
7. [AUTH Endpoints](#7-auth-endpoints)
8. [USERS Endpoints](#8-users-endpoints)
9. [ROLES Endpoints](#9-roles-endpoints)
10. [DIVISIONS Endpoints](#10-divisions-endpoints)
11. [FOLDERS Endpoints](#11-folders-endpoints)
12. [FILES Endpoints](#12-files-endpoints)
13. [APPROVALS Endpoints](#13-approvals-endpoints)
14. [AUDIT LOGS Endpoints](#14-audit-logs-endpoints)
15. [NOTIFICATIONS Endpoints](#15-notifications-endpoints)
16. [HEALTH Endpoints](#16-health-endpoints)
17. [Quick Reference: All Endpoints](#17-quick-reference-all-endpoints)
18. [Important Implementation Notes for Frontend](#18-important-implementation-notes-for-frontend)

---

## 1. Authentication & Authorization

### How to Authenticate

All endpoints (except `POST /auth/login` and `POST /auth/refresh`) require a Bearer token in the `Authorization` header:

```
Authorization: Bearer <access_token>
```

- Tokens are **JWT** (HS256), signed with the server's `SECRET_KEY`.
- **Access token TTL:** 30 minutes (default; `expires_in` seconds is returned on login).
- **Refresh token TTL:** 7 days.
- The OAuth2 scheme reads from: `tokenUrl = /api/v1/auth/login`.

### RBAC (Role-Based Access Control)

- Every user has exactly one **Role**.
- A role has a set of **Permissions**. Each permission is `{module}.{action}` (e.g., `file.upload`).
- Roles with `is_superadmin = true` **bypass all permission checks**.
- Non-superadmin users without the required permission receive `403 FORBIDDEN`.
- Endpoints that only require being logged in (no explicit permission) still need a valid JWT.

### Account Lockout

- After **5 consecutive failed login attempts**, the account is locked for **15 minutes**.
- The lockout error (`423 ACCOUNT_LOCKED`) includes `detail.retry_after` (seconds remaining).

---

## 2. Universal Response Envelope

### Single Item Response

```json
{
  "data": { ... },
  "meta": {
    "request_id": "uuid-string-or-null"
  }
}
```

### Paginated List Response

```json
{
  "data": [ ... ],
  "meta": {
    "request_id": "uuid-string-or-null",
    "page": 1,
    "per_page": 20,
    "total": 100,
    "total_pages": 5
  }
}
```

### Simple Message Response

```json
{
  "message": "Human-readable message string",
  "meta": {
    "request_id": "uuid-string-or-null"
  }
}
```

---

## 3. Universal Error Response

**Every error** from the API returns this structure:

```json
{
  "error": {
    "code": "ERROR_CODE_STRING",
    "message": "Human-readable description",
    "detail": null
  },
  "meta": {
    "request_id": "uuid-string-or-null"
  }
}
```

`detail` is `null` for most errors, but may contain:
- A list of Pydantic validation error objects (for `422 VALIDATION_ERROR`).
- `{ "retry_after": 900 }` for `423 ACCOUNT_LOCKED`.
- A database error string (non-production only) for `503 DATABASE_ERROR`.

---

## 4. Error Code Reference

| HTTP Status | `error.code` | Trigger Condition |
|---|---|---|
| `400` | `BAD_REQUEST` | Invalid input that passes schema validation (e.g., wrong current password, circular folder move, self-deactivation, deleting role with users, deleting division with content) |
| `401` | `UNAUTHORIZED` | Missing/invalid/expired JWT, user not found, account disabled |
| `403` | `FORBIDDEN` | Authenticated but missing required permission |
| `404` | `NOT_FOUND` | Resource does not exist or belongs to another division |
| `409` | `CONFLICT` | Duplicate resource (username, email, role name, division name, folder name in same location, identical file checksum in same folder) |
| `413` | `FILE_TOO_LARGE` | Uploaded file exceeds `MAX_UPLOAD_SIZE_MB` (default: 10 MB) |
| `422` | `VALIDATION_ERROR` | Pydantic schema validation failed (missing fields, wrong types, constraint violations) |
| `423` | `ACCOUNT_LOCKED` | Too many failed login attempts (5 attempts → 15 min lockout) |
| `500` | `INTERNAL_ERROR` | Unhandled server error |
| `500` | `FILESYSTEM_ERROR` | OS/disk error during file operations |
| `503` | `DATABASE_ERROR` | SQLAlchemy/database connectivity error |

---

## 5. Enum & Constant Reference

### File Status (`file.status`)

| Value | Description |
|---|---|
| `"pending"` | Newly uploaded, awaiting approval |
| `"approved"` | Approved by an authorized user |
| `"rejected"` | Rejected with a reason |

> Status flow is **one-way**: `pending → approved` or `pending → rejected`. Approved/rejected files cannot be re-processed.

### Allowed File Types (`file.file_type`)

Stored uppercase in the DB. Default allowed extensions (configurable via `ALLOWED_EXTENSIONS` env var):

| Extension | `file_type` stored | MIME type |
|---|---|---|
| `.pdf` | `"PDF"` | `application/pdf` |
| `.docx` | `"DOCX"` | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` |
| `.xlsx` | `"XLSX"` | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` |

> Extension check is case-insensitive. MIME type is validated against actual file content bytes (via `python-magic`).

### Notification Types (`notification.type`)

| Value | Trigger |
|---|---|
| `"FILE_UPLOADED"` | A file was uploaded (sent to superadmins) |
| `"FILE_APPROVED"` | A file was approved (sent to the uploader) |
| `"FILE_REJECTED"` | A file was rejected (sent to the uploader) |
| `"USER_CREATED"` | A new user was created |
| `"ROLE_UPDATED"` | A role was modified |

### Audit Action Constants (`audit_log.action`)

All values are uppercase strings:

```
LOGIN, LOGOUT, LOGIN_FAILED, ACCOUNT_LOCKED,
CREATE_USER, UPDATE_USER, DELETE_USER,
CREATE_ROLE, UPDATE_ROLE, DELETE_ROLE,
CREATE_DIVISION, UPDATE_DIVISION, DELETE_DIVISION,
CREATE_FOLDER, UPDATE_FOLDER, DELETE_FOLDER,
UPLOAD_FILE, UPDATE_FILE, DELETE_FILE,
APPROVE_FILE, REJECT_FILE,
EXPORT_AUDIT_LOG
```

### Audit Entity Types (`audit_log.entity_type`)

```
"user", "role", "division", "folder", "file"
```

---

## 6. Permission Reference (RBAC)

Permissions follow the format `{module}.{action}`:

| Permission String | Description |
|---|---|
| `user.browse` | List or view users |
| `user.create` | Create new users |
| `user.edit` | Update existing users |
| `user.delete` | Soft-delete users |
| `role.browse` | List roles and permissions |
| `role.create` | Create new roles |
| `role.edit` | Update roles and their permissions |
| `role.delete` | Delete roles |
| `division.create` | Create divisions |
| `division.edit` | Update divisions |
| `division.delete` | Delete divisions |
| `folder.browse` | List/view folders |
| `folder.create` | Create folders |
| `folder.edit` | Rename/move folders |
| `folder.delete` | Delete folders (cascading) |
| `file.browse` | List/view files |
| `file.upload` | Upload files |
| `file.edit` | Update file name or move |
| `file.delete` | Delete files |
| `file.approve` | Approve or reject pending files |
| `audit_log.browse` | View audit logs |
| `audit_log.export` | Export audit logs as CSV |

> **Superadmin bypass:** Any role with `is_superadmin = true` automatically passes all permission checks.

---

## 7. AUTH Endpoints

**Router prefix:** `/api/v1/auth`

---

### POST `/api/v1/auth/login`

Authenticate a user and receive a token pair.

**Rate limit:** `10 requests / minute` (per IP)
**Authentication required:** No

**Request Body** (`application/json`):

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `username` | `string` | Yes | `min_length=1` | Username **or** email address |
| `password` | `string` | Yes | `min_length=1` | Plain-text password |

```json
{
  "username": "admin",
  "password": "Admin@123!"
}
```

**Success Response** `200 OK`:

```json
{
  "data": {
    "access_token": "eyJhbGci...",
    "refresh_token": "eyJhbGci...",
    "token_type": "bearer",
    "expires_in": 1800
  },
  "meta": { "request_id": "uuid" }
}
```

| Field | Type | Description |
|---|---|---|
| `access_token` | `string` | JWT access token. Include as `Authorization: Bearer <token>` |
| `refresh_token` | `string` | JWT refresh token. Store securely; use to renew access token |
| `token_type` | `string` | Always `"bearer"` |
| `expires_in` | `integer` | Access token TTL in **seconds** (default: `1800` = 30 min) |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | User not found or wrong password |
| `401` | `UNAUTHORIZED` | Account is disabled (`is_active = false`) |
| `422` | `VALIDATION_ERROR` | Missing `username` or `password` fields |
| `423` | `ACCOUNT_LOCKED` | 5+ failed attempts; `detail.retry_after` = seconds until unlock |
| `429` | *(rate limiter)* | More than 10 requests/minute from same IP |

---

### POST `/api/v1/auth/logout`

Revoke the current refresh token (server-side blacklist).

**Authentication required:** Yes (Bearer token)
**Rate limit:** None

**Request Body** (`application/json`):

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `refresh_token` | `string` | Yes | `min_length=1` | The refresh token to revoke |

```json
{
  "refresh_token": "eyJhbGci..."
}
```

**Success Response** `200 OK`:

```json
{
  "message": "Logged out successfully",
  "meta": { "request_id": "uuid" }
}
```

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Missing or invalid access token |
| `422` | `VALIDATION_ERROR` | Missing `refresh_token` field |

> Note: Even if the refresh token is not found or already revoked, logout still returns `200` (idempotent logout).

---

### POST `/api/v1/auth/refresh`

Exchange a valid refresh token for a new access token.

**Rate limit:** `20 requests / minute` (per IP)
**Authentication required:** No (refresh token is the credential)

**Request Body** (`application/json`):

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `refresh_token` | `string` | Yes | `min_length=1` | A valid, non-revoked refresh token |

```json
{
  "refresh_token": "eyJhbGci..."
}
```

**Success Response** `200 OK`:

```json
{
  "data": {
    "access_token": "eyJhbGci...(new token)...",
    "refresh_token": "eyJhbGci...(same token as sent)",
    "token_type": "bearer",
    "expires_in": 1800
  },
  "meta": { "request_id": "uuid" }
}
```

> The refresh token is **not rotated** — the same token is echoed back. Only the access token is new.

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Refresh token is invalid, expired, or has been revoked |
| `401` | `UNAUTHORIZED` | User account is disabled |
| `422` | `VALIDATION_ERROR` | Missing `refresh_token` field |
| `429` | *(rate limiter)* | More than 20 requests/minute |

---

### GET `/api/v1/auth/me`

Get the current authenticated user's profile.

**Authentication required:** Yes
**Permission required:** None (any authenticated user)
**Rate limit:** None

**Request Parameters:** None

**Success Response** `200 OK`:

```json
{
  "data": {
    "id": 1,
    "username": "admin",
    "email": "admin@example.com",
    "full_name": "System Administrator",
    "role_id": 1,
    "role_name": "Superadmin",
    "division_id": null,
    "division_name": null,
    "is_active": true,
    "is_superadmin": true,
    "last_login_at": "2026-02-27T10:00:00Z",
    "created_at": "2026-01-01T00:00:00Z"
  },
  "meta": { "request_id": "uuid" }
}
```

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | User's primary key |
| `username` | `string` | No | Unique username |
| `email` | `string` | No | Email address |
| `full_name` | `string` | No | Display name |
| `role_id` | `integer` | No | Foreign key to role |
| `role_name` | `string` | Yes | Role display name |
| `division_id` | `integer` | Yes | Foreign key to division (null = no division) |
| `division_name` | `string` | Yes | Division display name |
| `is_active` | `boolean` | No | Account status |
| `is_superadmin` | `boolean` | No | True if role has superadmin flag |
| `last_login_at` | `datetime (ISO 8601)` | Yes | Last successful login timestamp |
| `created_at` | `datetime (ISO 8601)` | No | Account creation timestamp |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Missing, invalid, or expired access token |

---

### PUT `/api/v1/auth/me/password`

Change the current user's own password.

**Authentication required:** Yes
**Permission required:** None (any authenticated user)
**Rate limit:** `5 requests / minute` (per IP)

**Request Body** (`application/json`):

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `current_password` | `string` | Yes | `min_length=1` | The user's current plain-text password |
| `new_password` | `string` | Yes | `min_length=8`, `max_length=128` | The new password |

```json
{
  "current_password": "OldPassword1!",
  "new_password": "NewSecurePass2@"
}
```

**Success Response** `200 OK`:

```json
{
  "message": "Password changed successfully",
  "meta": { "request_id": "uuid" }
}
```

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `400` | `BAD_REQUEST` | `current_password` does not match the stored hash |
| `401` | `UNAUTHORIZED` | Missing or invalid access token |
| `422` | `VALIDATION_ERROR` | `new_password` shorter than 8 chars or longer than 128 chars |
| `429` | *(rate limiter)* | More than 5 requests/minute |

---

## 8. USERS Endpoints

**Router prefix:** `/api/v1/users`

> All endpoints in this group require `user.browse` or higher. Data returned is **not** filtered by division — it is a full system list.

---

### GET `/api/v1/users`

List all users with optional filtering and pagination.

**Authentication required:** Yes
**Permission required:** `user.browse`

**Query Parameters:**

| Parameter | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `page` | `integer` | No | `1` | `ge=1` | Page number |
| `per_page` | `integer` | No | `20` | `ge=1`, `le=100` | Items per page |
| `division_id` | `integer` | No | `null` | — | Filter by division |
| `role_id` | `integer` | No | `null` | — | Filter by role |
| `is_active` | `boolean` | No | `null` | — | Filter by active status |
| `search` | `string` | No | `null` | — | Search by username, email, or full_name (case-insensitive) |
| `sort_by` | `string` | No | `"created_at"` | — | Field to sort by |
| `sort_order` | `string` | No | `"desc"` | `"asc"` or `"desc"` | Sort direction |

**Success Response** `200 OK` (Paginated):

```json
{
  "data": [
    {
      "id": 1,
      "username": "john_doe",
      "email": "john@example.com",
      "full_name": "John Doe",
      "role_name": "Staff",
      "division_name": "Engineering",
      "is_active": true,
      "created_at": "2026-01-15T09:00:00Z"
    }
  ],
  "meta": {
    "request_id": "uuid",
    "page": 1,
    "per_page": 20,
    "total": 50,
    "total_pages": 3
  }
}
```

**UserListResponse fields:**

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | Primary key |
| `username` | `string` | No | Unique username |
| `email` | `string` | No | Email address |
| `full_name` | `string` | No | Display name |
| `role_name` | `string` | Yes | Role name (null if role deleted) |
| `division_name` | `string` | Yes | Division name (null if no division) |
| `is_active` | `boolean` | No | Account status |
| `created_at` | `datetime` | No | Creation timestamp |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `user.browse` permission |

---

### POST `/api/v1/users`

Create a new user account.

**Authentication required:** Yes
**Permission required:** `user.create`

**Request Body** (`application/json`):

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `username` | `string` | Yes | `min_length=3`, `max_length=100` | Must be unique system-wide |
| `email` | `string` | Yes | Valid email format | Must be unique system-wide |
| `password` | `string` | Yes | `min_length=8`, `max_length=128` | Plain-text; stored bcrypt-hashed |
| `full_name` | `string` | Yes | `min_length=1`, `max_length=200` | Display name |
| `role_id` | `integer` | Yes | Must reference existing role | Assigned role |
| `division_id` | `integer` | No | Must reference existing division | Optional division assignment |
| `is_active` | `boolean` | No | Default: `true` | Whether account starts active |

```json
{
  "username": "jane_smith",
  "email": "jane@example.com",
  "password": "SecurePass1!",
  "full_name": "Jane Smith",
  "role_id": 2,
  "division_id": 1,
  "is_active": true
}
```

**Success Response** `201 Created`:

```json
{
  "data": {
    "id": 5,
    "username": "jane_smith",
    "email": "jane@example.com",
    "full_name": "Jane Smith",
    "role_id": 2,
    "role_name": "Staff",
    "division_id": 1,
    "division_name": "Engineering",
    "is_active": true,
    "last_login_at": null,
    "created_at": "2026-02-27T12:00:00Z",
    "updated_at": "2026-02-27T12:00:00Z"
  },
  "meta": { "request_id": "uuid" }
}
```

**UserResponse fields:**

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | Primary key |
| `username` | `string` | No | Unique username |
| `email` | `string` | No | Email address |
| `full_name` | `string` | No | Display name |
| `role_id` | `integer` | No | Role FK |
| `role_name` | `string` | Yes | Role display name |
| `division_id` | `integer` | Yes | Division FK |
| `division_name` | `string` | Yes | Division display name |
| `is_active` | `boolean` | No | Account status |
| `last_login_at` | `datetime` | Yes | Last login timestamp |
| `created_at` | `datetime` | No | Creation timestamp |
| `updated_at` | `datetime` | No | Last update timestamp |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `user.create` permission |
| `409` | `CONFLICT` | Username already taken |
| `409` | `CONFLICT` | Email already registered |
| `422` | `VALIDATION_ERROR` | Schema validation failure (e.g., invalid email format, password too short) |

---

### GET `/api/v1/users/{user_id}`

Get full details for a single user.

**Authentication required:** Yes
**Permission required:** `user.browse`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `user_id` | `integer` | User's primary key |

**Success Response** `200 OK` — Same `UserResponse` shape as `POST /users` above.

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `user.browse` permission |
| `404` | `NOT_FOUND` | No user with that ID |

---

### PUT `/api/v1/users/{user_id}`

Update a user's profile fields.

**Authentication required:** Yes
**Permission required:** `user.edit`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `user_id` | `integer` | User's primary key |

**Request Body** (`application/json`) — All fields optional (partial update):

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `full_name` | `string` | No | `min_length=1`, `max_length=200` | New display name |
| `role_id` | `integer` | No | Must reference existing role | Change assigned role |
| `division_id` | `integer` | No | Must reference existing division | Change/assign division |
| `is_active` | `boolean` | No | — | Enable or disable account |

```json
{
  "full_name": "Jane Smith-Jones",
  "is_active": false
}
```

**Success Response** `200 OK` — Same `UserResponse` shape.

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `user.edit` permission |
| `404` | `NOT_FOUND` | No user with that ID |
| `422` | `VALIDATION_ERROR` | Constraint violation |

---

### DELETE `/api/v1/users/{user_id}`

Soft-delete a user by setting `is_active = false`.

**Authentication required:** Yes
**Permission required:** `user.delete`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `user_id` | `integer` | User's primary key |

**Success Response** `200 OK` — Returns the updated `UserResponse` (with `is_active: false`).

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `400` | `BAD_REQUEST` | Attempting to deactivate your **own** account |
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `user.delete` permission |
| `404` | `NOT_FOUND` | No user with that ID |

> This is a **soft delete** — it sets `is_active=false`. The user record is NOT removed from the database.

---

## 9. ROLES Endpoints

**Router prefix:** `/api/v1/roles`

---

### GET `/api/v1/roles`

List all roles with user counts.

**Authentication required:** Yes
**Permission required:** `role.browse`

**Success Response** `200 OK`:

```json
{
  "data": [
    {
      "id": 1,
      "name": "Superadmin",
      "description": "Full system access",
      "is_superadmin": true,
      "user_count": 1,
      "created_at": "2026-01-01T00:00:00Z"
    },
    {
      "id": 2,
      "name": "Staff",
      "description": "Regular employee",
      "is_superadmin": false,
      "user_count": 15,
      "created_at": "2026-01-01T00:00:00Z"
    }
  ],
  "meta": { "request_id": "uuid" }
}
```

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | Primary key |
| `name` | `string` | No | Unique role name |
| `description` | `string` | Yes | Optional description |
| `is_superadmin` | `boolean` | No | Superadmin bypass flag |
| `user_count` | `integer` | No | Number of users with this role |
| `created_at` | `datetime` | No | Creation timestamp |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `role.browse` permission |

---

### POST `/api/v1/roles`

Create a new role and optionally assign permissions to it.

**Authentication required:** Yes
**Permission required:** `role.create`

**Request Body** (`application/json`):

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `name` | `string` | Yes | `min_length=1`, `max_length=100` | Unique role name |
| `description` | `string` | No | `max_length=500` | Optional description |
| `is_superadmin` | `boolean` | No | Default: `false` | Grant superadmin bypass |
| `permission_ids` | `array[integer]` | No | Default: `[]` | List of Permission IDs to assign |

```json
{
  "name": "Manager",
  "description": "Division manager with approval rights",
  "is_superadmin": false,
  "permission_ids": [1, 2, 5, 6, 7, 8]
}
```

**Success Response** `201 Created`:

```json
{
  "data": {
    "id": 3,
    "name": "Manager",
    "description": "Division manager with approval rights",
    "is_superadmin": false,
    "permissions": [
      { "id": 1, "module": "file", "action": "browse", "description": "View files" },
      { "id": 5, "module": "file", "action": "approve", "description": "Approve files" }
    ],
    "user_count": 0,
    "created_at": "2026-02-27T12:00:00Z",
    "updated_at": "2026-02-27T12:00:00Z"
  },
  "meta": { "request_id": "uuid" }
}
```

**RoleResponse fields:**

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | Primary key |
| `name` | `string` | No | Unique role name |
| `description` | `string` | Yes | Optional description |
| `is_superadmin` | `boolean` | No | Superadmin bypass flag |
| `permissions` | `array[PermissionResponse]` | No | Assigned permissions (can be empty array) |
| `user_count` | `integer` | No | Number of users (always 0 for newly created) |
| `created_at` | `datetime` | No | Creation timestamp |
| `updated_at` | `datetime` | No | Last update timestamp |

**PermissionResponse fields:**

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | Primary key |
| `module` | `string` | No | Module name (e.g., `"file"`, `"folder"`) |
| `action` | `string` | No | Action name (e.g., `"browse"`, `"upload"`) |
| `description` | `string` | Yes | Human-readable description |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `role.create` permission |
| `409` | `CONFLICT` | Role name already exists |
| `422` | `VALIDATION_ERROR` | Schema validation failure |

---

### GET `/api/v1/roles/{role_id}`

Get full details for a single role including all assigned permissions.

**Authentication required:** Yes
**Permission required:** `role.browse`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `role_id` | `integer` | Role's primary key |

**Success Response** `200 OK` — Same `RoleResponse` shape as `POST /roles`.

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `role.browse` permission |
| `404` | `NOT_FOUND` | No role with that ID |

---

### PUT `/api/v1/roles/{role_id}`

Update a role's name, description, or permission set.

**Authentication required:** Yes
**Permission required:** `role.edit`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `role_id` | `integer` | Role's primary key |

**Request Body** (`application/json`) — All fields optional:

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `name` | `string` | No | `min_length=1`, `max_length=100` | New role name |
| `description` | `string` | No | `max_length=500` | New description |
| `permission_ids` | `array[integer]` | No | — | **Replaces** the entire permission set. Pass `null` to leave unchanged. Pass `[]` to clear all permissions. |

```json
{
  "name": "Senior Manager",
  "permission_ids": [1, 2, 3, 4, 5, 6, 7, 8, 9]
}
```

> **Important:** `permission_ids` performs a full replace, not an append. If you send `permission_ids: [5]`, only permission 5 will remain.

**Success Response** `200 OK` — Same `RoleResponse` shape.

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `role.edit` permission |
| `404` | `NOT_FOUND` | No role with that ID |
| `409` | `CONFLICT` | New name conflicts with existing role |
| `422` | `VALIDATION_ERROR` | Schema validation failure |

---

### DELETE `/api/v1/roles/{role_id}`

Permanently delete a role.

**Authentication required:** Yes
**Permission required:** `role.delete`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `role_id` | `integer` | Role's primary key |

**Success Response** `200 OK`:

```json
{
  "data": null,
  "meta": { "request_id": "uuid", "message": "Role deleted" }
}
```

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `400` | `BAD_REQUEST` | Role still has users assigned to it |
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `role.delete` permission |
| `404` | `NOT_FOUND` | No role with that ID |

---

### GET `/api/v1/roles/permissions/list`

List all available permissions in the system, grouped by module.

**Authentication required:** Yes
**Permission required:** `role.browse`

**Success Response** `200 OK`:

```json
{
  "data": [
    {
      "module": "file",
      "permissions": [
        { "id": 1, "module": "file", "action": "browse", "description": "View files" },
        { "id": 2, "module": "file", "action": "upload", "description": "Upload files" },
        { "id": 3, "module": "file", "action": "approve", "description": "Approve files" }
      ]
    },
    {
      "module": "folder",
      "permissions": [
        { "id": 4, "module": "folder", "action": "browse", "description": "View folders" }
      ]
    }
  ],
  "meta": { "request_id": "uuid" }
}
```

**PermissionGroupResponse fields:**

| Field | Type | Description |
|---|---|---|
| `module` | `string` | Module name (e.g., `"file"`, `"user"`, `"role"`, `"folder"`, `"division"`, `"audit_log"`) |
| `permissions` | `array[PermissionResponse]` | All permissions within this module |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `role.browse` permission |

---

## 10. DIVISIONS Endpoints

**Router prefix:** `/api/v1/divisions`

> **Access control note:** `GET /divisions` and `GET /divisions/{division_id}` only require being authenticated. The list is scoped: **non-superadmins only see their own division**; superadmins see all divisions.

---

### GET `/api/v1/divisions`

List divisions. Superadmins see all; regular users see only their own division.

**Authentication required:** Yes
**Permission required:** None (scoped by division)

**Success Response** `200 OK`:

```json
{
  "data": [
    {
      "id": 1,
      "name": "Engineering",
      "description": "Software development team",
      "created_by": 1,
      "folder_count": 12,
      "file_count": 45,
      "user_count": 8,
      "created_at": "2026-01-01T00:00:00Z",
      "updated_at": "2026-01-10T00:00:00Z"
    }
  ],
  "meta": { "request_id": "uuid" }
}
```

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | Primary key |
| `name` | `string` | No | Unique division name |
| `description` | `string` | Yes | Optional description |
| `created_by` | `integer` | Yes | User ID who created it |
| `folder_count` | `integer` | No | Total folders in this division |
| `file_count` | `integer` | No | Total files in this division |
| `user_count` | `integer` | No | Users assigned to this division |
| `created_at` | `datetime` | No | Creation timestamp |
| `updated_at` | `datetime` | No | Last update timestamp |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |

---

### POST `/api/v1/divisions`

Create a new division.

**Authentication required:** Yes
**Permission required:** `division.create`

**Request Body** (`application/json`):

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `name` | `string` | Yes | `min_length=1`, `max_length=200` | Must be unique system-wide |
| `description` | `string` | No | `max_length=1000` | Optional description |

```json
{
  "name": "Marketing",
  "description": "Brand and communications team"
}
```

**Success Response** `201 Created` — Same division detail shape (with all count fields at `0`).

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `division.create` permission |
| `409` | `CONFLICT` | Division name already exists |
| `422` | `VALIDATION_ERROR` | Schema validation failure |

---

### GET `/api/v1/divisions/{division_id}`

Get full details for a specific division.

**Authentication required:** Yes
**Permission required:** None (any authenticated user)

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `division_id` | `integer` | Division's primary key |

**Success Response** `200 OK` — Same shape as items in `GET /divisions`.

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `404` | `NOT_FOUND` | No division with that ID |

---

### PUT `/api/v1/divisions/{division_id}`

Update a division's name or description.

**Authentication required:** Yes
**Permission required:** `division.edit`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `division_id` | `integer` | Division's primary key |

**Request Body** (`application/json`) — All fields optional:

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `name` | `string` | No | `min_length=1`, `max_length=200` | New unique name |
| `description` | `string` | No | `max_length=1000` | New description |

```json
{
  "name": "Marketing & Communications"
}
```

**Success Response** `200 OK` — Same division detail shape.

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `division.edit` permission |
| `404` | `NOT_FOUND` | No division with that ID |
| `409` | `CONFLICT` | New name conflicts with another division |
| `422` | `VALIDATION_ERROR` | Schema validation failure |

---

### DELETE `/api/v1/divisions/{division_id}`

Permanently delete a division.

**Authentication required:** Yes
**Permission required:** `division.delete`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `division_id` | `integer` | Division's primary key |

**Success Response** `200 OK`:

```json
{
  "data": null,
  "meta": { "request_id": "uuid", "message": "Division deleted" }
}
```

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `400` | `BAD_REQUEST` | Division still contains folders or files (must be emptied first) |
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `division.delete` permission |
| `404` | `NOT_FOUND` | No division with that ID |

---

## 11. FOLDERS Endpoints

**Router prefix:** `/api/v1/folders`

> **Scope:** All folder operations are automatically scoped to the **current user's division** (`current_user.division_id`). A user cannot access folders from another division.

---

### GET `/api/v1/folders`

List folders within the current user's division.

**Authentication required:** Yes
**Permission required:** `folder.browse`

**Query Parameters:**

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `parent_folder_id` | `integer` | No | `null` | Filter by parent folder. Omit to list root-level folders |

**Success Response** `200 OK`:

```json
{
  "data": [
    {
      "id": 1,
      "name": "Reports",
      "description": "Annual reports",
      "division_id": 1,
      "parent_folder_id": null,
      "path": "/Reports",
      "created_by": 2,
      "file_count": 5,
      "subfolder_count": 2,
      "created_at": "2026-01-10T00:00:00Z",
      "updated_at": "2026-01-10T00:00:00Z"
    }
  ],
  "meta": { "request_id": "uuid" }
}
```

**FolderResponse fields:**

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | Primary key |
| `name` | `string` | No | Folder name |
| `description` | `string` | Yes | Optional description |
| `division_id` | `integer` | No | Parent division |
| `parent_folder_id` | `integer` | Yes | Parent folder (`null` = root) |
| `path` | `string` | No | Computed breadcrumb path (e.g., `"/Reports/Q1"`) |
| `created_by` | `integer` | No | User ID of creator |
| `file_count` | `integer` | No | Direct files in this folder |
| `subfolder_count` | `integer` | No | Direct subfolders |
| `created_at` | `datetime` | No | Creation timestamp |
| `updated_at` | `datetime` | No | Last update timestamp |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `folder.browse` permission |

---

### POST `/api/v1/folders`

Create a new folder in the current user's division.

**Authentication required:** Yes
**Permission required:** `folder.create`

**Request Body** (`application/json`):

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `name` | `string` | Yes | `min_length=1`, `max_length=200` | Folder name (must be unique within the same parent + division) |
| `description` | `string` | No | `max_length=1000` | Optional description |
| `parent_folder_id` | `integer` | No | Default: `null` | ID of parent folder; `null` creates a root folder |

```json
{
  "name": "Q1 Reports",
  "description": "First quarter documents",
  "parent_folder_id": 1
}
```

**Success Response** `201 Created` — `SingleResponse[FolderResponse]`.

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `folder.create` permission |
| `404` | `NOT_FOUND` | `parent_folder_id` does not exist in this division |
| `409` | `CONFLICT` | Folder name already exists at that location |
| `422` | `VALIDATION_ERROR` | Schema validation failure |

---

### GET `/api/v1/folders/{folder_id}`

Get metadata for a specific folder.

**Authentication required:** Yes
**Permission required:** `folder.browse`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `folder_id` | `integer` | Folder's primary key |

**Success Response** `200 OK` — `SingleResponse[FolderResponse]`.

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `folder.browse` permission |
| `404` | `NOT_FOUND` | Folder not found in user's division |

---

### PUT `/api/v1/folders/{folder_id}`

Rename and/or move a folder to a new parent.

**Authentication required:** Yes
**Permission required:** `folder.edit`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `folder_id` | `integer` | Folder's primary key |

**Request Body** (`application/json`) — All fields optional:

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `name` | `string` | No | `min_length=1`, `max_length=200` | New folder name |
| `description` | `string` | No | `max_length=1000` | New description |
| `parent_folder_id` | `integer` | No | — | Move to this parent folder ID. Pass `null` to move to root |

```json
{
  "name": "Q1 2026 Reports",
  "parent_folder_id": 5
}
```

> **Note:** When a folder is moved/renamed, all descendant folder `path` values are automatically recalculated.

**Success Response** `200 OK` — `SingleResponse[FolderResponse]`.

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `400` | `BAD_REQUEST` | Attempting to move folder into itself |
| `400` | `BAD_REQUEST` | Attempting to move folder into one of its own descendants |
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `folder.edit` permission |
| `404` | `NOT_FOUND` | Folder or target parent not found in user's division |
| `409` | `CONFLICT` | Folder name already exists in the target location |
| `422` | `VALIDATION_ERROR` | Schema validation failure |

---

### DELETE `/api/v1/folders/{folder_id}`

Delete a folder and **all its contents** (subfolders and files) recursively.

**Authentication required:** Yes
**Permission required:** `folder.delete`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `folder_id` | `integer` | Folder's primary key |

**Success Response** `200 OK`:

```json
{
  "data": null,
  "meta": { "request_id": "uuid", "message": "Folder and contents deleted" }
}
```

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `folder.delete` permission |
| `404` | `NOT_FOUND` | Folder not found in user's division |

> **Destructive:** This cascades and deletes all subfolders and all files (DB records + physical files on disk).

---

### GET `/api/v1/folders/{folder_id}/tree`

Get a recursive nested tree of all subfolders starting from this folder.

**Authentication required:** Yes
**Permission required:** `folder.browse`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `folder_id` | `integer` | Root folder's primary key |

**Success Response** `200 OK`:

```json
{
  "data": {
    "id": 1,
    "name": "Reports",
    "path": "/Reports",
    "children": [
      {
        "id": 2,
        "name": "Q1",
        "path": "/Reports/Q1",
        "children": [
          {
            "id": 4,
            "name": "January",
            "path": "/Reports/Q1/January",
            "children": []
          }
        ]
      },
      {
        "id": 3,
        "name": "Q2",
        "path": "/Reports/Q2",
        "children": []
      }
    ]
  },
  "meta": { "request_id": "uuid" }
}
```

**Tree node fields:**

| Field | Type | Description |
|---|---|---|
| `id` | `integer` | Folder ID |
| `name` | `string` | Folder name |
| `path` | `string` | Full path from root |
| `children` | `array[TreeNode]` | Nested child folders (recursive) |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `folder.browse` permission |
| `404` | `NOT_FOUND` | Folder not found in user's division |

---

### GET `/api/v1/folders/{folder_id}/contents`

Get all direct children (subfolders + files) of a folder in a single call.

**Authentication required:** Yes
**Permission required:** `folder.browse`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `folder_id` | `integer` | Folder's primary key |

**Success Response** `200 OK`:

```json
{
  "data": {
    "folder": { "...FolderResponse fields..." },
    "subfolders": [ "...FolderResponse items..." ],
    "files": [ "...FileListResponse items..." ]
  },
  "meta": { "request_id": "uuid" }
}
```

| Field | Type | Description |
|---|---|---|
| `folder` | `FolderResponse` | Metadata of the requested folder itself |
| `subfolders` | `array[FolderResponse]` | Direct child folders |
| `files` | `array[FileListResponse]` | Files directly inside this folder (up to 1000 items) |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `folder.browse` permission |
| `404` | `NOT_FOUND` | Folder not found in user's division |

---

## 12. FILES Endpoints

**Router prefix:** `/api/v1/files`

> **Scope:** All file operations are automatically scoped to the **current user's division**. A user cannot access files from another division.

---

### GET `/api/v1/files`

List files within the current user's division with optional filters.

**Authentication required:** Yes
**Permission required:** `file.browse`

**Query Parameters:**

| Parameter | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `page` | `integer` | No | `1` | `ge=1` | Page number |
| `per_page` | `integer` | No | `20` | `ge=1`, `le=100` | Items per page |
| `folder_id` | `integer` | No | `null` | — | Filter by folder |
| `status` | `string` | No | `null` | `"pending"`, `"approved"`, `"rejected"` | Filter by file status |
| `file_type` | `string` | No | `null` | `"PDF"`, `"DOCX"`, `"XLSX"` | Filter by file type |
| `search` | `string` | No | `null` | — | Search by file name (case-insensitive) |
| `sort_by` | `string` | No | `"created_at"` | — | Field to sort by |
| `sort_order` | `string` | No | `"desc"` | `"asc"` or `"desc"` | Sort direction |

**Success Response** `200 OK` (Paginated):

```json
{
  "data": [
    {
      "id": 1,
      "name": "Annual Report 2025",
      "file_type": "PDF",
      "file_size": 204800,
      "status": "approved",
      "folder_id": 2,
      "uploaded_by": 3,
      "uploader_name": "Jane Smith",
      "created_at": "2026-02-01T10:00:00Z"
    }
  ],
  "meta": {
    "request_id": "uuid",
    "page": 1,
    "per_page": 20,
    "total": 45,
    "total_pages": 3
  }
}
```

**FileListResponse fields:**

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | Primary key |
| `name` | `string` | No | Display name |
| `file_type` | `string` | No | `"PDF"`, `"DOCX"`, or `"XLSX"` |
| `file_size` | `integer` | No | Size in **bytes** |
| `status` | `string` | No | `"pending"`, `"approved"`, `"rejected"` |
| `folder_id` | `integer` | No | Parent folder FK |
| `uploaded_by` | `integer` | No | Uploader user ID |
| `uploader_name` | `string` | Yes | Uploader's `full_name` (null if user deleted) |
| `created_at` | `datetime` | No | Upload timestamp |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `file.browse` permission |

---

### POST `/api/v1/files/upload`

Upload a new document file.

**Authentication required:** Yes
**Permission required:** `file.upload`
**Rate limit:** `30 requests / minute`
**Content-Type:** `multipart/form-data`

**Form Fields:**

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `file` | `file` (binary) | Yes | — | The actual file to upload |
| `folder_id` | `integer` | Yes | Must reference existing folder in user's division | Target folder |
| `display_name` | `string` | No | Default: original filename | Display name for the file |

**File Validation Rules:**
- **Allowed extensions:** `.pdf`, `.docx`, `.xlsx` (default; configurable via `ALLOWED_EXTENSIONS`)
- **Max file size:** `10 MB` (default `MAX_UPLOAD_SIZE_MB`; configurable)
- **MIME type:** Validated against actual file content bytes (not just extension)
- **Duplicate check:** Files with the same SHA-256 checksum in the same folder are rejected

**Success Response** `201 Created`:

```json
{
  "data": {
    "id": 10,
    "name": "Q1 Financial Report",
    "original_filename": "q1_report_2026.pdf",
    "file_type": "PDF",
    "file_size": 204800,
    "folder_id": 5,
    "division_id": 1,
    "status": "pending",
    "checksum": "abc123def456...(sha256 hex, 64 chars)",
    "uploaded_by": 3,
    "created_at": "2026-02-27T12:00:00Z"
  },
  "meta": { "request_id": "uuid" }
}
```

**FileUploadResponse fields:**

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | Primary key |
| `name` | `string` | No | Display name |
| `original_filename` | `string` | No | Original filename as uploaded |
| `file_type` | `string` | No | Uppercase: `"PDF"`, `"DOCX"`, `"XLSX"` |
| `file_size` | `integer` | No | Size in bytes |
| `folder_id` | `integer` | No | Target folder FK |
| `division_id` | `integer` | No | Division FK |
| `status` | `string` | No | Always `"pending"` on upload |
| `checksum` | `string` | No | SHA-256 hex digest (64 chars) |
| `uploaded_by` | `integer` | No | Uploader user ID |
| `created_at` | `datetime` | No | Upload timestamp |

**Side Effects:**
- Creates in-app notifications for all superadmins (`FILE_UPLOADED`).
- Creates an audit log entry (`UPLOAD_FILE`).

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `400` | `BAD_REQUEST` | File extension not allowed |
| `400` | `BAD_REQUEST` | MIME type does not match extension |
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `file.upload` permission |
| `409` | `CONFLICT` | File with identical checksum already exists in this folder |
| `413` | `FILE_TOO_LARGE` | File exceeds `MAX_UPLOAD_SIZE_MB` (default 10 MB) |
| `422` | `VALIDATION_ERROR` | Missing required form fields |
| `429` | *(rate limiter)* | More than 30 uploads/minute |

---

### GET `/api/v1/files/recent`

Get the last 20 files uploaded to the current user's division (no pagination).

**Authentication required:** Yes
**Permission required:** None (any authenticated user)

**Query Parameters:** None

**Success Response** `200 OK`:

```json
{
  "data": [ "...array of FileListResponse (max 20 items)..." ],
  "meta": { "request_id": "uuid" }
}
```

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |

---

### GET `/api/v1/files/search`

Search files by name within the current user's division.

**Authentication required:** Yes
**Permission required:** None (any authenticated user)

**Query Parameters:**

| Parameter | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `q` | `string` | Yes | — | `min_length=1` | Search query (case-insensitive substring match on file name) |
| `page` | `integer` | No | `1` | `ge=1` | Page number |
| `per_page` | `integer` | No | `20` | `ge=1`, `le=100` | Items per page |

**Success Response** `200 OK` (Paginated, `FileListResponse` items).

> Note: `uploader_name` is `null` in search results (intentional).

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `422` | `VALIDATION_ERROR` | `q` param missing or empty |

---

### GET `/api/v1/files/my-uploads`

Get the current user's own uploaded files with pagination.

**Authentication required:** Yes
**Permission required:** None (any authenticated user, shows only their own uploads)

**Query Parameters:**

| Parameter | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `page` | `integer` | No | `1` | `ge=1` | Page number |
| `per_page` | `integer` | No | `20` | `ge=1`, `le=100` | Items per page |

**Success Response** `200 OK` (Paginated, `FileListResponse` items, `uploader_name` is null).

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |

---

### GET `/api/v1/files/{file_id}`

Get full metadata for a single file.

**Authentication required:** Yes
**Permission required:** None (any authenticated user in the same division)

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `file_id` | `integer` | File's primary key |

**Success Response** `200 OK`:

```json
{
  "data": {
    "id": 10,
    "name": "Q1 Financial Report",
    "original_filename": "q1_report_2026.pdf",
    "file_type": "PDF",
    "file_size": 204800,
    "folder_id": 5,
    "division_id": 1,
    "uploaded_by": 3,
    "uploader_name": "Jane Smith",
    "status": "approved",
    "approved_by": 1,
    "approver_name": "System Administrator",
    "approved_at": "2026-02-28T09:00:00Z",
    "rejection_reason": null,
    "checksum": "abc123def456...",
    "created_at": "2026-02-27T12:00:00Z",
    "updated_at": "2026-02-28T09:00:00Z"
  },
  "meta": { "request_id": "uuid" }
}
```

**FileResponse fields:**

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | Primary key |
| `name` | `string` | No | Display name |
| `original_filename` | `string` | No | Original filename |
| `file_type` | `string` | No | `"PDF"`, `"DOCX"`, or `"XLSX"` |
| `file_size` | `integer` | No | Size in bytes |
| `folder_id` | `integer` | No | Parent folder FK |
| `division_id` | `integer` | No | Division FK |
| `uploaded_by` | `integer` | No | Uploader user ID |
| `uploader_name` | `string` | Yes | Uploader full name |
| `status` | `string` | No | `"pending"`, `"approved"`, `"rejected"` |
| `approved_by` | `integer` | Yes | Approver user ID (null if pending) |
| `approver_name` | `string` | Yes | Approver full name |
| `approved_at` | `datetime` | Yes | When approved/rejected |
| `rejection_reason` | `string` | Yes | Reason if `status = "rejected"` |
| `checksum` | `string` | No | SHA-256 hex digest |
| `created_at` | `datetime` | No | Upload timestamp |
| `updated_at` | `datetime` | No | Last update timestamp |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `404` | `NOT_FOUND` | File not found in user's division |

---

### PUT `/api/v1/files/{file_id}`

Update a file's display name and/or move it to a different folder.

**Authentication required:** Yes
**Permission required:** `file.edit`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `file_id` | `integer` | File's primary key |

**Request Body** (`application/json`) — All fields optional:

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `name` | `string` | No | `min_length=1`, `max_length=300` | New display name |
| `folder_id` | `integer` | No | — | Move file to this folder ID |

```json
{
  "name": "Q1 Financial Report - FINAL",
  "folder_id": 7
}
```

**Success Response** `200 OK` — `SingleResponse[FileResponse]`.

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `file.edit` permission |
| `404` | `NOT_FOUND` | File not found in user's division |
| `422` | `VALIDATION_ERROR` | Schema validation failure |

---

### DELETE `/api/v1/files/{file_id}`

Permanently delete a file (removes DB record and physical file from disk).

**Authentication required:** Yes
**Permission required:** `file.delete`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `file_id` | `integer` | File's primary key |

**Success Response** `200 OK`:

```json
{
  "data": null,
  "meta": { "request_id": "uuid" }
}
```

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `file.delete` permission |
| `404` | `NOT_FOUND` | File not found in user's division |

---

### GET `/api/v1/files/{file_id}/download`

Download the actual file binary.

**Authentication required:** Yes
**Permission required:** None (any authenticated user in the same division)

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `file_id` | `integer` | File's primary key |

**Success Response** `200 OK`:
- **Content-Type:** `application/octet-stream`
- **Headers:**
  - `Content-Disposition: attachment; filename="<original_filename>"`
- **Body:** Raw binary file content (streamed in 8 KB chunks)

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `404` | `NOT_FOUND` | File not found in division or missing from disk |
| `500` | `FILESYSTEM_ERROR` | File exists in DB but was deleted from disk |

---

### GET `/api/v1/files/{file_id}/preview`

Extract and return text content from the file (for PDF, DOCX, XLSX).

**Authentication required:** Yes
**Permission required:** None (any authenticated user in the same division)

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `file_id` | `integer` | File's primary key |

**Success Response** `200 OK`:

```json
{
  "data": {
    "id": 10,
    "name": "Q1 Financial Report",
    "file_type": "PDF",
    "content": "Extracted plain text content of the file..."
  },
  "meta": { "request_id": "uuid" }
}
```

**FilePreviewResponse fields:**

| Field | Type | Description |
|---|---|---|
| `id` | `integer` | File ID |
| `name` | `string` | Display name |
| `file_type` | `string` | `"PDF"`, `"DOCX"`, or `"XLSX"` |
| `content` | `string` | Extracted plain text. May be empty string if extraction fails |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `404` | `NOT_FOUND` | File not found in division or missing from disk |

---

## 13. APPROVALS Endpoints

**Router prefix:** `/api/v1/approvals`

> **Scope:** All approval operations are scoped to the **current user's division**. Only files with `status = "pending"` can be approved or rejected.

---

### GET `/api/v1/approvals/pending`

List all files awaiting approval in the current user's division.

**Authentication required:** Yes
**Permission required:** `file.approve`

**Query Parameters:**

| Parameter | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `page` | `integer` | No | `1` | `ge=1` | Page number |
| `per_page` | `integer` | No | `20` | `ge=1`, `le=100` | Items per page |

**Success Response** `200 OK` (Paginated):

```json
{
  "data": [
    {
      "id": 10,
      "name": "Q1 Report",
      "file_type": "PDF",
      "file_size": 204800,
      "uploaded_by": 3,
      "uploader_name": "Jane Smith",
      "created_at": "2026-02-27T12:00:00Z"
    }
  ],
  "meta": {
    "request_id": "uuid",
    "page": 1,
    "per_page": 20,
    "total": 3,
    "total_pages": 1
  }
}
```

**Pending item fields:**

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | File ID |
| `name` | `string` | No | Display name |
| `file_type` | `string` | No | `"PDF"`, `"DOCX"`, or `"XLSX"` |
| `file_size` | `integer` | No | Size in bytes |
| `uploaded_by` | `integer` | No | Uploader user ID |
| `uploader_name` | `string` | Yes | Uploader full name |
| `created_at` | `string (ISO 8601)` | Yes | Upload timestamp |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `file.approve` permission |

---

### POST `/api/v1/approvals/{file_id}/approve`

Approve a pending file.

**Authentication required:** Yes
**Permission required:** `file.approve`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `file_id` | `integer` | File's primary key |

**Request Body:** None (empty POST body)

**Success Response** `200 OK`:

```json
{
  "data": {
    "id": 10,
    "name": "Q1 Report",
    "status": "approved",
    "approved_by": 1,
    "approved_at": "2026-02-28T09:00:00Z",
    "rejection_reason": null
  },
  "meta": { "request_id": "uuid" }
}
```

**ApprovalResponse fields:**

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | File ID |
| `name` | `string` | No | Display name |
| `status` | `string` | No | `"approved"` |
| `approved_by` | `integer` | Yes | Approver user ID |
| `approved_at` | `datetime` | Yes | Approval timestamp |
| `rejection_reason` | `string` | Yes | Always `null` for approved files |

**Side Effects:**
- Sets `file.status = "approved"`, `file.approved_by`, `file.approved_at`.
- Creates notification for the uploader (`FILE_APPROVED`).
- Creates audit log entry (`APPROVE_FILE`).

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `file.approve` permission |
| `404` | `NOT_FOUND` | File not found |
| `409` | `CONFLICT` | File is not in `"pending"` status (already approved or rejected) |

---

### POST `/api/v1/approvals/{file_id}/reject`

Reject a pending file with a mandatory reason.

**Authentication required:** Yes
**Permission required:** `file.approve`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `file_id` | `integer` | File's primary key |

**Request Body** (`application/json`):

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `reason` | `string` | Yes | `min_length=10`, `max_length=2000` | Reason for rejection |

```json
{
  "reason": "Document contains formatting errors and is missing required signatures on pages 3-5."
}
```

**Success Response** `200 OK`:

```json
{
  "data": {
    "id": 10,
    "name": "Q1 Report",
    "status": "rejected",
    "approved_by": 1,
    "approved_at": "2026-02-28T09:15:00Z",
    "rejection_reason": "Document contains formatting errors..."
  },
  "meta": { "request_id": "uuid" }
}
```

**Side Effects:**
- Sets `file.status = "rejected"`, `file.approved_by`, `file.approved_at`, `file.rejection_reason`.
- Creates notification for the uploader (`FILE_REJECTED`).
- Creates audit log entry (`REJECT_FILE`).

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `file.approve` permission |
| `404` | `NOT_FOUND` | File not found |
| `409` | `CONFLICT` | File is not in `"pending"` status |
| `422` | `VALIDATION_ERROR` | `reason` missing, shorter than 10 chars, or longer than 2000 chars |

---

### GET `/api/v1/approvals/history`

Get the approval history (all approved/rejected files) in the current user's division.

**Authentication required:** Yes
**Permission required:** `file.approve`

**Query Parameters:**

| Parameter | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `page` | `integer` | No | `1` | `ge=1` | Page number |
| `per_page` | `integer` | No | `20` | `ge=1`, `le=100` | Items per page |
| `status` | `string` | No | `null` | `"approved"` or `"rejected"` | Filter by status |

**Success Response** `200 OK` (Paginated):

```json
{
  "data": [
    {
      "id": 9,
      "name": "Invoice March",
      "status": "approved",
      "uploaded_by": 4,
      "uploader_name": "Bob Jones",
      "approved_by": 1,
      "approver_name": "System Administrator",
      "approved_at": "2026-02-25T14:00:00Z",
      "rejection_reason": null,
      "created_at": "2026-02-24T10:00:00Z"
    }
  ],
  "meta": {
    "request_id": "uuid",
    "page": 1,
    "per_page": 20,
    "total": 10,
    "total_pages": 1
  }
}
```

**History item fields:**

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | File ID |
| `name` | `string` | No | Display name |
| `status` | `string` | No | `"approved"` or `"rejected"` |
| `uploaded_by` | `integer` | No | Uploader user ID |
| `uploader_name` | `string` | Yes | Uploader full name |
| `approved_by` | `integer` | Yes | Approver user ID |
| `approver_name` | `string` | Yes | Approver full name |
| `approved_at` | `string (ISO 8601)` | Yes | When the decision was made |
| `rejection_reason` | `string` | Yes | Rejection reason (null for approved) |
| `created_at` | `string (ISO 8601)` | Yes | Original upload timestamp |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `file.approve` permission |

---

## 14. AUDIT LOGS Endpoints

**Router prefix:** `/api/v1/audit-logs`

> Audit logs are **append-only** and **system-wide** (not scoped by division).

---

### GET `/api/v1/audit-logs`

List audit log entries with optional filters.

**Authentication required:** Yes
**Permission required:** `audit_log.browse`

**Query Parameters:**

| Parameter | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `page` | `integer` | No | `1` | `ge=1` | Page number |
| `per_page` | `integer` | No | `20` | `ge=1`, `le=100` | Items per page |
| `user_id` | `integer` | No | `null` | — | Filter by acting user ID |
| `action` | `string` | No | `null` | — | Filter by action string (e.g., `"LOGIN"`, `"UPLOAD_FILE"`) |
| `entity_type` | `string` | No | `null` | — | Filter by entity type (e.g., `"file"`, `"user"`) |
| `date_from` | `datetime` | No | `null` | ISO 8601 | Start of date range |
| `date_to` | `datetime` | No | `null` | ISO 8601 | End of date range |

**Success Response** `200 OK` (Paginated):

```json
{
  "data": [
    {
      "id": 42,
      "user_id": 3,
      "action": "UPLOAD_FILE",
      "entity_type": "file",
      "entity_id": 10,
      "details": { "filename": "report.pdf", "file_type": "pdf", "file_size": 204800 },
      "ip_address": "192.168.1.50",
      "user_agent": "Mozilla/5.0...",
      "created_at": "2026-02-27T12:00:00Z"
    }
  ],
  "meta": {
    "request_id": "uuid",
    "page": 1,
    "per_page": 20,
    "total": 500,
    "total_pages": 25
  }
}
```

**AuditLogResponse fields:**

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | Primary key |
| `user_id` | `integer` | Yes | Acting user (null for system actions or deleted users) |
| `action` | `string` | No | Action constant (see Section 5) |
| `entity_type` | `string` | Yes | Type of affected entity |
| `entity_id` | `integer` | Yes | ID of affected entity |
| `details` | `object` | Yes | JSON blob with action-specific context |
| `ip_address` | `string` | Yes | Client IP (max 45 chars, supports IPv6) |
| `user_agent` | `string` | Yes | Browser/client user agent string |
| `created_at` | `datetime` | No | When the event occurred |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `audit_log.browse` permission |

---

### GET `/api/v1/audit-logs/export`

Export audit logs as a CSV file download.

**Authentication required:** Yes
**Permission required:** `audit_log.export`

**Query Parameters:**

| Parameter | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `date_from` | `datetime` | Yes | ISO 8601 | Start of export date range |
| `date_to` | `datetime` | Yes | ISO 8601 | End of export date range |

**Example:**
```
GET /api/v1/audit-logs/export?date_from=2026-01-01T00:00:00Z&date_to=2026-01-31T23:59:59Z
```

**Success Response** `200 OK`:
- **Content-Type:** `text/csv`
- **Headers:**
  - `Content-Disposition: attachment; filename=audit_logs_2026-01-01_2026-01-31.csv`
- **Body:** CSV file with all audit log entries in the date range.

> The export action itself is logged as `EXPORT_AUDIT_LOG` in the audit trail.

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `audit_log.export` permission |
| `422` | `VALIDATION_ERROR` | Missing `date_from` or `date_to` params |

---

### GET `/api/v1/audit-logs/{log_id}`

Get a single audit log entry by ID.

**Authentication required:** Yes
**Permission required:** `audit_log.browse`

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `log_id` | `integer` | Audit log entry's primary key |

**Success Response** `200 OK` — `SingleResponse[AuditLogResponse]`.

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `403` | `FORBIDDEN` | Missing `audit_log.browse` permission |
| `404` | `NOT_FOUND` | No audit log entry with that ID |

---

## 15. NOTIFICATIONS Endpoints

**Router prefix:** `/api/v1/notifications`

> All notifications are **user-scoped** — each user only sees their own notifications. No permissions beyond authentication are required.

---

### GET `/api/v1/notifications`

List the current user's notifications.

**Authentication required:** Yes
**Permission required:** None

**Query Parameters:**

| Parameter | Type | Required | Default | Constraints | Description |
|---|---|---|---|---|---|
| `page` | `integer` | No | `1` | `ge=1` | Page number |
| `per_page` | `integer` | No | `20` | `ge=1`, `le=100` | Items per page |
| `is_read` | `boolean` | No | `null` | — | `false` = unread only, `true` = read only, omit = all |

**Success Response** `200 OK` (Paginated):

```json
{
  "data": [
    {
      "id": 5,
      "type": "FILE_APPROVED",
      "title": "Your file was approved",
      "message": "Your file 'Q1 Report' was approved by System Administrator",
      "related_entity_type": "file",
      "related_entity_id": 10,
      "is_read": false,
      "created_at": "2026-02-28T09:00:00Z"
    }
  ],
  "meta": {
    "request_id": "uuid",
    "page": 1,
    "per_page": 20,
    "total": 3,
    "total_pages": 1
  }
}
```

**Notification item fields:**

| Field | Type | Nullable | Description |
|---|---|---|---|
| `id` | `integer` | No | Primary key |
| `type` | `string` | No | Notification type constant (see Section 5) |
| `title` | `string` | No | Short heading (max 300 chars) |
| `message` | `string` | No | Full message body (max 2000 chars) |
| `related_entity_type` | `string` | Yes | e.g., `"file"` |
| `related_entity_id` | `integer` | Yes | ID of the related resource |
| `is_read` | `boolean` | No | Whether the user has read it |
| `created_at` | `string (ISO 8601)` | Yes | Creation timestamp |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |

---

### GET `/api/v1/notifications/count`

Get the count of unread notifications for the current user.

**Authentication required:** Yes
**Permission required:** None

**Query Parameters:** None

**Success Response** `200 OK`:

```json
{
  "data": { "unread_count": 3 },
  "meta": { "request_id": "uuid" }
}
```

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |

---

### PUT `/api/v1/notifications/{notification_id}/read`

Mark a specific notification as read.

**Authentication required:** Yes
**Permission required:** None

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `notification_id` | `integer` | Notification's primary key |

**Request Body:** None

**Success Response** `200 OK`:

```json
{
  "message": "Notification marked as read",
  "meta": { "request_id": "uuid" }
}
```

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `404` | `NOT_FOUND` | Notification not found or belongs to another user |

---

### PUT `/api/v1/notifications/read-all`

Mark all of the current user's unread notifications as read in one call.

**Authentication required:** Yes
**Permission required:** None

**Request Body:** None

**Success Response** `200 OK`:

```json
{
  "data": { "marked_count": 5 },
  "meta": { "request_id": "uuid" }
}
```

| Field | Type | Description |
|---|---|---|
| `marked_count` | `integer` | Number of notifications that were marked as read |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |

---

### DELETE `/api/v1/notifications/{notification_id}`

Delete a specific notification.

**Authentication required:** Yes
**Permission required:** None

**Path Parameters:**

| Parameter | Type | Description |
|---|---|---|
| `notification_id` | `integer` | Notification's primary key |

**Success Response** `200 OK`:

```json
{
  "message": "Notification deleted",
  "meta": { "request_id": "uuid" }
}
```

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |
| `404` | `NOT_FOUND` | Notification not found or belongs to another user |

---

### DELETE `/api/v1/notifications/clear-all`

Delete all notifications for the current user.

**Authentication required:** Yes
**Permission required:** None

**Request Body:** None

**Success Response** `200 OK`:

```json
{
  "data": { "deleted_count": 12 },
  "meta": { "request_id": "uuid" }
}
```

| Field | Type | Description |
|---|---|---|
| `deleted_count` | `integer` | Number of notifications that were deleted |

**Error Responses:**

| Status | Code | Condition |
|---|---|---|
| `401` | `UNAUTHORIZED` | Not authenticated |

---

## 16. HEALTH Endpoints

These endpoints are under the `/api/v1` prefix and do **not** require authentication.

---

### GET `/api/v1/health`

Liveness probe — confirms the app process is running.

**Authentication required:** No

**Success Response** `200 OK`:

```json
{ "status": "ok" }
```

---

### GET `/api/v1/health/ready`

Readiness probe — confirms the app can serve traffic (checks DB connectivity).

**Authentication required:** No

**Success Response** `200 OK` (DB connected):

```json
{ "status": "ok", "database": "connected" }
```

**Degraded Response** `200 OK` (DB unavailable — returns 200 but with error info):

```json
{ "status": "error", "database": "...error message..." }
```

---

## 17. Quick Reference: All Endpoints

| Method | Path | Permission | Rate Limit | Auth |
|---|---|---|---|---|
| `POST` | `/api/v1/auth/login` | None | 10/min | No |
| `POST` | `/api/v1/auth/logout` | None | None | Yes |
| `POST` | `/api/v1/auth/refresh` | None | 20/min | No |
| `GET` | `/api/v1/auth/me` | None | None | Yes |
| `PUT` | `/api/v1/auth/me/password` | None | 5/min | Yes |
| `GET` | `/api/v1/users` | `user.browse` | None | Yes |
| `POST` | `/api/v1/users` | `user.create` | None | Yes |
| `GET` | `/api/v1/users/{user_id}` | `user.browse` | None | Yes |
| `PUT` | `/api/v1/users/{user_id}` | `user.edit` | None | Yes |
| `DELETE` | `/api/v1/users/{user_id}` | `user.delete` | None | Yes |
| `GET` | `/api/v1/roles` | `role.browse` | None | Yes |
| `POST` | `/api/v1/roles` | `role.create` | None | Yes |
| `GET` | `/api/v1/roles/{role_id}` | `role.browse` | None | Yes |
| `PUT` | `/api/v1/roles/{role_id}` | `role.edit` | None | Yes |
| `DELETE` | `/api/v1/roles/{role_id}` | `role.delete` | None | Yes |
| `GET` | `/api/v1/roles/permissions/list` | `role.browse` | None | Yes |
| `GET` | `/api/v1/divisions` | None (scoped) | None | Yes |
| `POST` | `/api/v1/divisions` | `division.create` | None | Yes |
| `GET` | `/api/v1/divisions/{division_id}` | None | None | Yes |
| `PUT` | `/api/v1/divisions/{division_id}` | `division.edit` | None | Yes |
| `DELETE` | `/api/v1/divisions/{division_id}` | `division.delete` | None | Yes |
| `GET` | `/api/v1/folders` | `folder.browse` | None | Yes |
| `POST` | `/api/v1/folders` | `folder.create` | None | Yes |
| `GET` | `/api/v1/folders/{folder_id}` | `folder.browse` | None | Yes |
| `PUT` | `/api/v1/folders/{folder_id}` | `folder.edit` | None | Yes |
| `DELETE` | `/api/v1/folders/{folder_id}` | `folder.delete` | None | Yes |
| `GET` | `/api/v1/folders/{folder_id}/tree` | `folder.browse` | None | Yes |
| `GET` | `/api/v1/folders/{folder_id}/contents` | `folder.browse` | None | Yes |
| `GET` | `/api/v1/files` | `file.browse` | None | Yes |
| `POST` | `/api/v1/files/upload` | `file.upload` | 30/min | Yes |
| `GET` | `/api/v1/files/recent` | None | None | Yes |
| `GET` | `/api/v1/files/search` | None | None | Yes |
| `GET` | `/api/v1/files/my-uploads` | None | None | Yes |
| `GET` | `/api/v1/files/{file_id}` | None | None | Yes |
| `PUT` | `/api/v1/files/{file_id}` | `file.edit` | None | Yes |
| `DELETE` | `/api/v1/files/{file_id}` | `file.delete` | None | Yes |
| `GET` | `/api/v1/files/{file_id}/download` | None | None | Yes |
| `GET` | `/api/v1/files/{file_id}/preview` | None | None | Yes |
| `GET` | `/api/v1/approvals/pending` | `file.approve` | None | Yes |
| `POST` | `/api/v1/approvals/{file_id}/approve` | `file.approve` | None | Yes |
| `POST` | `/api/v1/approvals/{file_id}/reject` | `file.approve` | None | Yes |
| `GET` | `/api/v1/approvals/history` | `file.approve` | None | Yes |
| `GET` | `/api/v1/audit-logs` | `audit_log.browse` | None | Yes |
| `GET` | `/api/v1/audit-logs/export` | `audit_log.export` | None | Yes |
| `GET` | `/api/v1/audit-logs/{log_id}` | `audit_log.browse` | None | Yes |
| `GET` | `/api/v1/notifications` | None | None | Yes |
| `GET` | `/api/v1/notifications/count` | None | None | Yes |
| `PUT` | `/api/v1/notifications/{notification_id}/read` | None | None | Yes |
| `PUT` | `/api/v1/notifications/read-all` | None | None | Yes |
| `DELETE` | `/api/v1/notifications/{notification_id}` | None | None | Yes |
| `DELETE` | `/api/v1/notifications/clear-all` | None | None | Yes |
| `GET` | `/api/v1/health` | None | None | No |
| `GET` | `/api/v1/health/ready` | None | None | No |

---

## 18. Important Implementation Notes for Frontend

### 1. Token Storage Strategy

- Store the **access token** in memory (React state / Zustand / Pinia) — not `localStorage` (XSS risk).
- Store the **refresh token** in an `httpOnly` cookie or `sessionStorage` depending on your security posture.
- Intercept `401 UNAUTHORIZED` responses and call `POST /auth/refresh` to renew the access token automatically before retrying the original request.

### 2. Division Scoping

- All file and folder endpoints are silently scoped by `current_user.division_id` on the server. You do **not** send `division_id` as a parameter for these endpoints.
- Users without a `division_id` assigned cannot browse files/folders (they will get empty results or errors).

### 3. Routing Order (Static Paths before Path Parameters)

FastAPI resolves routes in declaration order. Some routers declare static segments before `{id}` path parameters:

- `/api/v1/files/recent`, `/api/v1/files/search`, `/api/v1/files/my-uploads` — registered before `/api/v1/files/{file_id}`.
- `/api/v1/approvals/pending`, `/api/v1/approvals/history` — registered before `/api/v1/approvals/{file_id}/...`.
- `/api/v1/roles/permissions/list` — registered before `/api/v1/roles/{role_id}`.
- `/api/v1/notifications/count`, `/api/v1/notifications/read-all`, `/api/v1/notifications/clear-all` — registered before `/{notification_id}` paths.

Your frontend must use the **exact paths listed** — they are already resolved correctly server-side.

### 4. File Upload — Form Data, Not JSON

`POST /api/v1/files/upload` is `multipart/form-data`. Use `FormData` in JavaScript; do **not** use `JSON.stringify`. Do **not** manually set `Content-Type` — let the browser set it with the boundary.

```javascript
const formData = new FormData();
formData.append('file', fileBlob, 'report.pdf');
formData.append('folder_id', '5');
formData.append('display_name', 'Q1 Report');

fetch('/api/v1/files/upload', {
  method: 'POST',
  headers: { 'Authorization': `Bearer ${token}` },
  body: formData,
});
```

### 5. Datetime Format

All datetime fields in responses are **ISO 8601 UTC** strings (e.g., `"2026-02-27T12:00:00Z"`). Send datetime query parameters (e.g., `date_from`, `date_to`) in the same format.

### 6. Pagination Pattern

All paginated endpoints accept `page` (1-indexed) and `per_page` (1–100). The `meta` object always contains `total` and `total_pages` for building pagination UI.

### 7. RBAC UI Guidance

- Call `GET /api/v1/auth/me` on login to get `is_superadmin` and `role_id`.
- Call `GET /api/v1/roles/{role_id}` to get the full permission list for the user's role.
- Use `permissions[].module` and `permissions[].action` to gate UI elements (buttons, menu items, routes).
- Superadmin users (`is_superadmin: true`) have all permissions — skip the permission check entirely for them.

### 8. File path is Never Exposed

The server-side `file_path` (physical disk path) is **never** returned in any API response. Use `GET /api/v1/files/{file_id}/download` to stream file content.

### 9. Production Security Headers

In production mode, the API adds these response headers automatically:
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Content-Security-Policy: default-src 'none'`
- `Strict-Transport-Security: max-age=31536000; includeSubDomains`

Swagger UI (`/docs`) and ReDoc (`/redoc`) are **disabled** in production.
