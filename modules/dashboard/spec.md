# Module Spec: dashboard

**Code:** `apps/api/app/modules/dashboard/`, `apps/web/src/features/dashboard/`
**Requirements:** FR-9.1, FR-9.2, NFR-6

## 1. Purpose
The landing page: what's on fire right now, what is healthy, what I need to do, and how we're trending.

## 2. API (read-only)

| Method | Path | Auth | Response |
|---|---|---|---|
| GET | `/api/v1/dashboard/summary` | any authenticated user | `{active_incidents[], service_health[], my_open_action_items[], counts}` |
| GET | `/api/v1/dashboard/metrics?days=30` | any authenticated user | `{window_days, by_severity{SEV1..SEV4}, mtta_seconds, mttr_seconds, incident_count}` |

## 3. Rules
- **DSH-R1 (active incidents):**
  - all incidents with status ≠ RESOLVED;
  - sorted by severity (SEV1 first), then by `declared_at` with the oldest first;
  - each entry includes key, title, severity, status, IC name, `stale_update` and `ic_unavailable`.
- **DSH-R2 (service health):** all non-archived services with their computed health, sorted worst first and then by name.
- **DSH-R3 (my action items):** the same query as `/me/action-items` (open only), at most 10 items. For Viewers the list is always empty.
- **DSH-R4 (metrics window):**
  - incidents with `declared_at >= now - days`;
  - `days` must be between 1 and 365 (default 30), otherwise 422.
  - `by_severity` always contains all four keys, using 0 for empty ones.
- **DSH-R5 (MTTA):** the mean of `acknowledged_at - declared_at` over incidents in the window **that have `acknowledged_at`**. Null if there are none.
- **DSH-R6 (MTTR):** the mean of `resolved_at - declared_at` over incidents in the window **that are resolved**. Null if there are none. Reopened incidents that are still open are excluded.
- **DSH-R7:** The calculations run as SQL aggregates (a fixed number of queries, never one per incident).
- **DSH-R8:** Viewers get the same data. Active incidents show only public fields, which is already the case for these fields.

## 4. Frontend
- Top row: metric tiles (open incidents, SEV1 open, MTTA, MTTR). Durations are formatted like `1h 05m` and null shows as `—`.
- Active incidents list with severity colour and badges (stale, IC unavailable).
- A prominent **Declare Incident** button (NFR-6).
- A service health grid.
- My action items.
- A small bar chart of incidents by severity over 30 days.
- The page refreshes every 30 seconds, and also immediately when a global realtime event arrives.
