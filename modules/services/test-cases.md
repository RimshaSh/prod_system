# Test Cases: services

| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| SVC-TC-01 | Health with no incidents | `compute_health([])` | OPERATIONAL | Unit |
| SVC-TC-02 | Health with SEV3 | `[SEV3]` | DEGRADED | Unit |
| SVC-TC-03 | Health with SEV4 | `[SEV4]` | DEGRADED | Unit |
| SVC-TC-04 | Health with SEV2 | `[SEV2]` | PARTIAL_OUTAGE | Unit |
| SVC-TC-05 | Health worst-of | `[SEV3, SEV1, SEV2]` | MAJOR_OUTAGE | Unit (edge) |
| SVC-TC-06 | Resolved incidents ignored | Service has 1 RESOLVED SEV1 incident | GET service health = OPERATIONAL | Integration (edge) |
| SVC-TC-07 | Health updates with severity | Open SEV3 incident; severity raised to SEV1 | Health = MAJOR_OUTAGE | Integration |
| SVC-TC-08 | Create service | Admin, valid body | 201; health = OPERATIONAL | Integration |
| SVC-TC-09 | Non-admin create | Responder | 403 | Integration |
| SVC-TC-10 | Duplicate name (case-insensitive) | `"API"` exists; create `" api "` | 409 `SERVICE_NAME_TAKEN` | Integration (edge) |
| SVC-TC-11 | Name reuse after archive | Archive `"API"`; create a new `"API"` | 201 | Integration (edge) |
| SVC-TC-12 | Unarchive clash | Above, then unarchive the old `"API"` | 409 | Integration (edge) |
| SVC-TC-13 | Invalid tier | `tier=4`, `tier=0` | 422 | Integration |
| SVC-TC-14 | Blank or too-long name | `""`, 101 characters | 422 | Integration (edge) |
| SVC-TC-15 | Unknown team | `team_id=9999` | 422 | Integration |
| SVC-TC-16 | Archive with open incidents | Service is in an open incident | 422 `SERVICE_HAS_OPEN_INCIDENTS` | Integration (edge) |
| SVC-TC-17 | Archive success | No open incidents | 200; hidden from the default list; shown with `include_archived=true` | Integration |
| SVC-TC-18 | assert_attachable rejects archived | ids include an archived service | Raises 422 `SERVICE_ARCHIVED` | Unit |
| SVC-TC-19 | assert_attachable rejects unknown | ids include 9999 | Raises 422 `SERVICE_NOT_FOUND` | Unit (edge) |
| SVC-TC-20 | List computes health efficiently | 50 services | One aggregate query, with no extra query per service (query count asserted) | Integration (perf) |
| SVC-TC-21 | Service detail lists open incidents | 2 open incidents, 1 resolved | `open_incidents` has 2 entries | Integration |
