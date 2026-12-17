# Test Cases: users

| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| USR-TC-01 | List users | 3 users; any authenticated user | 200; 3 items; no `password_hash` | Integration |
| USR-TC-02 | Search by name or email | `q=ali` | Only matching users (case-insensitive) | Integration |
| USR-TC-03 | Filter inactive | `is_active=false` | Only inactive users | Integration |
| USR-TC-04 | Get unknown user | id 9999 | 404 | Integration |
| USR-TC-05 | Admin changes role | Admin sets user B to VIEWER | 200; B.role = VIEWER | Integration |
| USR-TC-06 | Non-admin changes role | Responder calls PATCH role | 403 | Integration |
| USR-TC-07 | Invalid role value | `{role:"GOD"}` | 422 | Integration |
| USR-TC-08 | Admin demotes self | Admin A changes A's own role | 422 `CANNOT_MODIFY_SELF` | Integration (edge) |
| USR-TC-09 | Admin deactivates self | — | 422 `CANNOT_MODIFY_SELF` | Integration (edge) |
| USR-TC-10 | Last admin protection (service-level safeguard) | Exactly 1 active admin X; call `users_service.change_role(target=X, role=RESPONDER, actor=system)` directly | Raises `LAST_ADMIN`. The API can't reach this case because the self rule fires first; the check is a safety net. | Unit (edge) |
| USR-TC-11 | Deactivate revokes sessions | User B has a refresh token; deactivate B | B's refresh fails with 401; B's access token gets 401 | Integration |
| USR-TC-12 | Deactivate is idempotent | Deactivate twice | Both 200 | Integration (edge) |
| USR-TC-13 | Reactivate | Activate a deactivated user | 200; the user can log in | Integration |
| USR-TC-14 | Deactivated IC flags the incident | B is IC of an open incident; deactivate B | GET incident has `ic_unavailable=true` | Integration (edge) |
| USR-TC-15 | Create team | Admin creates `{name:"Payments"}` | 201 | Integration |
| USR-TC-16 | Duplicate team name | `"payments"` after `"Payments"` | 409 | Integration (edge) |
| USR-TC-17 | Pagination | 25 users, `page_size=10&page=3` | 5 items; `total=25` | Integration |
