# Test Cases: status-updates

| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| UPD-TC-01 | IC posts an internal update | IC; `{message:"Investigating DB"}` | 201; visibility INTERNAL (default); `status_at_post` = current status | Integration |
| UPD-TC-02 | Comms lead posts a public update | COMMS_LEAD; PUBLIC | 201 | Integration |
| UPD-TC-03 | Plain responder cannot post | RESPONDER participant | 403 `NOT_ALLOWED_TO_POST` | Integration |
| UPD-TC-04 | Admin who isn't a participant can post | ADMIN | 201 | Integration |
| UPD-TC-05 | Former comms lead cannot post | B was COMMS_LEAD and left | 403 | Integration (edge) |
| UPD-TC-06 | Viewer sees public only | 2 INTERNAL + 1 PUBLIC; Viewer lists | 1 item | Integration |
| UPD-TC-07 | Responder sees all | Same data; Responder lists | 3 items | Integration |
| UPD-TC-08 | Empty message | `""`, `"   "` | 422 | Integration (edge) |
| UPD-TC-09 | Message too long | 5,001 characters | 422 | Integration (edge) |
| UPD-TC-10 | Exactly 5,000 characters | 5,000 characters | 201 | Integration (edge) |
| UPD-TC-11 | Invalid visibility | `"SECRET"` | 422 | Integration |
| UPD-TC-12 | Updates last_update_at | Post | `incident.last_update_at` = `update.created_at` | Integration |
| UPD-TC-13 | Does not bump the version | Incident v3; post an update | Still v3; a status change with v3 still succeeds | Integration (edge) |
| UPD-TC-14 | Clears the stale flag | SEV1; last update 40 minutes ago (stale); post | `stale_update=false` | Integration |
| UPD-TC-15 | Post on a resolved incident | RESOLVED | 201 | Integration (edge) |
| UPD-TC-16 | Timeline entry | Post | Timeline has `STATUS_UPDATE_POSTED` with visibility | Integration |
| UPD-TC-17 | Event publicity | Post INTERNAL | Event `public=false`; viewer WebSocket gets nothing | Integration (edge) |
| UPD-TC-18 | No edit or delete endpoints | PUT/DELETE `/updates/{id}` | 405 | Integration |
| UPD-TC-19 | Unknown incident | Post to 9999 | 404 | Integration |
| UPD-TC-20 | Newest first | 3 posts | Ordered by `created_at` desc | Integration |
| UPD-TC-21 | Stale banner rendering | Incident with `stale_update=true` | Banner visible to IC and comms lead | Frontend |
| UPD-TC-22 | Composer hidden for a responder | Logged in as a plain responder | No composer | Frontend |
