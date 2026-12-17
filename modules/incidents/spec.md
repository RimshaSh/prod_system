# Module Spec: incidents

**Code:** `apps/api/app/modules/incidents/`, `apps/web/src/features/incidents/`
**Requirements:** FR-3.1 – FR-3.8, FR-6.4 (resolve guard check), NFR-4

## 1. Purpose
Declare incidents and manage their lifecycle: status, severity, affected services, timestamps, listing and search.

## 2. Data
- `Incident`:
  - `id`, `number` (sequence), `title`, `description`
  - `severity[SEV1..SEV4]`
  - `status[INVESTIGATING|IDENTIFIED|MONITORING|RESOLVED]`
  - `declared_by_id`, `declared_at`, `acknowledged_at?`, `resolved_at?`
  - `last_update_at`, `version` (int, starts at 1)
- `IncidentService(incident_id, service_id)` with a PK on the pair.
- The display key is `"INC-" + zero-padded number (4 digits, more digits when needed)`, for example `INC-0042` or `INC-12345`.

## 3. API

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/v1/incidents` | RESPONDER, ADMIN | Declare: `{title, description?, severity, service_ids[]}` |
| GET | `/api/v1/incidents` | any authenticated user | List: `?status=&severity=&service_id=&from=&to=&q=&page=&page_size=`; sorted by `declared_at` desc by default |
| GET | `/api/v1/incidents/{id}` | any authenticated user | Detail, including services, participants summary, `ic_unavailable`, `stale_update` and metrics |
| PATCH | `/api/v1/incidents/{id}` | IC, ADMIN | `{title?, description?, version}` |
| PATCH | `/api/v1/incidents/{id}/status` | IC, ADMIN | `{status, version, override_open_mitigations?: bool, reason?}` |
| PATCH | `/api/v1/incidents/{id}/severity` | IC, ADMIN | `{severity, version}` |
| PUT | `/api/v1/incidents/{id}/services` | IC, ADMIN | `{service_ids[], version}` |
| POST | `/api/v1/incidents/{id}/acknowledge` | participant with RESPONDER/ADMIN role | Sets `acknowledged_at` if it isn't set yet |

Viewers can read incidents. Internal-only data such as internal updates is filtered out by the other modules.

## 4. State Machine (FR-3.3)

```
INVESTIGATING ──▶ IDENTIFIED ──▶ MONITORING ──▶ RESOLVED
      ▲   ◀────────────┘  ◀───────────┘            │
      └──────────────── reopen ─────────────────────┘
```
- Forward steps can skip stages: INVESTIGATING → MONITORING and INVESTIGATING → RESOLVED are allowed.
- Backward steps among the open states are allowed (for example MONITORING → INVESTIGATING when a fix fails).
- RESOLVED → INVESTIGATING (**reopen**) is the only transition allowed out of RESOLVED.
- Setting the current status again returns 422 `NO_OP_TRANSITION`.

## 5. Business Rules
- **INC-R1:** Title is 1–200 characters after trimming. Description is at most 10,000 characters. At least one service is required, with no duplicate ids (duplicates are removed).
- **INC-R2:** All services must be attachable (exist and not archived), checked with `services.assert_attachable`.
- **INC-R3 (declare):**
  - initial status is INVESTIGATING;
  - the declarer becomes the active **IC** (participants service);
  - `declared_at = last_update_at = now`;
  - publishes `IncidentDeclared`.
- **INC-R4:** Only the active IC or an ADMIN can change status, severity, services or title (403 `NOT_INCIDENT_COMMANDER`).
- **INC-R5 (optimistic concurrency):** Every mutation must send the current `version`. A mismatch returns 409 `VERSION_CONFLICT` with the current incident in `details`. A successful mutation increments `version`.
- **INC-R6 (resolve):**
  - Sets `resolved_at = now`.
  - **Resolve guard (FR-6.4):** if there are open or in-progress MITIGATION action items, the request fails with 422 `OPEN_MITIGATIONS` (details list the items), **unless** `override_open_mitigations=true` and a non-empty `reason` (at most 500 characters) is sent. The override is recorded in the event payload.
  - When `acknowledged_at` is still null at resolve time, it is set to `resolved_at`.
- **INC-R7 (reopen):**
  - RESOLVED → INVESTIGATING clears `resolved_at`.
  - Publishes `IncidentReopened`.
  - The postmortems module subscribes and moves an existing postmortem back to DRAFT.
- **INC-R8:** Severity and services **cannot be changed while the incident is RESOLVED** (422 `INCIDENT_RESOLVED`). Setting the current severity again returns 422 `NO_OP`.
- **INC-R9 (acknowledge):**
  - The first acknowledgement sets `acknowledged_at`; repeating it changes nothing.
  - Changing status away from INVESTIGATING also sets `acknowledged_at` if it is still null.
- **INC-R10:**
  - `last_update_at` is updated by the status-updates module through the `StatusUpdatePosted` event.
  - `stale_update` is true when the incident is open, the severity is SEV1 or SEV2, and `now - last_update_at > STALE_UPDATE_MINUTES_SEV12`.
- **INC-R11 (metrics):**
  - `tta_seconds = acknowledged_at - declared_at`
  - `ttr_seconds = resolved_at - declared_at`
  - Both are null when the timestamp they depend on is missing.
- **INC-R12 (filters):**
  - `q` matches the title (case-insensitive substring) or an exact incident key (for example `INC-0042`).
  - `from` and `to` filter on `declared_at` (inclusive). `from > to` returns 422.

## 6. Events published
`IncidentDeclared`, `IncidentStatusChanged{from,to,override?,reason?}`, `IncidentResolved`, `IncidentReopened`, `IncidentSeverityChanged{from,to}`, `IncidentServicesChanged{added,removed}`, `IncidentUpdated{fields}`, `IncidentAcknowledged`.

All of these are public except `IncidentUpdated` description changes. Title changes are public.

## 7. Frontend
- "Declare Incident" button on the dashboard and the incidents list opens a modal (title, severity, services multi-select) and submits. That is 3 clicks (NFR-6).
- Incident list with filters.
- Incident detail page: header (key, title, severity and status pickers), services, participants, updates, action items, timeline.
- A 409 response shows "This incident was changed by someone else" and reloads.
