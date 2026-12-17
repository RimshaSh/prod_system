# Module Spec: action-items

**Code:** `apps/api/app/modules/action_items/`, `apps/web/src/features/action-items/`
**Requirements:** FR-6.1 – FR-6.4

## 1. Purpose
Track who is doing what during the incident (mitigation) and afterwards (follow-up).

## 2. Data
`ActionItem(id, incident_id, title, description?, assignee_id?, due_date?, type[MITIGATION|FOLLOW_UP], status[OPEN|IN_PROGRESS|DONE|CANCELLED], created_by_id, created_at, updated_at, completed_at?)`

## 3. API

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/v1/incidents/{id}/action-items?type=&status=` | any authenticated user | List an incident's action items |
| POST | `/api/v1/incidents/{id}/action-items` | active participant, or ADMIN | `{title, description?, assignee_id?, due_date?, type}` |
| PATCH | `/api/v1/action-items/{item_id}` | creator, assignee, IC or ADMIN | `{title?, description?, assignee_id?, due_date?, type?}` |
| PATCH | `/api/v1/action-items/{item_id}/status` | assignee, IC or ADMIN (or creator when there's no assignee) | `{status}` |
| GET | `/api/v1/me/action-items?status=open` | any authenticated user | "My Actions": items assigned to me across incidents, open (OPEN or IN_PROGRESS) by default, ordered by due date (nulls last), then by incident severity |

## 4. Service interface
`count_open_mitigations(session, incident_id) -> list[ActionItemSummary]`, used by the incidents resolve guard. "Open" means OPEN or IN_PROGRESS.

## 5. State Machine
| From \ To | OPEN | IN_PROGRESS | DONE | CANCELLED |
|---|---|---|---|---|
| OPEN | — | ✔ | ✔ | ✔ |
| IN_PROGRESS | ✔ | — | ✔ | ✔ |
| DONE | ✔ (reopen) | ✘ | — | ✘ |
| CANCELLED | ✔ (restore) | ✘ | ✘ | — |

- Allowed transitions:
  - OPEN → IN_PROGRESS, DONE, CANCELLED
  - IN_PROGRESS → OPEN, DONE, CANCELLED
  - DONE → OPEN
  - CANCELLED → OPEN
- Not allowed: DONE → CANCELLED and CANCELLED → DONE, which must go through OPEN (422 `INVALID_TRANSITION`). Setting the current status again returns 422 `NO_OP_TRANSITION`.
- Moving to DONE sets `completed_at`. Moving out of DONE clears it.

## 6. Business Rules
- **ACT-R1:** Title is 1–200 characters after trimming. Description is at most 5,000 characters.
- **ACT-R2:** If set, the assignee must be an existing, **active** user with the RESPONDER or ADMIN role (422 `USER_NOT_ELIGIBLE`).
- **ACT-R3:** Assigning someone who isn't a participant automatically adds them as a RESPONDER (`participants.ensure_participant`), in the same transaction (edge case from requirement.md).
- **ACT-R4:** `due_date` cannot be in the past **when it's set or changed** (422 `DUE_DATE_IN_PAST`). Items that become overdue later are fine; the UI flags them as overdue.
- **ACT-R5:** New MITIGATION items cannot be created on a RESOLVED incident (422 `INCIDENT_RESOLVED`). FOLLOW_UP items can be created at any time.
- **ACT-R6:** Changing type from FOLLOW_UP to MITIGATION on a RESOLVED incident is likewise rejected.
- **ACT-R7:** Action items are never hard-deleted. CANCELLED is the way to remove one.
- **ACT-R8:** A deactivated assignee is shown as inactive (USR-R5) and the item can be reassigned.

## 7. Events published
`ActionItemCreated`, `ActionItemUpdated{changes}`, `ActionItemStatusChanged{from,to}`, `ActionItemAssigned{from,to}`. These are internal (`public=false`).

## 8. Frontend
- An action items panel on the incident page, with Mitigation and Follow-up tabs and quick status chips.
- A "My Actions" page plus a widget on the dashboard.
- Overdue items are highlighted in red.
