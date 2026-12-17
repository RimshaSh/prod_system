import { useState } from "react";
import { useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { describeEntry, formatDuration, formatTime, isOverdue } from "../../lib/format";
import { useIncidentSocket } from "../../lib/useIncidentSocket";
import type {
  ActionItem, ActionStatus, ActionType, Incident, IncidentStatus, Page, Participant, Severity,
  StatusUpdate, TimelineEntry, User, Visibility,
} from "../../lib/types";
import { btn, btnLight, Card, ErrorText, input, SeverityBadge, StatusBadge } from "../../components/ui";

const STATUSES: IncidentStatus[] = ["INVESTIGATING", "IDENTIFIED", "MONITORING", "RESOLVED"];

export function StaleBanner({ incident }: { incident: Incident }) {
  if (!incident.stale_update) return null;
  return (
    <div role="status" className="rounded border border-yellow-300 bg-yellow-50 p-3 text-sm text-yellow-900">
      No update in 30+ minutes. Post a status update.
    </div>
  );
}

export default function IncidentDetailPage() {
  const id = Number(useParams().id);
  const { user } = useAuth();
  const qc = useQueryClient();
  const connection = useIncidentSocket(id);

  const incident = useQuery({ queryKey: ["incident", id], queryFn: () => api<Incident>(`/api/v1/incidents/${id}`) });
  const participants = useQuery({ queryKey: ["participants", id], queryFn: () => api<Participant[]>(`/api/v1/incidents/${id}/participants`) });
  const updates = useQuery({ queryKey: ["updates", id], queryFn: () => api<Page<StatusUpdate>>(`/api/v1/incidents/${id}/updates?page_size=50`) });
  const actions = useQuery({ queryKey: ["actions", id], queryFn: () => api<ActionItem[]>(`/api/v1/incidents/${id}/action-items`) });
  const timeline = useQuery({ queryKey: ["timeline", id], queryFn: () => api<TimelineEntry[]>(`/api/v1/incidents/${id}/timeline?limit=500`) });

  const [error, setError] = useState<unknown>(null);
  const refresh = () => {
    for (const k of ["incident", "participants", "updates", "actions", "timeline"]) qc.invalidateQueries({ queryKey: [k, id] });
    qc.invalidateQueries({ queryKey: ["incidents"] });
  };
  const run = useMutation({
    mutationFn: (fn: () => Promise<unknown>) => fn(),
    onSuccess: () => { setError(null); refresh(); },
    onError: (e) => {
      if (e instanceof ApiError && e.code === "VERSION_CONFLICT") {
        setError(new Error("This incident was changed by someone else. Reloaded the latest version."));
        refresh();
      } else setError(e);
    },
  });

  const inc = incident.data;
  if (incident.isError) return <ErrorText error={incident.error} />;
  if (!inc || !user) return <p>Loading…</p>;

  const parts = participants.data ?? [];
  const myRole = parts.find((p) => p.user.id === user.id)?.role;
  const isAdmin = user.role === "ADMIN";
  const canCommand = isAdmin || myRole === "IC";
  const canPost = isAdmin || myRole === "IC" || myRole === "COMMS_LEAD";
  const isResponder = user.role !== "VIEWER";
  const resolved = inc.status === "RESOLVED";

  const patch = (path: string, json: object) =>
    run.mutate(() => api(`/api/v1/incidents/${id}${path}`, { method: "PATCH", json: { ...json, version: inc.version } }));

  const changeStatus = (status: IncidentStatus) => {
    if (status !== "RESOLVED") return patch("/status", { status });
    run.mutate(async () => {
      try {
        await api(`/api/v1/incidents/${id}/status`, { method: "PATCH", json: { status, version: inc.version } });
      } catch (e) {
        if (e instanceof ApiError && e.code === "OPEN_MITIGATIONS") {
          const reason = window.prompt("Open mitigation items exist. Enter a reason to override and resolve anyway:");
          if (!reason) throw e;
          await api(`/api/v1/incidents/${id}/status`, {
            method: "PATCH",
            json: { status, version: inc.version, override_open_mitigations: true, reason },
          });
        } else throw e;
      }
    });
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <SeverityBadge severity={inc.severity} />
        <h1 className="text-2xl font-semibold">{inc.key} {inc.title}</h1>
        <StatusBadge status={inc.status} />
        <span className="ml-auto text-xs text-slate-500">live: {connection}</span>
      </div>
      <StaleBanner incident={inc} />
      {inc.ic_unavailable && <div className="rounded bg-red-50 p-3 text-sm text-red-800">The Incident Commander is unavailable. An admin must hand over IC.</div>}
      <ErrorText error={error} />

      <Card>
        <div className="grid gap-3 text-sm md:grid-cols-4">
          <div><div className="text-slate-500">Commander</div>{inc.commander?.name ?? "—"}</div>
          <div><div className="text-slate-500">Services</div>{inc.services.map((s) => s.name).join(", ")}</div>
          <div><div className="text-slate-500">Declared</div>{formatTime(inc.declared_at)}</div>
          <div><div className="text-slate-500">TTA / TTR</div>{formatDuration(inc.tta_seconds)} / {formatDuration(inc.ttr_seconds)}</div>
        </div>
        {inc.description && <p className="mt-3 whitespace-pre-wrap text-sm">{inc.description}</p>}
        {canCommand && (
          <div className="mt-4 flex flex-wrap items-center gap-2 text-sm">
            <span>Status:</span>
            {STATUSES.filter((s) => s !== inc.status && (!resolved || s === "INVESTIGATING")).map((s) => (
              <button key={s} className={btnLight} onClick={() => changeStatus(s)} disabled={run.isPending}>
                {resolved ? "Reopen" : s}
              </button>
            ))}
            {!resolved && (
              <>
                <span className="ml-4">Severity:</span>
                <select aria-label="Severity" className={`${input} w-24`} value={inc.severity} onChange={(e) => patch("/severity", { severity: e.target.value as Severity })}>
                  {["SEV1", "SEV2", "SEV3", "SEV4"].map((s) => <option key={s}>{s}</option>)}
                </select>
              </>
            )}
          </div>
        )}
        {isResponder && !inc.acknowledged_at && myRole && (
          <button className={`${btnLight} mt-3`} onClick={() => run.mutate(() => api(`/api/v1/incidents/${id}/acknowledge`, { method: "POST" }))}>
            Acknowledge
          </button>
        )}
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <UpdatesPanel id={id} updates={updates.data?.items ?? []} canPost={canPost} run={run.mutate} />
          <ActionsPanel id={id} items={actions.data ?? []} canCreate={isAdmin || !!myRole} resolved={resolved} run={run.mutate} />
          <TimelinePanel id={id} entries={timeline.data ?? []} me={user} canNote={isAdmin || !!myRole} run={run.mutate} />
        </div>
        <ParticipantsPanel id={id} parts={parts} me={user} myRole={myRole} canCommand={canCommand} run={run.mutate} />
      </div>
    </div>
  );
}

type Run = (fn: () => Promise<unknown>) => void;

function UpdatesPanel({ id, updates, canPost, run }: { id: number; updates: StatusUpdate[]; canPost: boolean; run: Run }) {
  const [message, setMessage] = useState("");
  const [visibility, setVisibility] = useState<Visibility>("INTERNAL");
  return (
    <Card title="Status updates">
      {canPost && (
        <form
          className="mb-3 space-y-2"
          onSubmit={(e) => {
            e.preventDefault();
            run(() => api(`/api/v1/incidents/${id}/updates`, { method: "POST", json: { message, visibility } }));
            setMessage("");
          }}
        >
          <textarea className={input} rows={2} placeholder="What's the latest?" value={message} onChange={(e) => setMessage(e.target.value)} maxLength={5000} />
          <div className="flex items-center gap-2">
            <select aria-label="Visibility" className={`${input} w-32`} value={visibility} onChange={(e) => setVisibility(e.target.value as Visibility)}>
              <option>INTERNAL</option>
              <option>PUBLIC</option>
            </select>
            <button className={btn} disabled={!message.trim()}>Post update</button>
          </div>
        </form>
      )}
      <ul className="space-y-2">
        {updates.map((u) => (
          <li key={u.id} className="rounded border p-2 text-sm">
            <div className="mb-1 flex gap-2 text-xs text-slate-500">
              <span className={u.visibility === "PUBLIC" ? "font-semibold text-green-700" : ""}>{u.visibility}</span>
              <span>{u.author.name}</span>
              <span>{formatTime(u.created_at)}</span>
              <span>({u.status_at_post})</span>
            </div>
            <p className="whitespace-pre-wrap">{u.message}</p>
          </li>
        ))}
        {updates.length === 0 && <li className="text-sm text-slate-500">No updates yet.</li>}
      </ul>
    </Card>
  );
}

function ActionsPanel({ id, items, canCreate, resolved, run }: { id: number; items: ActionItem[]; canCreate: boolean; resolved: boolean; run: Run }) {
  const [title, setTitle] = useState("");
  const [type, setType] = useState<ActionType>(resolved ? "FOLLOW_UP" : "MITIGATION");
  const [assignee, setAssignee] = useState<number | "">("");
  const [due, setDue] = useState("");
  const users = useQuery({ queryKey: ["users", "assignable"], queryFn: () => api<Page<User>>("/api/v1/users?is_active=true&page_size=100"), enabled: canCreate });
  const assignable = (users.data?.items ?? []).filter((u) => u.role !== "VIEWER");
  const setStatus = (item: ActionItem, status: ActionStatus) =>
    run(() => api(`/api/v1/action-items/${item.id}/status`, { method: "PATCH", json: { status } }));

  return (
    <Card title="Action items">
      {canCreate && (
        <form
          className="mb-3 flex flex-wrap gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            run(() =>
              api(`/api/v1/incidents/${id}/action-items`, {
                method: "POST",
                json: { title, type, assignee_id: assignee || null, due_date: due || null },
              }),
            );
            setTitle("");
          }}
        >
          <input className={`${input} flex-1`} placeholder="New action item" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} />
          <select aria-label="Type" className={`${input} w-32`} value={type} onChange={(e) => setType(e.target.value as ActionType)}>
            {!resolved && <option value="MITIGATION">Mitigation</option>}
            <option value="FOLLOW_UP">Follow-up</option>
          </select>
          <select aria-label="Assignee" className={`${input} w-36`} value={assignee} onChange={(e) => setAssignee(e.target.value ? Number(e.target.value) : "")}>
            <option value="">Unassigned</option>
            {assignable.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
          </select>
          <input aria-label="Due date" type="date" className={`${input} w-36`} value={due} onChange={(e) => setDue(e.target.value)} />
          <button className={btn} disabled={!title.trim()}>Add</button>
        </form>
      )}
      <table className="w-full text-sm">
        <tbody>
          {items.map((a) => (
            <tr key={a.id} className="border-t">
              <td className="py-1">{a.title}</td>
              <td className="text-xs text-slate-500">{a.type === "MITIGATION" ? "Mitigation" : "Follow-up"}</td>
              <td className="text-xs">{a.assignee ? `${a.assignee.name}${a.assignee.is_active ? "" : " (inactive)"}` : "—"}</td>
              <td className={`text-xs ${isOverdue(a.due_date, a.status) ? "font-semibold text-red-700" : ""}`}>
                {a.due_date ?? ""} {isOverdue(a.due_date, a.status) && "Overdue"}
              </td>
              <td>
                <select aria-label={`Status of ${a.title}`} className="rounded border text-xs" value={a.status} onChange={(e) => setStatus(a, e.target.value as ActionStatus)}>
                  {["OPEN", "IN_PROGRESS", "DONE", "CANCELLED"].map((s) => <option key={s}>{s}</option>)}
                </select>
              </td>
            </tr>
          ))}
          {items.length === 0 && <tr><td className="text-slate-500">No action items.</td></tr>}
        </tbody>
      </table>
    </Card>
  );
}

function TimelinePanel({ id, entries, me, canNote, run }: { id: number; entries: TimelineEntry[]; me: User; canNote: boolean; run: Run }) {
  const [note, setNote] = useState("");
  return (
    <Card title="Timeline">
      {canNote && (
        <form
          className="mb-3 flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            run(() => api(`/api/v1/incidents/${id}/timeline/notes`, { method: "POST", json: { message: note } }));
            setNote("");
          }}
        >
          <input className={input} placeholder="Add a note, e.g. Rolled back deploy v1.2.3" value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} />
          <button className={btn} disabled={!note.trim()}>Add note</button>
        </form>
      )}
      <ol className="space-y-1 border-l-2 border-slate-200 pl-4 text-sm">
        {entries.map((e) => (
          <li key={e.seq} className={e.type === "NOTE" ? "italic" : ""}>
            <span className="mr-2 text-xs text-slate-500">#{e.seq} {formatTime(e.created_at)}</span>
            <span className="font-medium">{e.actor?.name ?? "system"}</span>: {describeEntry(e.type, e.payload)}
            {e.type === "NOTE" && !e.is_deleted && e.actor?.id === me.id && (
              <button
                className="ml-2 text-xs text-red-700"
                onClick={() => run(() => api(`/api/v1/incidents/${id}/timeline/notes/${e.id}`, { method: "DELETE" }))}
              >
                delete
              </button>
            )}
          </li>
        ))}
      </ol>
    </Card>
  );
}

function ParticipantsPanel({ id, parts, me, myRole, canCommand, run }: { id: number; parts: Participant[]; me: User; myRole?: string; canCommand: boolean; run: Run }) {
  const [target, setTarget] = useState<number | "">("");
  const users = useQuery({ queryKey: ["users", "assignable"], queryFn: () => api<Page<User>>("/api/v1/users?is_active=true&page_size=100"), enabled: canCommand });
  const base = `/api/v1/incidents/${id}`;
  return (
    <Card title="People">
      <ul className="space-y-1 text-sm">
        {parts.map((p) => (
          <li key={p.user.id} className="flex items-center justify-between">
            <span>{p.user.name}{!p.user.is_active && " (inactive)"}</span>
            {canCommand && p.role !== "IC" ? (
              <select
                aria-label={`Role of ${p.user.name}`}
                className="rounded border text-xs"
                value={p.role}
                onChange={(e) => run(() => api(`${base}/participants/${p.user.id}`, { method: "PATCH", json: { role: e.target.value } }))}
              >
                <option value="RESPONDER">RESPONDER</option>
                <option value="COMMS_LEAD">COMMS_LEAD</option>
              </select>
            ) : (
              <span className="text-xs font-semibold">{p.role}</span>
            )}
          </li>
        ))}
      </ul>
      {me.role !== "VIEWER" && (
        <div className="mt-3">
          {myRole ? (
            myRole !== "IC" && <button className={btnLight} onClick={() => run(() => api(`${base}/participants/leave`, { method: "POST" }))}>Leave</button>
          ) : (
            <button className={btn} onClick={() => run(() => api(`${base}/participants/join`, { method: "POST" }))}>Join incident</button>
          )}
        </div>
      )}
      {canCommand && (
        <div className="mt-3 flex gap-2">
          <select aria-label="New commander" className={input} value={target} onChange={(e) => setTarget(e.target.value ? Number(e.target.value) : "")}>
            <option value="">Hand over IC to…</option>
            {(users.data?.items ?? []).filter((u) => u.role !== "VIEWER").map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
          </select>
          <button className={btnLight} disabled={!target} onClick={() => run(() => api(`${base}/commander`, { method: "POST", json: { user_id: target } }))}>
            Hand over
          </button>
        </div>
      )}
    </Card>
  );
}
