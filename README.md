# Production Incident Management System

A single place to declare, coordinate, communicate, resolve and document production incidents.

- **Docs:** [requirement.md](requirement.md), [architecture.md](architecture.md), [plan.md](plan.md), plus `spec.md` and `test-cases.md` for each module in [modules/](modules/)
- **Stack:**
  - Backend: FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16, WebSockets
  - Frontend: React 18, Vite, TypeScript, TanStack Query, Tailwind

## Run with Docker

```bash
cp .env.example .env    # set JWT_SECRET to a random string of 32+ characters
docker compose up --build
```

- Web: http://localhost:5173
- API: http://localhost:8000, with docs at http://localhost:8000/docs
- Postgres is exposed on host port **5433** (change it with `DB_HOST_PORT`).

The first account you register becomes **ADMIN**. Add services under *Services*, then declare an incident.

## Run tests

Backend (needs the Docker `db` service running):

```bash
cd apps/api
python -m venv .venv && .venv/Scripts/pip install -e ".[dev]"   # use .venv/bin on macOS/Linux
.venv/Scripts/python -m pytest
```

Frontend:

```bash
cd apps/web && npm install && npm test
```

## What's implemented

| Area | Backend | UI |
|---|---|---|
| Auth: register, login, refresh rotation, rate limit | ✅ | ✅ |
| Users, roles, deactivation, teams | ✅ | ✅ (admin users page) |
| Service catalog and computed health | ✅ | ✅ |
| Incident lifecycle: severity, status machine, optimistic concurrency, search | ✅ | ✅ |
| People: join/leave, roles, atomic IC handover | ✅ | ✅ |
| Status updates (internal/public), stale-update banner | ✅ | ✅ |
| Action items, My Actions, resolve guard with IC override | ✅ | ✅ |
| Append-only timeline and notes | ✅ | ✅ |
| Real-time WebSocket updates with gap recovery | ✅ | ✅ |
| Dashboard (active incidents, health, MTTA/MTTR) | uses existing endpoints | ✅ |
| Postmortems (FR-8) | ⏳ not yet built (spec in `modules/postmortems`) | ⏳ |

Test focus: the important cases from each module's test-cases.md. There are 146 backend tests and a set of frontend tests.
