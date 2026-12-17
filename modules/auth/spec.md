# Module Spec: auth

**Code:** `apps/api/app/modules/auth/`, `apps/web/src/features/auth/`
**Requirements:** FR-1.1, FR-1.2, FR-1.4, NFR-3

## 1. Purpose
Registration, login, token refresh and logout.

## 2. Data
`RefreshToken(id, user_id FK, token_hash, expires_at, revoked_at?, created_at)`

## 3. API

| Method | Path | Auth | Body | Response |
|---|---|---|---|---|
| POST | `/api/v1/auth/register` | none | `{email, name, password}` | 201 `UserOut` |
| POST | `/api/v1/auth/login` | none | `{email, password}` | 200 `{access_token, token_type, user}` + sets the `refresh_token` cookie |
| POST | `/api/v1/auth/refresh` | refresh cookie | — | 200 `{access_token, ...}` + a rotated cookie |
| POST | `/api/v1/auth/logout` | refresh cookie | — | 204; token revoked, cookie cleared |
| GET | `/api/v1/auth/me` | bearer | — | 200 `UserOut` |

Cookie settings: `refresh_token`, `HttpOnly`, `SameSite=Lax`, `Secure` outside dev, path `/api/v1/auth`.

## 4. Business Rules
- **AUTH-R1:** Email is unique and case-insensitive. Emails are stored lowercase with surrounding whitespace removed.
- **AUTH-R2:** Passwords are 8–128 characters and must contain at least one letter and one digit.
- **AUTH-R3:** Name is 1–100 characters after trimming.
- **AUTH-R4:** Self-registered users get the `RESPONDER` role. The **first user ever registered** becomes `ADMIN`, so the system can be bootstrapped.
- **AUTH-R5:** Login with a wrong email or a wrong password returns the same 401 `INVALID_CREDENTIALS`, so the response doesn't reveal which emails exist.
- **AUTH-R6:** Deactivated users cannot log in (401 `ACCOUNT_DISABLED`) or refresh.
- **AUTH-R7:** Refresh tokens are random 256-bit values, stored as SHA-256 hashes and **rotated** on every refresh, which revokes the old one. If a token that was already revoked is used again, **all** of that user's refresh tokens are revoked (reuse detection).
- **AUTH-R8:** Login is rate-limited to 10 attempts per minute per IP (429).

## 5. Frontend
- Login and Register pages.
- `AuthContext` keeps the access token in memory and refreshes it silently when an API call returns 401, retrying once.
- Logout clears the session state.

## 6. Events
None (auth is not about incidents).
