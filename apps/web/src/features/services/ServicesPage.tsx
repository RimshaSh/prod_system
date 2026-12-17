import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import type { Service } from "../../lib/types";
import { btn, btnLight, Card, ErrorText, HealthBadge, input } from "../../components/ui";

export default function ServicesPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const isAdmin = user?.role === "ADMIN";
  const [showArchived, setShowArchived] = useState(false);
  const services = useQuery({
    queryKey: ["services", showArchived],
    queryFn: () => api<Service[]>(`/api/v1/services?include_archived=${showArchived}`),
  });
  const [name, setName] = useState("");
  const [tier, setTier] = useState(2);
  const mutate = useMutation({
    mutationFn: (fn: () => Promise<unknown>) => fn(),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["services"] }),
  });

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Services</h1>
      {isAdmin && (
        <Card title="Add service">
          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              mutate.mutate(() => api("/api/v1/services", { method: "POST", json: { name, tier } }));
              setName("");
            }}
          >
            <input className={input} placeholder="Service name" value={name} onChange={(e) => setName(e.target.value)} maxLength={100} />
            <select aria-label="Tier" className={`${input} w-28`} value={tier} onChange={(e) => setTier(Number(e.target.value))}>
              <option value={1}>Tier 1</option>
              <option value={2}>Tier 2</option>
              <option value={3}>Tier 3</option>
            </select>
            <button className={btn} disabled={!name.trim()}>Add</button>
          </form>
          <ErrorText error={mutate.error} />
        </Card>
      )}
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={showArchived} onChange={(e) => setShowArchived(e.target.checked)} /> Show archived
      </label>
      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
        {services.data?.map((s) => (
          <div key={s.id} className="rounded-lg border bg-white p-4">
            <div className="flex items-center justify-between">
              <span className="font-medium">{s.name}</span>
              <HealthBadge health={s.health} />
            </div>
            <div className="mt-1 text-xs text-slate-500">Tier {s.tier}{s.is_archived && " · archived"}</div>
            {isAdmin && (
              <button
                className={`${btnLight} mt-2 text-xs`}
                onClick={() => mutate.mutate(() => api(`/api/v1/services/${s.id}/${s.is_archived ? "unarchive" : "archive"}`, { method: "POST" }))}
              >
                {s.is_archived ? "Unarchive" : "Archive"}
              </button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
