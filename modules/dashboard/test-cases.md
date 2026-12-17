# Test Cases: dashboard

| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| DSH-TC-01 | Empty system | No data | `active_incidents=[]`; all `by_severity` 0; mtta and mttr null | Integration (edge) |
| DSH-TC-02 | Active incidents exclude resolved | 2 open and 1 resolved | 2 items | Integration |
| DSH-TC-03 | Sort by severity then age | SEV2 (older), SEV1 (newer), SEV1 (older) | SEV1-older, SEV1-newer, SEV2 | Integration |
| DSH-TC-04 | Flags shown | Stale SEV1 with a deactivated IC | `stale_update=true`, `ic_unavailable=true` | Integration (edge) |
| DSH-TC-05 | Service health sorted worst first | Services with MAJOR, OPERATIONAL, DEGRADED | MAJOR, DEGRADED, OPERATIONAL | Integration |
| DSH-TC-06 | Archived services excluded | 1 archived | Not listed | Integration (edge) |
| DSH-TC-07 | My action items capped | 15 open items assigned to me | 10 returned | Integration (edge) |
| DSH-TC-08 | Viewer's action items empty | Viewer | `[]` | Integration |
| DSH-TC-09 | MTTA calculation | Acknowledged after 60 s and 180 s; 1 never acknowledged | `mtta_seconds=120` | Unit |
| DSH-TC-10 | MTTR calculation | Resolved after 1 h and 3 h; 1 open | `mttr_seconds=7200` | Unit |
| DSH-TC-11 | Reopened incident excluded from MTTR | Resolved, then reopened (open now) | Not counted | Integration (edge) |
| DSH-TC-12 | Window boundary | Incident declared 31 days ago, `days=30` | Excluded | Integration (edge) |
| DSH-TC-13 | days validation | `days=0`, `days=366` | 422 | Integration (edge) |
| DSH-TC-14 | by_severity has all keys | Only SEV2 incidents | `{SEV1:0, SEV2:n, SEV3:0, SEV4:0}` | Integration |
| DSH-TC-15 | Constant query count | 100 incidents | Query count ≤ fixed bound (asserted) | Integration (perf) |
| DSH-TC-16 | Unauthenticated | No token | 401 | Integration |
| DSH-TC-17 | Duration format | 3,900 s and null | `"1h 05m"` and `"—"` | Frontend |
| DSH-TC-18 | Declare button is reachable | Dashboard renders | Button visible; the modal opens in 1 click | Frontend |
