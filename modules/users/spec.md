# Module Spec: users

**Code:** `apps/api/app/modules/users/`, `apps/web/src/features/users/`
**Requirements:** FR-1.3, FR-1.4

## 1. Purpose
Manage users and teams: list and search, change platform role, deactivate and reactivate.

## 2. Data
- `User(id, email UNIQUE, name, password_hash, role[ADMIN|RESPONDER|VIEWER], is_active, created_at)`
- `Team(id, name UNIQUE, created_at)`

## 3. API

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/v1/users?q=&role=&is_active=&page=` | any authenticated user | List and search users by name or email (used by assignee pickers) |
| GET | `/api/v1/users/{id}` | any authenticated user | Get one user |
| PATCH | `/api/v1/users/{id}/role` | ADMIN | `{role}` |
| POST | `/api/v1/users/{id}/deactivate` | ADMIN | Deactivate the user |
| POST | `/api/v1/users/{id}/activate` | ADMIN | Reactivate the user |
| GET | `/api/v1/teams` | any authenticated user | List teams |
| POST | `/api/v1/teams` | ADMIN | `{name}` |

## 4. Business Rules
- **USR-R1:** An admin cannot demote or deactivate **themself** (422 `CANNOT_MODIFY_SELF`). This prevents an accidental lockout.
- **USR-R2:** The **last active admin** cannot be demoted or deactivated (422 `LAST_ADMIN`).
- **USR-R3:** Deactivating a user revokes all their refresh tokens. Their access tokens are rejected on the next request (see core's `get_current_user`).
- **USR-R4:** If a deactivated user is the active IC of any open incident, the user is still deactivated. Those incidents are then flagged `ic_unavailable=true` in the incidents and dashboard responses, and an Admin must reassign the IC.
- **USR-R5:** Deactivating a user doesn't unassign their action items. The items show the assignee as "(inactive)".
- **USR-R6:** Team names are 1–100 characters and unique (case-insensitive).
- **USR-R7:** Activating or deactivating a user who is already in that state does nothing and returns 200 (idempotent).

## 5. Output
`UserOut {id, email, name, role, is_active, created_at}`. The password hash is never returned.

## 6. Frontend
Admin → Users page: a table with search, a role dropdown and an active toggle.
