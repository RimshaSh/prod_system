import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import type { Incident, Service, Severity } from "../lib/types";
import { btn, btnLight, ErrorText, input } from "./ui";

export default function DeclareIncidentModal({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const services = useQuery({ queryKey: ["services"], queryFn: () => api<Service[]>("/api/v1/services") });
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [severity, setSeverity] = useState<Severity>("SEV2");
  const [serviceIds, setServiceIds] = useState<number[]>([]);

  const declare = useMutation({
    mutationFn: () =>
      api<Incident>("/api/v1/incidents", {
        method: "POST",
        json: { title, description, severity, service_ids: serviceIds },
      }),
    onSuccess: (inc) => {
      qc.invalidateQueries();
      onClose();
      navigate(`/incidents/${inc.id}`);
    },
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    declare.mutate();
  };
  const toggle = (id: number) =>
    setServiceIds((ids) => (ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id]));

  return (
    <div role="dialog" aria-label="Declare incident" className="fixed inset-0 z-10 flex items-center justify-center bg-black/40">
      <form onSubmit={submit} className="w-full max-w-lg space-y-3 rounded-lg bg-white p-6 shadow-xl">
        <h2 className="text-lg font-semibold">Declare incident</h2>
        <label className="block text-sm">
          Title
          <input className={input} value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} required />
        </label>
        <label className="block text-sm">
          Description
          <textarea className={input} value={description} onChange={(e) => setDescription(e.target.value)} rows={3} />
        </label>
        <label className="block text-sm">
          Severity
          <select className={input} value={severity} onChange={(e) => setSeverity(e.target.value as Severity)}>
            <option value="SEV1">SEV1 – critical outage</option>
            <option value="SEV2">SEV2 – major degradation</option>
            <option value="SEV3">SEV3 – minor, workaround exists</option>
            <option value="SEV4">SEV4 – low impact</option>
          </select>
        </label>
        <fieldset className="text-sm">
          <legend>Affected services</legend>
          <div className="mt-1 flex max-h-40 flex-wrap gap-2 overflow-auto">
            {services.data?.map((s) => (
              <label key={s.id} className="flex items-center gap-1 rounded border px-2 py-1">
                <input type="checkbox" checked={serviceIds.includes(s.id)} onChange={() => toggle(s.id)} />
                {s.name}
              </label>
            ))}
            {services.data?.length === 0 && <span className="text-slate-500">No services yet. Ask an admin to add one.</span>}
          </div>
        </fieldset>
        <ErrorText error={declare.error} />
        <div className="flex justify-end gap-2">
          <button type="button" className={btnLight} onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className={btn} disabled={!title.trim() || serviceIds.length === 0 || declare.isPending}>
            Declare
          </button>
        </div>
      </form>
    </div>
  );
}
