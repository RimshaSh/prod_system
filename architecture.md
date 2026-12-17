# Architecture — Production Incident Management System

**Status:** Approved (2026-12-17)
**Date:** 2026-12-17
**Based on:** requirement.md (approved)

---

## 1. Tech Stack Decision

### Options considered

| | Option A: TypeScript full stack | **Option B: Python FastAPI + React (selected)** | Option C: Java Spring Boot + React |
|---|---|---|---|
| Backend | Node.js 20 + Express | **FastAPI (Python 3.12)** | Spring Boot 3 (Java 21) |
| DB / ORM | PostgreSQL + Prisma | **PostgreSQL 16 + SQLAlchemy 2.0 + Alembic** | PostgreSQL + JPA + Flyway |
| Pros | One language | Clean and fast. Automatic OpenAPI docs. Pydantic validation. | Enterprise-grade |
| Cons | Less enforced structure | Two languages (handled by generating TS types from OpenAPI) | Heavy and slow to build |

**Decision (user, 2026-12-17): Option B, Python FastAPI + React, styled with Tailwind CSS.**

### Selected stack

| Layer | Choice |
|---|---|
| Backend language | Python 3.12 (type hints everywhere, checked with mypy) |
| Web framework | FastAPI + Uvicorn |
| Validation | Pydantic v2 (request and response schemas) |
| Database | PostgreSQL 16 |
| ORM / migrations | SQLAlchemy 2.0 (sync sessions) + Alembic |
| Auth | JWT access token (15 min, PyJWT) + httpOnly refresh cookie (7 days); passwords hashed with bcrypt |
| Real-time | FastAPI native WebSockets, with an in-process connection manager that keeps one room per incident |
| Frontend | React 18 + Vite + TypeScript, React Router, TanStack Query, **Tailwind CSS** |
| API types on the frontend | `openapi-typescript` generates TS types from FastAPI's `/openapi.json`, so client and server can't drift apart |
| Backend tests | pytest + FastAPI TestClient (httpx), run against a real Postgres test database |
| Frontend tests | Vitest + React Testing Library |
| Lint / format | ruff + mypy (backend); ESLint + Prettier (frontend) |
| Packaging | Docker Compose (db, api, web); `pyproject.toml` (backend); npm (frontend) |
| Logging | Python `logging` with JSON output (structlog) |

Sync SQLAlchemy is a minor decision. It is simpler and more predictable for this scale (fewer than 100 users). FastAPI runs sync handlers in a thread pool, and the WebSocket path is async.

## 2. High-Level Architecture

```
┌──────────────────────┐  HTTPS (REST /api/v1)   ┌──────────────────────────────────┐
│  React SPA (web)     │ ──────────────────────▶ │  FastAPI app (api)               │
│  TanStack Query      │                         │  ┌────────────────────────────┐  │
│  Tailwind            │ ◀══ WebSocket ════════▶ │  │ Modules: router → service  │  │
│  WS client           │  /ws/incidents/{id}     │  │  → repository (SQLAlchemy) │  │
└──────────────────────┘                         │  └─────────────┬──────────────┘  │
                                                 │       Domain Event Bus           │
                                                 │   ┌───────────┼────────────┐     │
                                                 │ timeline   realtime   (future:   │
                                                 │ recorder   broadcaster notifiers)│
                                                 └───────────────┬──────────────────┘
                                                                 │ SQLAlchemy
                                                          ┌──────▼──────┐
                                                          │ PostgreSQL  │
                                                          └─────────────┘
```

### Key design patterns
1. **Modular monolith.** Each backend module is a Python package containing `router.py`, `service.py`, `repository.py`, `schemas.py` (Pydantic) and `models.py` (SQLAlchemy). Modules call each other only through service functions or domain events.
2. **Domain event bus** (in-process, typed dataclass events). Services publish events such as `IncidentStatusChanged` or `ActionItemCreated`. Two subscribers react to them:
   - the **timeline** module, which writes an append-only entry **inside the same DB transaction**, so the timeline never misses an event (FR-7.1, NFR-4);
   - the **realtime** module, which broadcasts **after commit** to the incident's WebSocket room (FR-5.3).

   Future Slack or email notifiers plug in here as more subscribers.
3. **Optimistic concurrency.** `Incident.version` is checked on every mutation. A mismatch returns `409 Conflict`.
4. **RBAC on the server** through FastAPI dependencies: `Depends(require_role(...))` and `Depends(require_incident_role("IC"))`.
5. **Missed events.** Each timeline entry has an increasing `seq`. On reconnect the client calls `GET /incidents/{id}/timeline?after_seq=N`.

## 3. Modules

The specs and test cases live in a **top-level `modules/<module>/` folder** (user decision). The code lives in `apps/api/app/modules/<module>/` and `apps/web/src/features/<module>/`. Each test-cases.md ID (for example `INC-TC-07`) maps to a named pytest test, so you can trace from doc to test.

| Module | Responsibility | Requirements |
|---|---|---|
| `auth` | Register, login, refresh, logout, JWT dependency | FR-1.1, FR-1.2 |
| `users` | User management, platform roles, deactivation | FR-1.3, FR-1.4 |
| `services` | Service catalog, health calculation | FR-2 |
| `incidents` | Declare, lifecycle, severity, filtering, timestamps | FR-3 |
| `participants` | Join/leave, incident roles, IC handover | FR-4 |
| `status-updates` | Internal/public updates, stale-update reminder | FR-5 |
| `action-items` | CRUD, statuses, My Actions, resolve guard | FR-6 |
| `timeline` | Event subscriber, manual notes, soft delete | FR-7 |
| `postmortems` | Generate, edit, review flow, Markdown export | FR-8 |
| `dashboard` | Active incidents, service health, MTTA/MTTR | FR-9 |
| `realtime` | WebSocket endpoint, room authorization, broadcasting | FR-5.3 |
| `core` (shared) | Config, DB session, event bus, errors, security helpers | — |

## 4. Repository Layout

```
prod_system/
├── requirement.md  architecture.md  plan.md  conversation.txt
├── docker-compose.yml  .env.example  README.md
├── modules/                          # documentation: one folder per module
│   ├── auth/            spec.md  test-cases.md
│   ├── users/           spec.md  test-cases.md
│   ├── services/        …
│   └── … (all 11 modules)
├── apps/
│   ├── api/
│   │   ├── pyproject.toml  alembic.ini  alembic/
│   │   ├── app/
│   │   │   ├── main.py
│   │   │   ├── core/                 # config, db, events, errors, security
│   │   │   └── modules/<module>/     # router, service, repository, schemas, models
│   │   └── tests/<module>/test_*.py
│   └── web/
│       ├── package.json  vite.config.ts  tailwind.config.js
│       └── src/
│           ├── api/                  # generated OpenAPI types + fetch client
│           ├── lib/                  # auth context, websocket hook
│           └── features/<module>/    # pages and components
```

## 5. Data Model (core entities)

```
User(id, email UNIQUE, name, password_hash, role[ADMIN|RESPONDER|VIEWER], is_active, created_at)
Team(id, name UNIQUE)
Service(id, name, description, team_id, tier[1-3], is_archived, created_at)
   └ UNIQUE(lower(name)) WHERE is_archived = false
Incident(id, number SERIAL → "INC-0042", title, description, severity[SEV1-4],
         status[INVESTIGATING|IDENTIFIED|MONITORING|RESOLVED], declared_by_id,
         declared_at, acknowledged_at?, resolved_at?, last_update_at, version)
IncidentService(incident_id, service_id)                    -- many-to-many
Participant(incident_id, user_id, role[IC|COMMS_LEAD|RESPONDER], joined_at, left_at?)
   └ partial UNIQUE(incident_id) WHERE role='IC' AND left_at IS NULL  -- exactly one IC
StatusUpdate(id, incident_id, author_id, message, status_at_post, visibility[INTERNAL|PUBLIC], created_at)
ActionItem(id, incident_id, title, assignee_id?, due_date?, type[MITIGATION|FOLLOW_UP],
           status[OPEN|IN_PROGRESS|DONE|CANCELLED], created_by_id, created_at, updated_at)
TimelineEntry(id, incident_id, seq, type, actor_id, payload JSONB, is_deleted, created_at)
   └ UNIQUE(incident_id, seq); append-only
Postmortem(id, incident_id UNIQUE, status[DRAFT|IN_REVIEW|PUBLISHED], summary, impact,
           root_cause, went_well, went_wrong, author_id, published_at?, updated_at)
RefreshToken(id, user_id, token_hash, expires_at, revoked_at?)
```

Service health is **computed** from open incidents, not stored. Severity maps to health as follows: SEV1 → Major Outage, SEV2 → Partial Outage, SEV3/SEV4 → Degraded.

## 6. API Conventions

- Base path `/api/v1`, JSON only, field names in snake_case, all times in ISO-8601 UTC.
- Errors use one shape: `{ "error": { "code", "message", "details"? } }`, with status codes 400, 401, 403, 404, 409, 422 and 500. A handler maps FastAPI's default 422 to this shape.
- List endpoints use pagination: `?page=&page_size=` (max 100).
- Example endpoints: `POST /incidents`, `PATCH /incidents/{id}/status`, `POST /incidents/{id}/participants`, `POST /incidents/{id}/updates`, `GET /incidents/{id}/timeline?after_seq=`, `POST /incidents/{id}/postmortem`, `GET /postmortems/{id}/export.md`.
- WebSocket: `/ws/incidents/{id}?token=<access JWT>`. The server checks the user can see the incident, then pushes `{seq, type, payload}`. Viewers receive public events only.
- Interactive API docs are served at `/docs` (Swagger UI).

## 7. Security

- Passwords are hashed with bcrypt (cost 12). Refresh tokens are stored hashed and rotated on every use.
- CORS is limited to the web origin. Login is rate-limited (slowapi).
- Pydantic sets length limits on all input (title ≤ 200, message ≤ 5000).
- React escapes output. Postmortem Markdown is rendered with DOMPurify sanitization.
- Secrets come from `.env`, and only `.env.example` is committed.

## 8. Testing Strategy

- **Unit tests:** service-layer logic (state machine, IC invariant, resolve guard, health calculation).
- **Integration tests:** pytest + TestClient against a real Postgres test database. Each test runs in a transaction that is rolled back afterwards.
- **Frontend tests:** Vitest + RTL for the critical flows (login, declare incident, post update).
- **Coverage target:** at least 80% on backend services (pytest-cov).

## 9. Local Run

- `docker compose up` starts `db` (postgres:16), `api` (port 8000) and `web` (port 5173).
- `alembic upgrade head` runs on API startup. `python -m app.seed` loads demo data: an admin user, sample services and a sample incident.

## 10. Decisions Log

| # | Decision | Choice | By |
|---|---|---|---|
| 1 | Tech stack | Python FastAPI + React | User |
| 2 | Location of spec and test-case files | Top-level `modules/<module>/` | User |
| 3 | Styling | Tailwind CSS | User |
| 4 | ORM mode | Sync SQLAlchemy 2.0 | Claude (minor) |
| 5 | Real-time transport | FastAPI native WebSockets | Claude (minor) |
| 6 | Frontend API types | Generated from OpenAPI | Claude (minor) |
