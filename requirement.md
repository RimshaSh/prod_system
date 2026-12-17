# Requirements — Production Incident Management System

**Status:** Approved (2026-12-17)
**Date:** 2026-12-17

---

## 1. Problem Statement

When a production system goes down, engineering teams need to:

1. **Coordinate people:** who is responding and who owns what.
2. **Understand what's broken:** which services are affected, how badly, and since when.
3. **Communicate updates:** to responders and to stakeholders.
4. **Track actions:** what has been done, what is in progress, and who owns each task.
5. **Document what happened:** a timeline and a postmortem afterwards.

Today this work is spread across chat threads, spreadsheets and memory. Context gets lost, updates are inconsistent, and postmortems get written from incomplete information.

## 2. Goal

Build one web application where an incident is **declared, coordinated, communicated, resolved and documented** in a single place. The application keeps an automatic, trustworthy timeline as a side effect of the work.

## 3. Users & Roles

| Role | Description | Key permissions |
|---|---|---|
| **Admin** | Manages the platform | Manage users, services and teams; all Responder permissions |
| **Responder** (Engineer) | Works on incidents | Declare incidents, join incidents, update status, add notes, manage action items, write postmortems |
| **Viewer** (Stakeholder) | Wants to stay informed (support, management) | Read-only access to incidents, status updates and postmortems |

**Incident roles** are assigned for each incident, separate from the platform roles above:

| Incident role | Responsibility |
|---|---|
| **Incident Commander (IC)** | Owns the incident, makes decisions, assigns roles. Exactly one at a time. |
| **Communications Lead** | Posts stakeholder updates |
| **Responder** | Investigates and carries out action items |

## 4. Functional Requirements

### FR-1 Authentication & User Management
- FR-1.1 Users can register and log in with email and password.
- FR-1.2 Sessions use tokens and expire.
- FR-1.3 Admins can change a user's platform role and deactivate users.
- FR-1.4 Deactivated users cannot log in and cannot be assigned to incidents.

### FR-2 Service Catalog (what can break)
- FR-2.1 Admins can create, update and archive **services** (name, description, owning team, tier/criticality).
- FR-2.2 Every user can see each service's current health: *Operational / Degraded / Partial Outage / Major Outage*.
- FR-2.3 A service's health comes from the open incidents that affect it: the highest-severity open incident sets the status.
- FR-2.4 Service names are unique among non-archived services.

### FR-3 Incident Lifecycle
- FR-3.1 Any Responder can **declare an incident** with: title (required), description, severity (SEV1–SEV4), and the affected services (at least one).
- FR-3.2 The person who declares the incident becomes the IC by default.
- FR-3.3 Incident statuses: `Investigating → Identified → Monitoring → Resolved`. An incident can be reopened from `Resolved` back to `Investigating`.
- FR-3.4 Only the IC or an Admin can change severity, change status or resolve the incident.
- FR-3.5 Every incident gets a readable ID (for example `INC-0042`).
- FR-3.6 The system records declared, acknowledged and resolved timestamps, and computes time-to-acknowledge and time-to-resolve.
- FR-3.7 The incident list can be filtered by status, severity, service and date range, and searched by title.
- FR-3.8 Severity definitions:
  - **SEV1:** critical, customer-facing outage of a core service
  - **SEV2:** major degradation or a partial outage
  - **SEV3:** minor impact, with a workaround available
  - **SEV4:** cosmetic issue, or a low-impact internal problem

### FR-4 People Coordination
- FR-4.1 Responders can join or leave an incident.
- FR-4.2 The IC can assign or reassign incident roles (IC, Comms Lead, Responder).
- FR-4.3 There is always exactly one IC. Handing over IC is a single atomic action.
- FR-4.4 The incident page shows who is involved and in which role.

### FR-5 Communication / Status Updates
- FR-5.1 The IC or Comms Lead can post **status updates**. Each update has a message, carries the current status, and is internal or public (visible to stakeholders).
- FR-5.2 Viewers see only public updates.
- FR-5.3 Open incident pages refresh in **real time**: new updates, status changes and action items appear without reloading.
- FR-5.4 A banner reminds the team when no update has been posted for N minutes (default 30 for SEV1/SEV2).

### FR-6 Action Items
- FR-6.1 Participants can create **action items** on an incident: title, assignee, due date, and a type (*mitigation* during the incident, or *follow-up* after it).
- FR-6.2 Action item statuses: `Open → In Progress → Done`, or `Cancelled`.
- FR-6.3 Users can see the action items assigned to them across all incidents ("My Actions").
- FR-6.4 An incident cannot be marked Resolved while **mitigation** action items are still open, unless the IC explicitly overrides this. Follow-up items can stay open.

### FR-7 Timeline (automatic audit log)
- FR-7.1 Every significant event is recorded automatically and in order: status or severity changes, role changes, people joining, updates posted, action item changes.
- FR-7.2 Responders can add manual timeline notes, such as "Rolled back deploy v1.2.3".
- FR-7.3 Timeline entries cannot be changed. Manual notes can be soft-deleted by their author, and the deletion itself is recorded.

### FR-8 Postmortem (document what happened)
- FR-8.1 Once an incident is Resolved, users can create a **postmortem**. It is pre-filled with the incident summary, the impact window, the affected services and the full timeline.
- FR-8.2 Postmortem sections: Summary, Impact, Root Cause, Timeline (generated automatically), What went well, What went wrong, Action items (linked to the incident's follow-up items).
- FR-8.3 Postmortem statuses: `Draft → In Review → Published`. Only published postmortems are visible to Viewers.
- FR-8.4 The postmortem can be exported as Markdown.

### FR-9 Dashboard
- FR-9.1 The home dashboard shows active incidents (ordered by severity), service health and my open action items.
- FR-9.2 Basic metrics: incident count by severity over the last 30 days, mean time to acknowledge (MTTA) and mean time to resolve (MTTR).

## 5. Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-1 | **Reliability:** the application must stay usable during an incident. Keep it simple, with few external dependencies. |
| NFR-2 | **Performance:** API p95 under 300 ms at the expected load (fewer than 100 concurrent users). Real-time events arrive in under 2 s. |
| NFR-3 | **Security:** passwords are hashed (bcrypt or argon2), role-based access control is enforced on the server, inputs are validated, and there are no secrets in the repo. |
| NFR-4 | **Auditability:** the timeline is append-only, and every change records the user who made it. |
| NFR-5 | **Testability:** each module has unit and integration tests based on its test-cases.md. |
| NFR-6 | **Usability:** declaring an incident takes 3 clicks or fewer from the dashboard. The layout works on laptop and tablet screens. |
| NFR-7 | **Maintainability:** modular codebase with one folder per module, and a spec.md and test-cases.md for each module. |
| NFR-8 | **Portability:** the application runs locally with a single command (for example Docker Compose). |

## 6. Key Edge Cases (to be expanded per module)

- Two people resolve or update the same incident at the same moment. Handled with optimistic concurrency (version check).
- The IC is deactivated during an incident. An Admin must reassign the IC, and the dashboard flags the incident.
- The same service is affected by several open incidents. Its health reflects the most severe one.
- A resolved incident is reopened. The resolved timestamp is cleared, the reopen is recorded on the timeline, and the postmortem goes back to Draft if one exists.
- An incident is declared with an archived service. The request is rejected.
- Someone tries to change severity on a Resolved incident. The request is rejected.
- Real-time connection drops. The client reconnects and fetches the events it missed.
- Very long input or HTML/script injection in notes or updates. Length limits are enforced and output is sanitized.
- An action item is assigned to a user who is not a participant. That user is added to the incident as a Responder automatically.

## 7. Out of Scope (v1)

- Paging and on-call scheduling (PagerDuty or Opsgenie-style escalation)
- Integrations: Slack/Teams bots, email or SMS notifications, monitoring webhooks (Datadog, Prometheus alerts)
- SSO / OAuth
- Public status page hosted on a separate domain
- Multi-tenancy (multiple organizations)

These are possible v2 items. The design should keep them easy to add, for example through an internal event bus that future notifiers can subscribe to.

## 8. Assumptions

- A single organization uses the application internally.
- The expected scale is small to medium: tens of services and hundreds of incidents per year.
- English only. All timestamps are stored in UTC and displayed in the user's local time.

## 9. Decisions (resolved at approval)

1. **Integrations:** Slack, email and paging are out of v1. The internal event bus keeps them easy to add later.
2. **Authentication:** built-in email/password. SSO is a v2 item.
3. **Viewer access:** stakeholders log in with the read-only Viewer role. There is no public status page in v1.
4. **Resolve guard (FR-6.4):** open mitigation items block resolving the incident. The IC can override, and the override is recorded on the timeline.
