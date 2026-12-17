# Test Cases: core

| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| CORE-TC-01 | Config fails without JWT_SECRET | Env has no `JWT_SECRET` | Settings raises at startup | Unit |
| CORE-TC-02 | Config rejects short JWT_SECRET | `JWT_SECRET="short"` | Settings raises a validation error | Unit (edge) |
| CORE-TC-03 | Password hash round-trip | Hash `"S3cret!pass"`, then verify | `verify` is True; the hash ≠ plaintext | Unit |
| CORE-TC-04 | Wrong password fails verify | Verify `"wrong"` against the hash | False | Unit |
| CORE-TC-05 | Access token round-trip | Create a token for user 5 (role RESPONDER), then decode | `sub=5`, `role=RESPONDER` | Unit |
| CORE-TC-06 | Expired token rejected | Token with `exp` in the past | Decode raises `Unauthorized` | Unit (edge) |
| CORE-TC-07 | Tampered token rejected | Change one character of the signature | `Unauthorized` | Unit (edge) |
| CORE-TC-08 | Missing Authorization header | Call a protected endpoint without a header | 401 `UNAUTHORIZED` | Integration |
| CORE-TC-09 | Inactive user token rejected | Valid token, but the user has since been deactivated | 401 | Integration (edge) |
| CORE-TC-10 | require_role forbids | Viewer calls an admin-only endpoint | 403 `FORBIDDEN` | Integration |
| CORE-TC-11 | IN_TX handler runs in the transaction | Publish an event; the handler writes a row; commit | Row persisted | Unit |
| CORE-TC-12 | IN_TX handler failure aborts | The handler raises | Whole transaction rolled back; the main write is not persisted | Unit (edge) |
| CORE-TC-13 | AFTER_COMMIT runs only after commit | Publish, then commit | Handler called once, after commit | Unit |
| CORE-TC-14 | AFTER_COMMIT discarded on rollback | Publish, then raise in the request | Handler never called | Unit (edge) |
| CORE-TC-15 | AFTER_COMMIT failure is isolated | The after-commit handler raises | Request still returns 2xx; error logged | Unit (edge) |
| CORE-TC-16 | Uniform validation error shape | POST with an invalid body | 422 `{"error":{"code":"VALIDATION_ERROR","details":[...]}}` | Integration |
| CORE-TC-17 | Unhandled error hides internals | The endpoint raises `RuntimeError` | 500 `INTERNAL_ERROR`; no traceback in the body | Integration (edge) |
| CORE-TC-18 | Pagination bounds | `page_size=0`, `page_size=101`, `page=0` | 422 for each | Integration (edge) |
| CORE-TC-19 | Pagination defaults | No params | `page=1`, `page_size=20` | Unit |
