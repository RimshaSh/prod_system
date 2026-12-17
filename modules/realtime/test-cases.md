# Test Cases: realtime

| ID | Title | Setup / Input | Expected | Type |
|---|---|---|---|---|
| RT-TC-01 | Connect with a valid token | Responder token; existing incident | Connection accepted | Integration |
| RT-TC-02 | Connect without a token | — | Closed with 4401 | Integration |
| RT-TC-03 | Expired token | — | 4401 | Integration (edge) |
| RT-TC-04 | Inactive user | — | 4401 | Integration (edge) |
| RT-TC-05 | Unknown incident | id 9999 | 4404 | Integration (edge) |
| RT-TC-06 | Receive a status change | Connected; IC changes status through REST | Client receives `kind=timeline`, `type=STATUS_CHANGED`, with the correct seq | Integration |
| RT-TC-07 | Room isolation | Client on incident A; change made on B | Client receives nothing | Integration (edge) |
| RT-TC-08 | Viewer filtering | Viewer connected; internal update posted, then a public one | Viewer gets only the public one | Integration (edge) |
| RT-TC-09 | Responder gets internal | Same | Both received | Integration |
| RT-TC-10 | Rolled back change not broadcast | Mutation fails after publishing | No message received | Integration (edge) |
| RT-TC-11 | Dead socket isolation | 2 clients; one socket's send raises | Other client still receives; dead one removed | Unit (edge) |
| RT-TC-12 | Broadcast failure doesn't fail the request | Broadcaster raises | REST call still returns 200 | Unit (edge) |
| RT-TC-13 | Global feed | Connected to `/ws/global`; incident declared | `incident_changed` received | Integration |
| RT-TC-14 | Heartbeat ping | Wait 25 s (time mocked) | ping received | Unit |
| RT-TC-15 | Idle timeout | No pong for 60 s (time mocked) | Server closes the connection | Unit (edge) |
| RT-TC-16 | Client gap fill | `lastSeq=3`; receives seq 6 | Client fetches `after_seq=3` and applies 4, 5, 6 in order | Frontend (edge) |
| RT-TC-17 | Client duplicate drop | `lastSeq=5`; receives seq 5 | Ignored | Frontend (edge) |
| RT-TC-18 | Client reconnect backoff | Socket closes | Retries at about 1, 2, 4 s; state "reconnecting" | Frontend (edge) |
| RT-TC-19 | Replay after reconnect | Missed 2 events while offline | After reconnect the timeline shows both | Frontend (edge) |
| RT-TC-20 | Latency | Mutation → message received | < 2 s (local) | Integration (perf) |
