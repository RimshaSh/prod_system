# Test Cases: postmortems

| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| PM-TC-01 | Create on a resolved incident | Resolved; participant creates | 201; DRAFT; summary and impact pre-filled | Integration |
| PM-TC-02 | Create on an open incident | MONITORING | 422 `INCIDENT_NOT_RESOLVED` | Integration (edge) |
| PM-TC-03 | Duplicate create | Create twice | Second call 409 `POSTMORTEM_EXISTS` | Integration (edge) |
| PM-TC-04 | Past participant can create | B joined and later left | 201 | Integration (edge) |
| PM-TC-05 | Uninvolved responder cannot create | — | 403 | Integration |
| PM-TC-06 | Pre-fill impact window | `declared_at` 10:00, `resolved_at` 11:30 | Impact contains "1h 30m" and the services | Unit |
| PM-TC-07 | Edit draft | Author edits `root_cause` | 200; version + 1 | Integration |
| PM-TC-08 | Edit version conflict | Stale version | 409 | Integration (edge) |
| PM-TC-09 | Submit incomplete | Blank `root_cause` | 422 `INCOMPLETE_POSTMORTEM`; details `["root_cause"]` | Integration (edge) |
| PM-TC-10 | Submit whitespace-only field | `root_cause="   "` | 422 | Integration (edge) |
| PM-TC-11 | Submit complete | — | IN_REVIEW | Integration |
| PM-TC-12 | Publish | IC publishes | PUBLISHED; `published_at` set | Integration |
| PM-TC-13 | Author (not the IC) cannot publish | — | 403 | Integration |
| PM-TC-14 | Publish from DRAFT | — | 422 `INVALID_TRANSITION` | Integration (edge) |
| PM-TC-15 | Return to draft | IN_REVIEW → DRAFT | 200 | Integration |
| PM-TC-16 | Edit a published postmortem | — | 422 `POSTMORTEM_PUBLISHED` | Integration (edge) |
| PM-TC-17 | Reopen sends it back to draft | Published; incident reopened | Postmortem DRAFT; `published_at` null; content kept | Integration (edge) |
| PM-TC-18 | Viewer can't see a draft | Viewer GET | 404 | Integration |
| PM-TC-19 | Viewer sees a published one | — | 200 | Integration |
| PM-TC-20 | Viewer list | 1 draft and 1 published | Only the published one | Integration |
| PM-TC-21 | Live timeline | Note added after the postmortem was created | GET includes the new note (for non-viewers) | Integration (edge) |
| PM-TC-22 | Action items section | Follow-ups: 1 DONE, 1 OPEN | Both listed; `[x]` and `[ ]` in the export | Integration |
| PM-TC-23 | Export Markdown | Full postmortem | `text/markdown`; filename `INC-0001-postmortem.md`; sections in order | Integration |
| PM-TC-24 | Export excludes deleted notes | — | Not in the output | Integration (edge) |
| PM-TC-25 | Export visibility for a viewer | Draft | 404 | Integration (edge) |
| PM-TC-26 | Field too long | 20,001 characters | 422 | Integration (edge) |
| PM-TC-27 | Script tag sanitized | `root_cause` contains `<script>` | Rendered preview has no script element | Frontend (edge) |
