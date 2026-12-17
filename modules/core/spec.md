# Module Spec: core (shared infrastructure)

**Code:** `apps/api/app/core/`
**Requirements:** NFR-1, NFR-3, NFR-4, NFR-7

## 1. Purpose
Cross-cutting infrastructure that every module uses: configuration, DB session handling, domain event bus, error handling, security helpers and pagination.

## 2. Components

### 2.1 Config (`config.py`)
- Pydantic `Settings` loaded from environment / `.env`.
- Keys:
  - `DATABASE_URL`
  - `JWT_SECRET` (required; startup fails if missing or shorter than 32 characters)
  - `JWT_ACCESS_TTL_MIN=15`
  - `JWT_REFRESH_TTL_DAYS=7`
  - `CORS_ORIGINS`
  - `STALE_UPDATE_MINUTES_SEV12=30`
  - `ENV` (`dev|test|prod`)

### 2.2 Database (`db.py`)
- SQLAlchemy 2.0 engine and `SessionLocal`.
- FastAPI dependency `get_db()` yields one session per request and commits when the handler succeeds, or rolls back on any exception.
- `Base` declarative class with `id` (int PK) and `created_at` (UTC, server default).

### 2.3 Domain event bus (`events.py`)
- `DomainEvent` base dataclass with fields `incident_id: int | None`, `actor_id: int | None`, `occurred_at: datetime`, `public: bool`.
- `EventBus` offers:
  - `subscribe(event_type, handler, phase)`, where `phase` is `IN_TX` or `AFTER_COMMIT`.
  - `publish(session, event)`:
    - runs `IN_TX` handlers immediately with the same session; an exception aborts the transaction;
    - queues `AFTER_COMMIT` handlers on the session (`session.info["pending_events"]`).
- After a successful commit, `get_db` dispatches the queued events. An exception in an after-commit handler is logged and never reaches the client.
- After a rollback, the queued events are discarded.

### 2.4 Errors (`errors.py`)
- `AppError(code, message, status, details=None)` with subclasses:
  - `NotFound` (404)
  - `Forbidden` (403)
  - `Unauthorized` (401)
  - `Conflict` (409)
  - `ValidationFailed` (422)
  - `BusinessRuleViolation` (422)
- Exception handlers render every error as `{"error": {"code", "message", "details"}}`:
  - FastAPI `RequestValidationError` becomes 422 with code `VALIDATION_ERROR`.
  - An unhandled exception becomes 500 with code `INTERNAL_ERROR`, and the response contains no stack trace.

### 2.5 Security helpers (`security.py`)
- `hash_password` and `verify_password` (bcrypt, cost 12).
- `create_access_token(user)` and `decode_access_token(token)`, using HS256 with claims `sub`, `role`, `exp` and `iat`.
- `get_current_user` dependency:
  - reads `Authorization: Bearer <token>`;
  - loads the user;
  - rejects users that don't exist or are inactive (401).
- `require_role(*roles)` dependency factory, returning 403 when the role doesn't match.

### 2.6 Pagination (`pagination.py`)
- `PageParams(page>=1, 1<=page_size<=100, default 20)`.
- `Page[T]` response with fields `items`, `total`, `page` and `page_size`.

### 2.7 Time
- All datetimes are timezone-aware UTC. Helper `utcnow()`.

## 3. Rules
- R1: Modules never import another module's `repository` or `models` to write data. They call that module's `service` or publish events.
- R2: Every mutation that matters to an incident publishes a domain event.

## 4. Out of scope
Distributed event bus and message brokers (v2).
