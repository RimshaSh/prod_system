import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { formatTime } from "../../lib/format";
import type { Incident, Page } from "../../lib/types";
import DeclareIncidentModal from "../../components/DeclareIncidentModal";
import { btn, input, SeverityBadge, StatusBadge } from "../../components/ui";

export default function IncidentsPage() {
  const { user } = useAuth();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [severity, setSeverity] = useState("");
  const [page, setPage] = useState(1);
  const [declaring, setDeclaring] = useState(false);

  const params = new URLSearchParams({ page: String(page), page_size: "20" });
  if (q.trim()) params.set("q", q.trim());
  if (status) params.set("status", status);
  if (severity) params.set("severity", severity);

  const list = useQuery({
    queryKey: ["incidents", params.toString()],
    queryFn: () => api<Page<Incident>>(`/api/v1/incidents?${params}`),
  });
  const pages = Math.max(1, Math.ceil((list.data?.total ?? 0) / 20));

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Incidents</h1>
        {user?.role !== "VIEWER" && (
          <button className={`${btn} bg-red-700`} onClick={() => setDeclaring(true)}>
            Declare Incident
          </button>
        )}
      </div>
      <div className="flex flex-wrap gap-2">
        <input className={`${input} max-w-xs`} placeholder="Search title or INC-0001" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        <select className={`${input} max-w-[10rem]`} value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Status filter">
          <option value="">All statuses</option>
          {["INVESTIGATING", "IDENTIFIED", "MONITORING", "RESOLVED"].map((s) => <option key={s}>{s}</option>)}
        </select>
        <select className={`${input} max-w-[10rem]`} value={severity} onChange={(e) => { setSeverity(e.target.value); setPage(1); }} aria-label="Severity filter">
          <option value="">All severities</option>
          {["SEV1", "SEV2", "SEV3", "SEV4"].map((s) => <option key={s}>{s}</option>)}
        </select>
      </div>
      <table className="w-full overflow-hidden rounded-lg border bg-white text-sm">
        <thead className="bg-slate-100 text-left">
          <tr>
            <th className="p-2">Incident</th><th className="p-2">Severity</th><th className="p-2">Status</th>
            <th className="p-2">Services</th><th className="p-2">IC</th><th className="p-2">Declared</th>
          </tr>
        </thead>
        <tbody>
          {list.data?.items.map((i) => (
            <tr key={i.id} className="border-t">
              <td className="p-2"><Link className="text-blue-800 hover:underline" to={`/incidents/${i.id}`}>{i.key} {i.title}</Link></td>
              <td className="p-2"><SeverityBadge severity={i.severity} /></td>
              <td className="p-2"><StatusBadge status={i.status} /></td>
              <td className="p-2">{i.services.map((s) => s.name).join(", ")}</td>
              <td className="p-2">{i.commander?.name ?? "—"}</td>
              <td className="p-2">{formatTime(i.declared_at)}</td>
            </tr>
          ))}
          {list.data?.items.length === 0 && (
            <tr><td colSpan={6} className="p-4 text-center text-slate-500">No incidents found.</td></tr>
          )}
        </tbody>
      </table>
      <div className="flex items-center gap-2 text-sm">
        <button className="underline disabled:opacity-40" disabled={page <= 1} onClick={() => setPage(page - 1)}>Prev</button>
        <span>Page {page} / {pages}</span>
        <button className="underline disabled:opacity-40" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
      </div>
      {declaring && <DeclareIncidentModal onClose={() => setDeclaring(false)} />}
    </div>
  );
}
