# Test Cases: action-items

| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| ACT-TC-01 | Create mitigation | Participant; `{title:"Roll back", type:MITIGATION}` | 201; status OPEN | Integration |
| ACT-TC-02 | Non-participant responder cannot create | Responder who isn't involved | 403 | Integration |
| ACT-TC-03 | Viewer cannot create | Viewer | 403 | Integration |
| ACT-TC-04 | Assign to a non-participant | Assignee C isn't involved | 201; C is now an active RESPONDER participant | Integration (edge) |
| ACT-TC-05 | Assign to a viewer | Assignee has the VIEWER role | 422 `USER_NOT_ELIGIBLE` | Integration (edge) |
| ACT-TC-06 | Assign to an inactive user | Assignee is deactivated | 422 `USER_NOT_ELIGIBLE` | Integration (edge) |
| ACT-TC-07 | Unknown assignee | `assignee_id=9999` | 422 | Integration (edge) |
| ACT-TC-08 | Due date in the past | Yesterday | 422 `DUE_DATE_IN_PAST` | Integration (edge) |
| ACT-TC-09 | Due date today | Today | 201 | Integration (edge) |
| ACT-TC-10 | Title limits | `""`, 201 characters | 422 | Integration (edge) |
| ACT-TC-11 | Mitigation on a resolved incident | RESOLVED; type MITIGATION | 422 `INCIDENT_RESOLVED` | Integration (edge) |
| ACT-TC-12 | Follow-up on a resolved incident | RESOLVED; FOLLOW_UP | 201 | Integration |
| ACT-TC-13 | Change follow-up to mitigation on a resolved incident | — | 422 | Integration (edge) |
| ACT-TC-14 | OPEN → IN_PROGRESS by the assignee | — | 200 | Integration |
| ACT-TC-15 | → DONE sets completed_at | — | `completed_at` set | Integration |
| ACT-TC-16 | DONE → OPEN clears completed_at | — | `completed_at` null | Integration (edge) |
| ACT-TC-17 | DONE → CANCELLED illegal | — | 422 `INVALID_TRANSITION` | Unit (edge) |
| ACT-TC-18 | CANCELLED → DONE illegal | — | 422 | Unit (edge) |
| ACT-TC-19 | Same status | OPEN → OPEN | 422 `NO_OP_TRANSITION` | Unit (edge) |
| ACT-TC-20 | Status changed by a random responder | Not the assignee, IC, admin or creator | 403 | Integration |
| ACT-TC-21 | Creator changes status when unassigned | No assignee; the creator changes status | 200 | Integration (edge) |
| ACT-TC-22 | IC changes any item's status | — | 200 | Integration |
| ACT-TC-23 | Reassign | IC reassigns B → C | 200; `ActionItemAssigned{from:B,to:C}`; C becomes a participant | Integration |
| ACT-TC-24 | Unassign | `assignee_id=null` | 200 | Integration (edge) |
| ACT-TC-25 | count_open_mitigations | 1 OPEN, 1 IN_PROGRESS, 1 DONE mitigation and 1 OPEN follow-up | Returns 2 | Unit |
| ACT-TC-26 | My Actions across incidents | User has items in 2 incidents (1 DONE) | Only the open items, sorted by due date with nulls last | Integration |
| ACT-TC-27 | My Actions includes resolved incidents | Open follow-up on a resolved incident | Included | Integration (edge) |
| ACT-TC-28 | No delete endpoint | DELETE `/action-items/1` | 405 | Integration |
| ACT-TC-29 | Filter by type | `type=FOLLOW_UP` | Only follow-ups | Integration |
| ACT-TC-30 | Timeline entries | Create, then change status | 2 entries, both internal (`public=false`) | Integration |
| ACT-TC-31 | Overdue display | `due_date` passed, status OPEN | Shown in red as "Overdue" | Frontend |
