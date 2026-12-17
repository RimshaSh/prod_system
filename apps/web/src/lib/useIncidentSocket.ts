import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { API_URL, api, getAccessToken } from "./api";
import type { TimelineEntry } from "./types";

export type ConnectionState = "connected" | "reconnecting" | "offline";

/**
 * Decide what to do with a live message (RT-R5). Pure, so it is unit tested.
 * - "drop": duplicate (seq <= lastSeq)
 * - "apply": next in sequence
 * - "gap": missed events; fetch after lastSeq first
 */
export function classifySeq(lastSeq: number, seq: number): "drop" | "apply" | "gap" {
  if (seq <= lastSeq) return "drop";
  if (seq === lastSeq + 1) return "apply";
  return "gap";
}

/** Merge entries by seq, ascending, without duplicates. */
export function mergeEntries(current: TimelineEntry[], incoming: TimelineEntry[]): TimelineEntry[] {
  const bySeq = new Map(current.map((e) => [e.seq, e]));
  for (const e of incoming) bySeq.set(e.seq, e);
  return [...bySeq.values()].sort((a, b) => a.seq - b.seq);
}

export function backoffDelay(attempt: number): number {
  return Math.min(30_000, 1000 * 2 ** attempt) + Math.floor(Math.random() * 300);
}

export function useIncidentSocket(incidentId: number) {
  const qc = useQueryClient();
  const [state, setState] = useState<ConnectionState>("offline");
  const lastSeq = useRef(0);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let attempt = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let closed = false;
    const key = ["timeline", incidentId];

    const applyEntries = (entries: TimelineEntry[]) => {
      qc.setQueryData<TimelineEntry[]>(key, (cur = []) => mergeEntries(cur, entries));
      const max = entries.reduce((m, e) => Math.max(m, e.seq), lastSeq.current);
      lastSeq.current = max;
      // Anything else on the page may have changed too.
      for (const k of ["incident", "updates", "participants", "actions"]) {
        qc.invalidateQueries({ queryKey: [k, incidentId] });
      }
    };

    const catchUp = async () => {
      const missed = await api<TimelineEntry[]>(
        `/api/v1/incidents/${incidentId}/timeline?after_seq=${lastSeq.current}`,
      );
      if (missed.length) applyEntries(missed);
    };

    const connect = () => {
      const base = API_URL.replace(/^http/, "ws");
      ws = new WebSocket(`${base}/ws/incidents/${incidentId}?token=${getAccessToken() ?? ""}`);
      ws.onopen = () => {
        attempt = 0;
        setState("connected");
        const cached = qc.getQueryData<TimelineEntry[]>(key) ?? [];
        lastSeq.current = cached.reduce((m, e) => Math.max(m, e.seq), lastSeq.current);
        catchUp().catch(() => undefined);
      };
      ws.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.kind === "ping") {
          ws?.send(JSON.stringify({ kind: "pong" }));
          return;
        }
        if (msg.kind !== "timeline") return;
        const action = classifySeq(lastSeq.current, msg.seq);
        if (action === "apply") applyEntries([msg as TimelineEntry]);
        else if (action === "gap") catchUp().catch(() => undefined);
      };
      ws.onclose = () => {
        if (closed) return;
        setState("reconnecting");
        timer = setTimeout(connect, backoffDelay(attempt++));
      };
    };

    connect();
    return () => {
      closed = true;
      if (timer) clearTimeout(timer);
      ws?.close();
      setState("offline");
    };
  }, [incidentId, qc]);

  return state;
}
