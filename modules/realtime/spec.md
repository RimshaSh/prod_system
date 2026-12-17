# Module Spec: realtime

**Code:** `apps/api/app/modules/realtime/`, `apps/web/src/lib/useIncidentSocket.ts`
**Requirements:** FR-5.3, NFR-2 (event in under 2 s)

## 1. Purpose
Push incident changes to open browser tabs immediately, and let clients recover cleanly from dropped connections.

## 2. Endpoints
| Endpoint | Purpose |
|---|---|
| `WS /ws/incidents/{incident_id}?token=<access JWT>` | Room for one incident: carries its timeline entries as they're committed |
| `WS /ws/global?token=<access JWT>` | Lightweight "something changed" feed for the dashboard and lists |

## 3. Protocol
- **Server → client message:** `{"kind":"timeline", "seq":N, "type":"STATUS_CHANGED", "payload":{...}, "actor":{id,name}, "created_at":"..."}`
- **Global feed:** `{"kind":"incident_changed", "incident_id":N, "type":"..."}`
- **Heartbeat:** the server sends `{"kind":"ping"}` every 25 s, and the client replies with `{"kind":"pong"}`. A client that is silent for more than 60 s is disconnected.
- Clients don't send any data apart from the pong.

## 4. Business Rules
- **RT-R1 (auth):**
  - The token is checked when the connection is accepted. An invalid or expired token, or an inactive user, closes the socket with **code 4401**.
  - An unknown incident closes it with **code 4404**.
- **RT-R2 (filtering):** Viewers receive only entries where `is_public=true`. Responders and admins receive everything. Filtering is done **per connection on the server**.
- **RT-R3 (delivery):**
  - The timeline module's AFTER_COMMIT hook calls `broadcaster.publish(incident_id, entry)`.
  - Events from rolled-back transactions are never broadcast (relies on CORE-TC-14).
- **RT-R4 (failure isolation):** if one socket fails to send, it is removed from the room and the other sockets still receive the message. Broadcasting never raises an error into the request that caused it.
- **RT-R5 (reconnect / gap recovery, client side):**
  - The client tracks `lastSeq`.
  - On reconnect it uses exponential backoff (1 s, 2 s, 4 s … up to 30 s, with jitter).
  - After reconnecting it calls `GET /timeline?after_seq=lastSeq` and merges the results.
  - If a live message's `seq` is more than `lastSeq + 1`, the client fetches the gap.
  - Messages with `seq ≤ lastSeq` are duplicates and are dropped.
- **RT-R6 (token expiry):** an open socket stays connected after the access token expires. The next reconnect uses the refreshed token.
- **RT-R7 (scaling):** the connection manager runs in-process, so v1 supports **one API instance**. The architecture records this limit, and a Redis pub/sub adapter is a v2 item.
- **RT-R8:** A user's role is captured when they connect. If the role changes, it takes effect on reconnect, which is acceptable for v1.

## 5. Frontend hook
`useIncidentSocket(incidentId)`:
- connects to the incident room;
- on each message, updates the TanStack Query caches (timeline, incident, updates, participants, action items);
- exposes `connectionState` (`connected | reconnecting | offline`) for a small indicator in the corner.
