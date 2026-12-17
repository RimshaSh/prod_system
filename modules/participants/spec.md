# Module Spec: participants (people coordination)

**Code:** `apps/api/app/modules/participants/`, `apps/web/src/features/participants/`
**Requirements:** FR-4.1 – FR-4.4

## 1. Purpose
Track who is working on an incident and in which role, and keep the "exactly one IC" rule true.

## 2. Data
`Participant(id, incident_id, user_id, role[IC|COMMS_LEAD|RESPONDER], joined_at, left_at?)`
- **Active participant** means `left_at IS NULL`.
- Partial unique index on `(incident_id, user_id)` WHERE `left_at IS NULL`: at most one active row per user per incident.
- Partial unique index on `(incident_id)` WHERE `role='IC' AND left_at IS NULL`: at most one active IC. The database enforces this.
- History rows are kept when someone leaves, so the timeline and postmortem can see who was involved.

## 3. API

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/v1/incidents/{id}/participants` | any authenticated user | Active participants (`?include_left=true` for history) |
| POST | `/api/v1/incidents/{id}/participants/join` | RESPONDER, ADMIN | The current user joins as RESPONDER |
| POST | `/api/v1/incidents/{id}/participants/leave` | active participant | The current user leaves |
| POST | `/api/v1/incidents/{id}/participants` | IC, ADMIN | Add another user: `{user_id, role}` |
| PATCH | `/api/v1/incidents/{id}/participants/{user_id}` | IC, ADMIN | Change role: `{role}` (COMMS_LEAD or RESPONDER) |
| POST | `/api/v1/incidents/{id}/commander` | IC, ADMIN | **IC handover**: `{user_id}` |
| DELETE | `/api/v1/incidents/{id}/participants/{user_id}` | IC, ADMIN | Remove a participant |

## 4. Service interface (used by other modules)
- `add_initial_commander(session, incident_id, user_id)`, called on declare.
- `get_active_ic(session, incident_id) -> Participant | None`
- `get_role(session, incident_id, user_id) -> Role | None`
- `ensure_participant(session, incident_id, user_id, role=RESPONDER)`: does nothing if the user is already active. Used by action-items when assigning someone who isn't involved yet.

## 5. Business Rules
- **PAR-R1:** There is always exactly one active IC on an incident. The **IC cannot leave or be removed** (422 `IC_MUST_HAND_OVER`). They must hand over first.
- **PAR-R2 (IC handover):** a single transaction does all of the following:
  - the old IC becomes RESPONDER, staying active;
  - the target becomes IC; if the target isn't a participant yet, they join;
  - publishes `CommanderChanged{from,to}`.

  Handing over to the current IC returns 422 `NO_OP`.
- **PAR-R3:** The handover target and any added user must exist, be **active**, and have the RESPONDER or ADMIN platform role. VIEWERs cannot take incident roles (422 `USER_NOT_ELIGIBLE`).
- **PAR-R4:** `PATCH role` cannot set or remove IC; that only happens through `/commander` (422 `USE_COMMANDER_ENDPOINT`). There can be several COMMS_LEADs.
- **PAR-R5:** Joining when already active returns 200 and changes nothing. Leaving when not a participant returns 404 `NOT_A_PARTICIPANT`.
- **PAR-R6:** Rejoining after leaving creates a new active row; the history is kept.
- **PAR-R7:** People can join or leave a RESOLVED incident; this is useful for postmortem work. IC handover is also allowed on resolved incidents.
- **PAR-R8 (deactivated IC):** if the active IC's user is inactive, `ic_unavailable=true` (see USR-R4). An ADMIN can then call `/commander` to hand over even though they aren't the IC.

## 6. Events published
`ParticipantJoined{user_id, role}`, `ParticipantLeft{user_id}`, `ParticipantRoleChanged{user_id, from, to}`, `CommanderChanged{from_user_id, to_user_id}`, all public.

## 7. Frontend
- A participants panel on the incident page, grouped by role, with avatars or initials.
- "Join" and "Leave" buttons.
- For the IC: "Hand over IC" with a user picker, and role dropdowns.
