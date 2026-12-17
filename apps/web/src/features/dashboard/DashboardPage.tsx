import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { formatDuration, healthRank, isOverdue, severityRank } from "../../lib/format";
import type { ActionItem, Incident, Page, Service } from "../../lib/types";
import DeclareIncidentModal from "../../components/DeclareIncidentModal";
import { btn, Card, HealthBadge, SeverityBadge, StatusBadge } from "../../components/ui";

const OPEN = "status=INVESTIGATING&status=IDENTIFIED&status=MONITORING";

function mean(values: (number | null)[]): number | null {
  const v = values.filter((x): x is number => x !== null);
  return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [declaring, setDeclaring] = useState(false);
  const refetchInterval = 30_000;
  const active = useQuery({
    queryKey: ["incidents", "active"],
    queryFn: () => api<Page<Incident>>(`/api/v1/incidents?${OPEN}&page_size=100`),
    refetchInterval,
  });
  const recent = useQuery({
    queryKey: ["incidents", "recent"],
    queryFn: () => {
      const from = new Date(Date.now() - 30 * 86400_000).toISOString();
      return api<Page<Incident>>(`/api/v1/incidents?from=${encodeURIComponent(from)}&page_size=100`);
    },
    refetchInterval,
  });
  const services = useQuery({ queryKey: ["services"], queryFn: () => api<Service[]>("/api/v1/services"), refetchInterval });
  const mine = useQuery({
    queryKey: ["my-actions"],
    queryFn: () => api<ActionItem[]>("/api/v1/me/action-items"),
    enabled: user?.role !== "VIEWER",
  });

  const activeSorted = [...(active.data?.items ?? [])].sort(
    (a, b) => severityRank[a.severity] - severityRank[b.severity] || a.declared_at.localeCompare(b.declared_at),
  );
  const recentItems = recent.data?.items ?? [];
  const bySev = (["SEV1", "SEV2", "SEV3", "SEV4"] as const).map((s) => ({
    s,
    n: recentItems.filter((i) => i.severity === s).length,
  }));
  const maxSev = Math.max(1, ...bySev.map((x) => x.n));
  const svc = [...(services.data ?? [])].sort((a, b) => healthRank[b.health] - healthRank[a.health] || a.name.localeCompare(b.name));

  const tiles = [
    { label: "Open incidents", value: String(activeSorted.length) },
    { label: "SEV1 open", value: String(activeSorted.filter((i) => i.severity === "SEV1").length) },
    { label: "MTTA (30d)", value: formatDuration(mean(recentItems.map((i) => i.tta_seconds))) },
    { label: "MTTR (30d)", value: formatDuration(mean(recentItems.filter((i) => i.status === "RESOLVED").map((i) => i.ttr_seconds))) },
  ];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Dashboard</h1>
        {user?.role !== "VIEWER" && (
          <button className={`${btn} bg-red-700 hover:bg-red-600`} onClick={() => setDeclaring(true)}>
            Declare Incident
          </button>
        )}
      </div>
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {tiles.map((t) => (
          <div key={t.label} className="rounded-lg border bg-white p-4">
            <div className="text-sm text-slate-500">{t.label}</div>
            <div className="text-2xl font-semibold">{t.value}</div>
          </div>
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <Card title="Active incidents">
            {activeSorted.length === 0 ? (
              <p className="text-sm text-slate-500">No active incidents. 🎉</p>
            ) : (
              <ul className="divide-y">
                {activeSorted.map((i) => (
                  <li key={i.id} className="flex flex-wrap items-center gap-2 py-2">
                    <SeverityBadge severity={i.severity} />
                    <Link to={`/incidents/${i.id}`} className="font-medium text-blue-800 hover:underline">
                      {i.key} {i.title}
                    </Link>
                    <StatusBadge status={i.status} />
                    <span className="text-xs text-slate-500">IC: {i.commander?.name ?? "—"}</span>
                    {i.stale_update && <span className="rounded bg-yellow-100 px-1 text-xs text-yellow-800">stale</span>}
                    {i.ic_unavailable && <span className="rounded bg-red-100 px-1 text-xs text-red-800">IC unavailable</span>}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
        <Card title="Incidents by severity (30d)">
          <div className="space-y-2">
            {bySev.map(({ s, n }) => (
              <div key={s} className="flex items-center gap-2 text-sm">
                <span className="w-10">{s}</span>
                <div className="h-3 rounded bg-slate-700" style={{ width: `${(n / maxSev) * 100}%`, minWidth: n ? 4 : 0 }} />
                <span>{n}</span>
              </div>
            ))}
          </div>
        </Card>
        <div className="lg:col-span-2">
          <Card title="Service health">
            <div className="grid gap-2 sm:grid-cols-2">
              {svc.map((s) => (
                <div key={s.id} className="flex items-center justify-between rounded border px-3 py-2 text-sm">
                  <span>{s.name}</span>
                  <HealthBadge health={s.health} />
                </div>
              ))}
            </div>
          </Card>
        </div>
        {user?.role !== "VIEWER" && (
          <Card title="My action items">
            <ul className="space-y-1 text-sm">
              {(mine.data ?? []).slice(0, 10).map((a) => (
                <li key={a.id}>
                  <Link to={`/incidents/${a.incident_id}`} className="hover:underline">
                    {a.title}
                  </Link>{" "}
                  {isOverdue(a.due_date, a.status) && <span className="text-red-700">Overdue</span>}
                </li>
              ))}
              {mine.data?.length === 0 && <li className="text-slate-500">Nothing assigned to you.</li>}
            </ul>
          </Card>
        )}
      </div>
      {declaring && <DeclareIncidentModal onClose={() => setDeclaring(false)} />}
    </div>
  );
}
