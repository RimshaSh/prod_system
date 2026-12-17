# Module Spec: services (service catalog)

**Code:** `apps/api/app/modules/services/`, `apps/web/src/features/services/`
**Requirements:** FR-2.1 – FR-2.4

## 1. Purpose
The catalog of things that can break, and the current health of each one.

## 2. Data
`Service(id, name, description, team_id FK?, tier[1|2|3], is_archived, created_at, updated_at)`
- Partial unique index on `lower(name)` WHERE `is_archived = false`.

## 3. API

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/v1/services?include_archived=false&q=` | any authenticated user | List services with computed `health` |
| GET | `/api/v1/services/{id}` | any authenticated user | One service, with `health` and its `open_incidents` (id, number, severity) |
| POST | `/api/v1/services` | ADMIN | `{name, description?, team_id?, tier}` |
| PATCH | `/api/v1/services/{id}` | ADMIN | Partial update |
| POST | `/api/v1/services/{id}/archive` | ADMIN | Archive the service |
| POST | `/api/v1/services/{id}/unarchive` | ADMIN | Unarchive the service |

## 4. Health Calculation (FR-2.3)
- `health = worst(map(severity) for open incidents affecting the service)`, where "open" means status ≠ RESOLVED.
- The mapping is: SEV1 → `MAJOR_OUTAGE`, SEV2 → `PARTIAL_OUTAGE`, SEV3/SEV4 → `DEGRADED`.
- With no open incidents, health is `OPERATIONAL`.
- Order, from best to worst: OPERATIONAL < DEGRADED < PARTIAL_OUTAGE < MAJOR_OUTAGE.
- Health is computed when the service is read (one aggregate query for list views). It is never stored.
- Exposed as the pure function `compute_health(severities: list[Severity]) -> Health`.

## 5. Business Rules
- **SVC-R1:** Name is 1–100 characters after trimming, and unique among non-archived services (case-insensitive). A clash returns 409 `SERVICE_NAME_TAKEN`.
- **SVC-R2:** Tier must be 1, 2 or 3. Tier 1 is the most critical.
- **SVC-R3:** Archived services cannot be attached to new incidents (enforced in the incidents module through `services_service.assert_attachable(ids)`).
- **SVC-R4:** A service with open incidents **cannot be archived** (422 `SERVICE_HAS_OPEN_INCIDENTS`).
- **SVC-R5:** Unarchiving fails with 409 if an active service now uses the same name.
- **SVC-R6:** `team_id` must refer to an existing team (422).
- **SVC-R7:** Services are never hard-deleted, because past incidents refer to them.

## 6. Frontend
- Services page: a list with a health badge for each service (colours: green, yellow, orange, red).
- Admin create and edit form.
