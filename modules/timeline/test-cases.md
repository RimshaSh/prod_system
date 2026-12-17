# Test Cases: timeline

| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| TL-TC-01 | Declare creates seq 1 | Declare | 1 entry INCIDENT_DECLARED, seq 1 | Integration |
| TL-TC-02 | Gapless seq | Declare, change status, post an update, add a note | seq 1, 2, 3, 4 | Integration |
| TL-TC-03 | seq per incident | Two incidents | Each starts at 1 | Integration (edge) |
| TL-TC-04 | Concurrent writes get unique seq | 10 parallel notes on the same incident | seq 2..11, unique, no gaps | Integration (edge) |
| TL-TC-05 | Atomic with the change | Timeline insert forced to fail during a status change | Status unchanged (rolled back) | Integration (edge) |
| TL-TC-06 | Status change payload | IDENTIFIED → MONITORING | payload `{from:"IDENTIFIED", to:"MONITORING"}` | Integration |
| TL-TC-07 | Override recorded | Resolve with override | payload has `override:true` and `reason` | Integration |
| TL-TC-08 | Viewer sees public only | Mixed entries | No NOTE, ACTION_ITEM_* or internal STATUS_UPDATE_POSTED entries | Integration |
| TL-TC-09 | Responder sees all | Same | All entries | Integration |
| TL-TC-10 | after_seq | 5 entries; `after_seq=3` | seq 4 and 5 | Integration |
| TL-TC-11 | after_seq beyond the end | `after_seq=99` | Empty list | Integration (edge) |
| TL-TC-12 | limit bounds | `limit=0`, `limit=501` | 422 | Integration (edge) |
| TL-TC-13 | Add note | Participant; `{message:"Rolled back v1.2.3"}` | 201; type NOTE; `is_public=false` | Integration |
| TL-TC-14 | Note by a non-participant responder | — | 403 | Integration |
| TL-TC-15 | Note limits | `""`, 2,001 characters | 422 | Integration (edge) |
| TL-TC-16 | Author deletes a note | — | 204; the note shows `"[deleted]"`; a NOTE_DELETED entry is added | Integration |
| TL-TC-17 | Another user deletes the note | Admin, not the author | 403 | Integration (edge) |
| TL-TC-18 | Delete a non-note entry | STATUS_CHANGED entry | 422 `NOT_A_NOTE` | Integration (edge) |
| TL-TC-19 | Delete twice | — | Second call 404 | Integration (edge) |
| TL-TC-20 | No update endpoint | PUT/PATCH an entry | 405 | Integration |
| TL-TC-21 | Postmortem export excludes deleted notes | 1 deleted note | `list_for_postmortem` doesn't include it | Unit |
| TL-TC-22 | Note on a resolved incident | — | 201 | Integration (edge) |
| TL-TC-23 | Public flag of an update entry | PUBLIC update posted | `is_public=true` | Integration |
| TL-TC-24 | Description edit is internal | Edit the description | INCIDENT_EDITED `is_public=false` | Integration (edge) |
