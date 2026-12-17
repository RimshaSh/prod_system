# Module Spec: status-updates (communication)

**Code:** `apps/api/app/modules/status_updates/`, `apps/web/src/features/status-updates/`
**Requirements:** FR-5.1, FR-5.2, FR-5.4

## 1. Purpose
Structured communication: internal updates for responders and public updates for stakeholders, plus the "stale update" reminder.

## 2. Data
`StatusUpdate(id, incident_id, author_id, message, status_at_post, visibility[INTERNAL|PUBLIC], created_at)`

## 3. API

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/v1/incidents/{id}/updates?page=` | any authenticated user | Newest first. **Viewers get PUBLIC updates only.** |
| POST | `/api/v1/incidents/{id}/updates` | active IC or COMMS_LEAD, or ADMIN | `{message, visibility}` |

## 4. Business Rules
- **UPD-R1:** Only the active **IC**, an active **COMMS_LEAD**, or an **ADMIN** can post (403 `NOT_ALLOWED_TO_POST`).
- **UPD-R2:** The message is 1–5,000 characters after trimming. Visibility defaults to INTERNAL.
- **UPD-R3:** `status_at_post` is the incident's current status at the moment the update is posted.
- **UPD-R4:**
  - Posting publishes `StatusUpdatePosted{update_id, visibility}`.
  - An IN_TX subscriber in incidents sets `incident.last_update_at = created_at`. This does **not** bump `version`, so a post doesn't conflict with someone else's status change.
  - The event has `public = (visibility == PUBLIC)`.
- **UPD-R5:** Updates can be posted on RESOLVED incidents, for example a final "all clear" message.
- **UPD-R6:** Updates cannot be edited or deleted; they are part of the record. A correction is posted as a new update.
- **UPD-R7 (stale reminder, FR-5.4):** The banner is driven by the incident's `stale_update` flag (INC-R10). The frontend also re-checks it on a 60-second timer from `last_update_at`, so the banner appears without needing a server event.
- **UPD-R8:** The message is stored as plain text and the UI escapes it. Line breaks are kept.

## 5. Events published
`StatusUpdatePosted`. It is public only when visibility is PUBLIC; INTERNAL updates reach responders but not viewers.

## 6. Frontend
- An updates feed on the incident page, with an INTERNAL/PUBLIC badge on each update.
- A composer with a visibility toggle, shown only to users who are allowed to post.
- A yellow banner when the incident is stale: "No update in 30+ minutes. Post a status update."
