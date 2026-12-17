# Test Cases: auth

| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| AUTH-TC-01 | Register success | Valid email, name, password | 201; role RESPONDER; no password field in the response | Integration |
| AUTH-TC-02 | First user becomes ADMIN | Empty DB; register | role = ADMIN | Integration (edge) |
| AUTH-TC-03 | Duplicate email rejected | Register `a@x.com`, then `A@X.com ` | Second call 409 `EMAIL_TAKEN` | Integration (edge) |
| AUTH-TC-04 | Weak password rejected | `"short1"`, `"allletters"`, `"12345678"` | 422 for each | Integration |
| AUTH-TC-05 | Password too long | 129 characters | 422 | Integration (edge) |
| AUTH-TC-06 | Invalid email format | `"not-an-email"` | 422 | Integration |
| AUTH-TC-07 | Blank name | `"   "` | 422 | Integration (edge) |
| AUTH-TC-08 | Login success | Correct credentials | 200; access_token; `refresh_token` cookie is HttpOnly | Integration |
| AUTH-TC-09 | Login wrong password | Existing email, wrong password | 401 `INVALID_CREDENTIALS` | Integration |
| AUTH-TC-10 | Login unknown email | Email that doesn't exist | 401 `INVALID_CREDENTIALS` (same body as TC-09) | Integration (edge) |
| AUTH-TC-11 | Login email case-insensitive | Registered `a@x.com`; log in with `A@X.COM` | 200 | Integration (edge) |
| AUTH-TC-12 | Deactivated user login | The user is inactive | 401 `ACCOUNT_DISABLED` | Integration |
| AUTH-TC-13 | Refresh rotates the token | Call refresh with a valid cookie | 200; new access token; the cookie value changes; the old token is revoked in the DB | Integration |
| AUTH-TC-14 | Refresh reuse detection | Refresh with cookie A (gets B), then reuse A | 401; B is also revoked | Integration (edge) |
| AUTH-TC-15 | Refresh expired token | Token whose `expires_at` has passed | 401 | Integration (edge) |
| AUTH-TC-16 | Refresh with no cookie | — | 401 | Integration |
| AUTH-TC-17 | Refresh for a deactivated user | Valid cookie, user deactivated | 401 | Integration (edge) |
| AUTH-TC-18 | Logout revokes | Log out, then refresh with the same cookie | Logout 204; refresh 401 | Integration |
| AUTH-TC-19 | /me returns the current user | Bearer token | 200 with the user's email and role | Integration |
| AUTH-TC-20 | Login rate limit | 11 failed logins within 1 minute from the same IP | 11th returns 429 | Integration (edge) |
| AUTH-TC-21 | Frontend silent refresh | API returns 401 once; refresh succeeds | Original request retried once and succeeds | Frontend |
| AUTH-TC-22 | Frontend failed refresh | Refresh returns 401 | Redirect to /login | Frontend |
