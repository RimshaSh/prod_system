# Implementation Plan — Production Incident Management System

**Status:** Approved (2026-12-17)
**Date:** 2026-12-17
**Inputs:** requirement.md (approved), architecture.md (approved), modules/*/spec.md and test-cases.md (317 test cases)

---

## 1. Approach

- **Order:** boilerplate first, then backend modules in dependency order, then the frontend, then end-to-end hardening.
- **Test cases drive the build.** For each module:
  1. Write the pytest tests named after the test-case IDs (for example `test_INC_TC_21_blocked_by_open_mitigation`).
  2. Implement until they pass.
  3. Check the edge cases off.
- **Definition of done for each module:**
  - every backend test case in its test-cases.md passes;
  - ruff and mypy are clean;
  - service-layer coverage is at least 80%.
  - Frontend-tagged test cases are done in Phase 7.
- **Git:**
  - Documentation and `conversation.txt` keep being pushed as we go.
  - **Code is committed locally at the end of each phase but NOT pushed** until you give final review approval (step 7).
- **Environment:**
  - Postgres 16 runs in Docker, as do the API (Python 3.12 image) and the web app (Node 20 image).
  - Tests run inside the API container against a separate `incident_test` database.

## 2. Module Dependency Order

```
core ─▶ auth ─▶ users ─▶ services ─▶ timeline ─▶ participants ─▶ incidents
                                                                    │
                     ┌───────────────┬──────────────┬───────────────┤
              status-updates   action-items     realtime        postmortems
                                                                    │
                                                                dashboard
```
- The timeline has to exist before incidents can record events.
- Incidents call into participants (initial IC) and into action-items (resolve guard). The action-items dependency is added in Phase 4, behind an interface, so it isn't a circular import.

## 3. Phases

### Phase 0: Boilerplate (step 6a)
- Repo layout as in architecture.md §4, plus `README.md`, `.env.example`, `.gitignore`, `docker-compose.yml` (db, api, web) and a Makefile or npm scripts.
- **API skeleton:**
  - `pyproject.toml` (fastapi, uvicorn, sqlalchemy, alembic, psycopg, pydantic-settings, pyjwt, bcrypt, slowapi, structlog; dev: pytest, pytest-cov, httpx, ruff, mypy);
  - `app/main.py` with a `/api/v1/health` route;
  - Alembic initialised;
  - empty module packages;
  - test DB fixtures in `conftest.py` (a transaction per test, rolled back afterwards).
- **Web skeleton:** Vite + React + TS + Tailwind + React Router + TanStack Query; layout shell with nav; Vitest + RTL set up; an `npm run gen:api` script (openapi-typescript).
- **Exit criteria:**
  - `docker compose up` brings everything up;
  - `/api/v1/health` returns 200;
  - the web app shows the shell;
  - one example test passes in each app.

### Phase 1: Foundation (core, auth, users)
- core: config, db session with event dispatch after commit, event bus, errors, security, pagination.
- First migration: users, teams, refresh_tokens.
- auth: register, login, refresh with rotation and reuse detection, logout, me, rate limit.
- users: list and search, role change, deactivate and activate (with the guards), teams.
- **Tests:** CORE-TC-01..19, AUTH-TC-01..20, USR-TC-01..17.

### Phase 2: Catalog and incident core (services, timeline, participants, incidents)
- Migration: services, incidents, incident_services, participants (partial unique indexes), timeline_entries.
- services, including `compute_health` and `assert_attachable`.
- timeline: IN_TX subscriber, gapless seq under an incident row lock, notes, soft delete, `after_seq`.
- participants: join/leave, roles, IC handover, `ensure_participant`.
- incidents: declare, state machine, severity, services, edits, optimistic concurrency, acknowledge, filters and search, metrics fields, `stale_update` and `ic_unavailable`.
- **Tests:** SVC-*, TL-*, PAR-*, INC-* (all except the resolve-guard tests INC-TC-21..26, which wait for Phase 3).

### Phase 3: Communication and actions (status-updates, action-items)
- Migration: status_updates, action_items.
- status-updates: permissions, visibility filtering, `last_update_at` hook (no version bump).
- action-items: CRUD, state machine, automatic participant add, due-date rules, My Actions, `count_open_mitigations`.
- Wire in the incidents resolve guard and override.
- **Tests:** UPD-TC-01..20, ACT-TC-01..30, INC-TC-21..26.

### Phase 4: Realtime
- Connection manager, `/ws/incidents/{id}`, `/ws/global`, auth close codes, viewer filtering, heartbeat, broadcaster on the timeline's after-commit hook.
- **Tests:** RT-TC-01..15, RT-TC-20.

### Phase 5: Postmortems and dashboard
- Migration: postmortems.
- postmortems: create with pre-fill, edit with versioning, submit/publish/return, reopen subscriber, Markdown export.
- dashboard: summary and metrics with SQL aggregates.
- Seed script (`python -m app.seed`): admin, 2 responders, 1 viewer, 3 teams, 6 services, 1 open SEV2 incident with activity, and 1 resolved incident with a published postmortem.
- **Tests:** PM-TC-01..26, DSH-TC-01..16.

### Phase 6: OpenAPI contract
- Generate the frontend types from `/openapi.json`, and check that every endpoint in the specs is present with the right response models.

### Phase 7: Frontend
- Order:
  1. auth (login, register, silent refresh)
  2. app shell and nav, adjusted to the user's role
  3. dashboard
  4. incidents list and declare modal
  5. incident detail page (header with status and severity controls, participants, updates with stale banner, action items, timeline with notes)
  6. `useIncidentSocket` live updates
  7. My Actions
  8. services
  9. postmortem editor and export
  10. admin users page
- 409 conflict toast that reloads the page; error toasts that use the error envelope.
- **Tests:** frontend-tagged cases (AUTH-TC-21/22, UPD-TC-21/22, ACT-TC-31, PM-TC-27, DSH-TC-17/18, RT-TC-16..19, INC-TC-49).

### Phase 8: Hardening and final review
- Full test run plus a coverage report.
- Manual smoke test of the full flow: declare → join → update → actions → resolve guard → resolve → postmortem → publish → export.
- Check against requirement.md: a traceability table in README (FR → module → tests).
- Update README with setup, run, test and the demo accounts.
- **→ STOP for your final review. Push code to GitHub only after you approve.**

## 4. Deliverables Checklist
- [ ] Phase 0 boilerplate runs with `docker compose up`
- [ ] Phases 1–5: all backend tests green
- [ ] Phase 7: UI complete, frontend tests green
- [ ] README with setup and traceability
- [ ] conversation.txt kept up to date throughout
- [ ] Final review → push

## 5. Risks and Mitigations
| Risk | Mitigation |
|---|---|
| Timeline seq race under concurrent writes | Row lock on the incident (`FOR UPDATE`) + `UNIQUE(incident_id, seq)`; TL-TC-04 tests it |
| IC uniqueness under concurrent handovers | Partial unique index + row lock; PAR-TC-17 |
| WebSocket tests are flaky | Use TestClient's websocket support with in-process dispatch; mock time for the heartbeat tests |
| Local Python is 3.14 but the containers use 3.12 | Run tests in the Docker image as the reference; pin versions |
| Scope is large (317 test cases) | The phases are independently demoable; backend first, so the API is usable early through Swagger `/docs` |

## 6. Decisions (resolved at approval)
| # | Decision | Choice |
|---|---|---|
| 1 | Phase order | Backend first (Phases 1–5), then the frontend (Phase 7) |
| 2 | Git flow | Commit code locally at the end of each phase; push only after the final review |
| 3 | Demo data | Full demo seed (Phase 5) |
| 4 | Branching (Claude, minor) | Code is committed on a local-only `develop` branch. `main` carries only docs and `conversation.txt`, which are pushed as we go. After final approval, `develop` is merged into `main` and pushed. |
