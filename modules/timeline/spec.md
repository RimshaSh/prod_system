# Module Spec: timeline (automatic audit log)

**Code:** `apps/api/app/modules/timeline/`, `apps/web/src/features/timeline/`
**Requirements:** FR-7.1 – FR-7.3, NFR-4

## 1. Purpose
An ordered, append-only record of everything that happened on an incident. Most of it is written automatically from domain events. The postmortem's timeline is built from it, and the realtime module uses it to replay missed events.

## 2. Data
`TimelineEntry(id, incident_id, seq, type, actor_id?, payload JSONB, is_public, is_deleted, deleted_by_id?, deleted_at?, created_at)`
- `UNIQUE(incident_id, seq)`. `seq` starts at 1 for each incident and has no gaps.
- `seq` is allocated by locking the incident row (`SELECT ... FOR UPDATE`) and taking `max(seq)+1`. Locking makes the numbering safe when two writes happen at once.

## 3. Entry types
| Type | Source event | Public |
|---|---|---|
| INCIDENT_DECLARED | IncidentDeclared | ✔ |
| STATUS_CHANGED | IncidentStatusChanged (includes override and reason when present) | ✔ |
| SEVERITY_CHANGED | IncidentSeverityChanged | ✔ |
| SERVICES_CHANGED | IncidentServicesChanged | ✔ |
| INCIDENT_EDITED | IncidentUpdated | ✔ for title, ✘ for description |
| INCIDENT_ACKNOWLEDGED | IncidentAcknowledged | ✔ |
| INCIDENT_REOPENED | IncidentReopened | ✔ |
| PARTICIPANT_JOINED / LEFT / ROLE_CHANGED | participants events | ✔ |
| COMMANDER_CHANGED | CommanderChanged | ✔ |
| STATUS_UPDATE_POSTED | StatusUpdatePosted (payload carries the message) | Same as the update's visibility |
| ACTION_ITEM_CREATED / UPDATED / STATUS_CHANGED / ASSIGNED | action-items events | ✘ |
| POSTMORTEM_STATUS_CHANGED | PostmortemStatusChanged | ✔ only when PUBLISHED |
| NOTE | manual note | ✘ |
| NOTE_DELETED | manual note soft-deleted | ✘ |

## 4. API

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/v1/incidents/{id}/timeline?after_seq=&limit=` | any authenticated user | Ascending by seq. **Viewers get public entries only.** `limit` defaults to 200 and is at most 500. |
| POST | `/api/v1/incidents/{id}/timeline/notes` | active participant, or ADMIN | `{message}` (1–2,000 characters) |
| DELETE | `/api/v1/incidents/{id}/timeline/notes/{entry_id}` | the note's author | Soft delete |

## 5. Business Rules
- **TL-R1:** Every event in §3 is written by an **IN_TX** subscriber, inside the same transaction as the change it records. If the timeline write fails, the whole change rolls back.
- **TL-R2:** Entries are never updated. The only exception is soft-deleting a NOTE, which sets `is_deleted`, `deleted_by_id` and `deleted_at`.
- **TL-R3:** Only the **author** can delete their note. Not even an admin can delete someone else's note, which keeps the audit trail intact.
  - Deleting writes a NOTE_DELETED entry with `{deleted_seq}`.
  - A deleted note's message is hidden in API output and replaced by `"[deleted]"`.
  - Deleting a note that's already deleted returns 404.
  - Deleting an entry that isn't a note returns 422 `NOT_A_NOTE`.
- **TL-R4:** Notes can be added to resolved incidents.
- **TL-R5:** `after_seq` returns entries where `seq > after_seq`. It is used to replay missed events after a reconnect (requirement.md edge case).
- **TL-R6:** Once committed, every entry is passed to the realtime module, which broadcasts it as an AFTER_COMMIT step.
- **TL-R7:** Notes are stored as plain text and escaped when rendered.

## 6. Service interface
- `record(session, incident_id, type, actor_id, payload, is_public) -> TimelineEntry`
- `list_for_postmortem(session, incident_id) -> list[TimelineEntry]`, which returns the entries without deleted notes.

## 7. Frontend
A vertical timeline with an icon for each entry type, relative and absolute times, and the actor. Includes a quick "Add note" input. New entries arrive live over the WebSocket.
