import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { isOverdue } from "../../lib/format";
import type { ActionItem, ActionStatus } from "../../lib/types";

export default function MyActionsPage() {
  const qc = useQueryClient();
  const items = useQuery({ queryKey: ["my-actions"], queryFn: () => api<ActionItem[]>("/api/v1/me/action-items") });
  const setStatus = useMutation({
    mutationFn: ({ id, status }: { id: number; status: ActionStatus }) =>
      api(`/api/v1/action-items/${id}/status`, { method: "PATCH", json: { status } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["my-actions"] }),
  });
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">My Actions</h1>
      <table className="w-full rounded-lg border bg-white text-sm">
        <thead className="bg-slate-100 text-left">
          <tr><th className="p-2">Action</th><th className="p-2">Type</th><th className="p-2">Due</th><th className="p-2">Status</th></tr>
        </thead>
        <tbody>
          {items.data?.map((a) => (
            <tr key={a.id} className="border-t">
              <td className="p-2"><Link className="text-blue-800 hover:underline" to={`/incidents/${a.incident_id}`}>{a.title}</Link></td>
              <td className="p-2">{a.type}</td>
              <td className={`p-2 ${isOverdue(a.due_date, a.status) ? "font-semibold text-red-700" : ""}`}>{a.due_date ?? "—"}{isOverdue(a.due_date, a.status) && " Overdue"}</td>
              <td className="p-2">
                <select aria-label={`Status of ${a.title}`} className="rounded border" value={a.status} onChange={(e) => setStatus.mutate({ id: a.id, status: e.target.value as ActionStatus })}>
                  {["OPEN", "IN_PROGRESS", "DONE", "CANCELLED"].map((s) => <option key={s}>{s}</option>)}
                </select>
              </td>
            </tr>
          ))}
          {items.data?.length === 0 && <tr><td colSpan={4} className="p-4 text-center text-slate-500">Nothing assigned to you.</td></tr>}
        </tbody>
      </table>
    </div>
  );
}
