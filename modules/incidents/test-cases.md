# Test Cases: incidents

## Declare
| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| INC-TC-01 | Declare success | Responder; title, SEV2, 1 service | 201; status INVESTIGATING; key `INC-0001`; declarer is IC; version 1 | Integration |
| INC-TC-02 | Viewer cannot declare | Viewer | 403 | Integration |
| INC-TC-03 | No services | `service_ids=[]` | 422 | Integration (edge) |
| INC-TC-04 | Archived service | `service_ids=[archived]` | 422 `SERVICE_ARCHIVED` | Integration (edge) |
| INC-TC-05 | Unknown service | `[9999]` | 422 `SERVICE_NOT_FOUND` | Integration (edge) |
| INC-TC-06 | Duplicate service ids | `[1,1]` | 201; 1 service linked | Integration (edge) |
| INC-TC-07 | Title limits | `""`, `"   "`, 201 characters | 422 | Integration (edge) |
| INC-TC-08 | Invalid severity | `"SEV5"` | 422 | Integration |
| INC-TC-09 | Declare writes timeline | Declare | The timeline has an `INCIDENT_DECLARED` entry with seq 1 | Integration |
| INC-TC-10 | Key formatting | numbers 42 and 12345 | `INC-0042`, `INC-12345` | Unit |

## Status transitions
| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| INC-TC-11 | Forward transition | INVESTIGATING → IDENTIFIED (IC) | 200; version 2; `acknowledged_at` set | Integration |
| INC-TC-12 | Skip forward | INVESTIGATING → MONITORING | 200 | Unit |
| INC-TC-13 | Backward among open | MONITORING → INVESTIGATING | 200 | Unit |
| INC-TC-14 | Same status | IDENTIFIED → IDENTIFIED | 422 `NO_OP_TRANSITION` | Unit (edge) |
| INC-TC-15 | Resolve sets resolved_at | → RESOLVED, no mitigations | 200; `resolved_at` set; `ttr_seconds` computed | Integration |
| INC-TC-16 | Resolved → IDENTIFIED illegal | RESOLVED → IDENTIFIED | 422 `INVALID_TRANSITION` | Unit (edge) |
| INC-TC-17 | Reopen | RESOLVED → INVESTIGATING | 200; `resolved_at` null; `IncidentReopened` published | Integration |
| INC-TC-18 | Non-IC responder changes status | Participant who is not the IC | 403 `NOT_INCIDENT_COMMANDER` | Integration |
| INC-TC-19 | Admin changes status | Admin who isn't a participant | 200 | Integration |
| INC-TC-20 | Resolve without acknowledgement | Never acknowledged; resolve directly from INVESTIGATING | `acknowledged_at == resolved_at` | Integration (edge) |

## Resolve guard (FR-6.4)
| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| INC-TC-21 | Blocked by an open mitigation | 1 OPEN MITIGATION item; resolve | 422 `OPEN_MITIGATIONS`; details list the item | Integration |
| INC-TC-22 | In-progress also blocks | 1 IN_PROGRESS mitigation | 422 | Integration (edge) |
| INC-TC-23 | Follow-ups don't block | 1 OPEN FOLLOW_UP | 200 | Integration (edge) |
| INC-TC-24 | Done or cancelled mitigations don't block | Mitigations DONE and CANCELLED | 200 | Integration |
| INC-TC-25 | Override with reason | Open mitigation; `override=true`, `reason="customer impact over"` | 200; timeline payload has `override=true` and the reason | Integration |
| INC-TC-26 | Override without reason | `override=true`, `reason=""` | 422 | Integration (edge) |

## Severity, services, edits
| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| INC-TC-27 | Change severity | SEV3 → SEV1 | 200; `IncidentSeverityChanged{from:SEV3,to:SEV1}` | Integration |
| INC-TC-28 | Same severity | SEV2 → SEV2 | 422 `NO_OP` | Integration (edge) |
| INC-TC-29 | Severity on a resolved incident | RESOLVED | 422 `INCIDENT_RESOLVED` | Integration (edge) |
| INC-TC-30 | Replace services | `[1] → [1,2]` | 200; event `added=[2]`, `removed=[]` | Integration |
| INC-TC-31 | Services empty on update | `[]` | 422 | Integration (edge) |
| INC-TC-32 | Edit title | IC edits the title | 200; event published | Integration |

## Concurrency
| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| INC-TC-33 | Stale version rejected | Two clients both have v1; A changes status (v2); B changes severity with v1 | B gets 409 `VERSION_CONFLICT` with the current incident in details | Integration (edge) |
| INC-TC-34 | Missing version | Body without `version` | 422 | Integration |

## Acknowledge, metrics, stale
| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| INC-TC-35 | Acknowledge once | Acknowledge twice | First sets `acknowledged_at`; second is 200 and the timestamp is unchanged | Integration (edge) |
| INC-TC-36 | tta and ttr null when missing | Unacknowledged open incident | `tta_seconds=null`, `ttr_seconds=null` | Unit |
| INC-TC-37 | Stale flag for SEV1 | SEV1 open; `last_update_at` 31 minutes ago | `stale_update=true` | Unit (edge) |
| INC-TC-38 | No stale flag for SEV3 | SEV3; 2 hours with no update | `stale_update=false` | Unit (edge) |
| INC-TC-39 | No stale flag when resolved | SEV1 resolved; old update | `false` | Unit (edge) |
| INC-TC-40 | Boundary at exactly 30 minutes | `last_update_at` exactly 30 minutes ago | `false` (strictly greater than) | Unit (edge) |

## List and search
| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| INC-TC-41 | Filter by status and severity | Mixed data | Only matching incidents | Integration |
| INC-TC-42 | Filter by service | `service_id=2` | Incidents linked to service 2 | Integration |
| INC-TC-43 | Date range | `from`/`to` | Inclusive on `declared_at` | Integration |
| INC-TC-44 | from > to | — | 422 | Integration (edge) |
| INC-TC-45 | Search by title | `q=database` | Case-insensitive match | Integration |
| INC-TC-46 | Search by key | `q=INC-0002` | Exactly that incident | Integration (edge) |
| INC-TC-47 | Default sort | — | Newest `declared_at` first | Integration |
| INC-TC-48 | Unknown incident | GET /incidents/9999 | 404 | Integration |
| INC-TC-49 | Title with HTML stored as-is | `<script>alert(1)</script>` | Stored as-is; rendered as escaped text in the UI | Integration + Frontend (edge) |
