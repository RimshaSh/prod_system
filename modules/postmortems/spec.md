# Module Spec: postmortems (document what happened)

**Code:** `apps/api/app/modules/postmortems/`, `apps/web/src/features/postmortems/`
**Requirements:** FR-8.1 – FR-8.4

## 1. Purpose
Turn a resolved incident into a reviewed, published learning document, with the timeline and action items pulled in automatically.

## 2. Data
`Postmortem(id, incident_id UNIQUE, status[DRAFT|IN_REVIEW|PUBLISHED], summary, impact, root_cause, went_well, went_wrong, author_id, published_at?, created_at, updated_at, version)`

- Each text field is at most 20,000 characters, written in Markdown.
- The **Timeline** and **Action items** sections are not stored. They are read live from the timeline module (`list_for_postmortem`) and from the incident's FOLLOW_UP action items, so they never go stale.

## 3. API

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/v1/incidents/{id}/postmortem` | participant (current or past), or ADMIN | Create a pre-filled DRAFT |
| GET | `/api/v1/incidents/{id}/postmortem` | any authenticated user | Viewers see it only when PUBLISHED, otherwise they get 404 |
| GET | `/api/v1/postmortems?status=&page=` | any authenticated user | List (Viewers see only PUBLISHED ones) |
| PATCH | `/api/v1/postmortems/{pm_id}` | author, IC or ADMIN | Edit fields + `version` |
| POST | `/api/v1/postmortems/{pm_id}/submit` | author, IC or ADMIN | DRAFT → IN_REVIEW |
| POST | `/api/v1/postmortems/{pm_id}/publish` | IC or ADMIN | IN_REVIEW → PUBLISHED |
| POST | `/api/v1/postmortems/{pm_id}/return-to-draft` | IC or ADMIN | IN_REVIEW → DRAFT |
| GET | `/api/v1/postmortems/{pm_id}/export.md` | same visibility as GET | `text/markdown` download |

## 4. Business Rules
- **PM-R1:** A postmortem can be created only when the incident is **RESOLVED** (422 `INCIDENT_NOT_RESOLVED`). There is at most one postmortem per incident (409 `POSTMORTEM_EXISTS`).
- **PM-R2 (pre-fill):**
  - `summary`: incident title and description.
  - `impact`: affected services, severity, and the impact window (`declared_at` → `resolved_at`) with its duration.
  - The other fields start empty.
- **PM-R3:** Editing is allowed in DRAFT and IN_REVIEW. A PUBLISHED postmortem is **read-only** (422 `POSTMORTEM_PUBLISHED`), unless the incident is reopened (PM-R6).
- **PM-R4:** Submitting requires `summary`, `impact` and `root_cause` to be non-blank (422 `INCOMPLETE_POSTMORTEM`, with details listing the missing fields).
- **PM-R5:**
  - Transitions: DRAFT → IN_REVIEW → PUBLISHED, and IN_REVIEW → DRAFT. Anything else returns 422 `INVALID_TRANSITION`.
  - Publishing sets `published_at`.
- **PM-R6 (reopen):** subscribes to `IncidentReopened`. If a postmortem exists, it goes back to **DRAFT**: `published_at` is cleared, the content is kept, and `PostmortemStatusChanged{reason:"incident_reopened"}` is published.
- **PM-R7:** Edits use optimistic concurrency through `version` (409 `VERSION_CONFLICT`).
- **PM-R8 (export):** Markdown layout:
  - `# Postmortem: INC-0042 <title>`
  - a metadata table: severity, status, services, declared, resolved, duration, IC, author
  - then the sections in this order: Summary, Impact, Root Cause, Timeline (one line per entry: `- HH:MM UTC: <description>`), What went well, What went wrong, Action items (`- [ ]` or `- [x]` + title + assignee + status)

  The filename is `INC-0042-postmortem.md`.
- **PM-R9:** Markdown is rendered in the UI with sanitization (DOMPurify). Raw HTML is stripped.

## 5. Events published
`PostmortemCreated` (internal), `PostmortemStatusChanged{from,to,reason?}`, which is public when `to == PUBLISHED`.

## 6. Frontend
- A "Write postmortem" button on resolved incidents.
- An editor with section textareas and a Markdown preview.
- The read-only timeline and action items are shown alongside.
- Status chip and Submit / Publish / Return-to-draft buttons.
- An "Export .md" button.
- A Postmortems list page.
