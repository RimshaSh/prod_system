# Test Cases: participants

| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| PAR-TC-01 | Declarer is IC | Declare an incident | 1 active participant with role IC | Integration |
| PAR-TC-02 | Join | Responder B joins | 200; B is RESPONDER; `ParticipantJoined` on the timeline | Integration |
| PAR-TC-03 | Join twice is idempotent | B joins twice | 200; still 1 active row; only 1 timeline entry | Integration (edge) |
| PAR-TC-04 | Viewer cannot join | Viewer joins | 403 | Integration |
| PAR-TC-05 | Leave | B leaves | 200; `left_at` set; not in the active list; shown with `include_left` | Integration |
| PAR-TC-06 | IC cannot leave | IC leaves | 422 `IC_MUST_HAND_OVER` | Integration (edge) |
| PAR-TC-07 | Leave when not a participant | C leaves | 404 `NOT_A_PARTICIPANT` | Integration (edge) |
| PAR-TC-08 | Rejoin after leave | B leaves, then joins | New active row; 2 rows in history | Integration (edge) |
| PAR-TC-09 | IC handover to a participant | IC A hands over to B | B is IC; A is RESPONDER and still active; `CommanderChanged` | Integration |
| PAR-TC-10 | IC handover to a non-participant | A hands over to C, who isn't involved | C is added as IC; A is RESPONDER | Integration (edge) |
| PAR-TC-11 | Handover to self | A hands over to A | 422 `NO_OP` | Integration (edge) |
| PAR-TC-12 | Handover to a viewer | Target has the VIEWER role | 422 `USER_NOT_ELIGIBLE` | Integration (edge) |
| PAR-TC-13 | Handover to an inactive user | Target is deactivated | 422 `USER_NOT_ELIGIBLE` | Integration (edge) |
| PAR-TC-14 | Non-IC attempts handover | Responder B calls `/commander` | 403 | Integration |
| PAR-TC-15 | Admin handover with the IC deactivated | The IC is deactivated; admin hands over to B | 200; `ic_unavailable=false` afterwards | Integration (edge) |
| PAR-TC-16 | Exactly one IC is enforced by the DB | Insert a second active IC row directly | IntegrityError | Unit (edge) |
| PAR-TC-17 | Concurrent handovers | Two handover requests at the same time (A→B, A→C) | Exactly one IC afterwards; the other request gets 409 or 422 and no partial state is left | Integration (edge) |
| PAR-TC-18 | Set COMMS_LEAD | IC sets B to COMMS_LEAD | 200; `ParticipantRoleChanged` | Integration |
| PAR-TC-19 | PATCH role to IC refused | `{role:"IC"}` | 422 `USE_COMMANDER_ENDPOINT` | Integration (edge) |
| PAR-TC-20 | PATCH the IC's own role refused | Try to change the IC to RESPONDER | 422 `USE_COMMANDER_ENDPOINT` | Integration (edge) |
| PAR-TC-21 | Several comms leads | B and C are both COMMS_LEAD | Both 200 | Integration |
| PAR-TC-22 | IC adds a user | IC adds D as RESPONDER | 200 | Integration |
| PAR-TC-23 | Remove a participant | IC removes B | `left_at` set; `ParticipantLeft` | Integration |
| PAR-TC-24 | Remove the IC refused | IC removes themself through DELETE | 422 `IC_MUST_HAND_OVER` | Integration (edge) |
| PAR-TC-25 | ensure_participant idempotent | Called for an active user | No new row | Unit |
| PAR-TC-26 | Join a resolved incident | Incident RESOLVED; B joins | 200 | Integration (edge) |
| PAR-TC-27 | Unknown incident | Join 9999 | 404 | Integration |
