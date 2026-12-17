import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import type { Page, Role, User } from "../../lib/types";
import { ErrorText, input } from "../../components/ui";

export default function UsersPage() {
  const { user: me } = useAuth();
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const users = useQuery({
    queryKey: ["users", "admin", q],
    queryFn: () => api<Page<User>>(`/api/v1/users?page_size=100${q ? `&q=${encodeURIComponent(q)}` : ""}`),
  });
  const run = useMutation({
    mutationFn: (fn: () => Promise<unknown>) => fn(),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["users"] }),
  });
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Users</h1>
      <input className={`${input} max-w-xs`} placeholder="Search name or email" value={q} onChange={(e) => setQ(e.target.value)} />
      <ErrorText error={run.error} />
      <table className="w-full rounded-lg border bg-white text-sm">
        <thead className="bg-slate-100 text-left">
          <tr><th className="p-2">Name</th><th className="p-2">Email</th><th className="p-2">Role</th><th className="p-2">Active</th></tr>
        </thead>
        <tbody>
          {users.data?.items.map((u) => (
            <tr key={u.id} className="border-t">
              <td className="p-2">{u.name}</td>
              <td className="p-2">{u.email}</td>
              <td className="p-2">
                <select
                  aria-label={`Role of ${u.name}`}
                  className="rounded border"
                  value={u.role}
                  disabled={u.id === me?.id}
                  onChange={(e) => run.mutate(() => api(`/api/v1/users/${u.id}/role`, { method: "PATCH", json: { role: e.target.value as Role } }))}
                >
                  {["ADMIN", "RESPONDER", "VIEWER"].map((r) => <option key={r}>{r}</option>)}
                </select>
              </td>
              <td className="p-2">
                <input
                  type="checkbox"
                  aria-label={`Active ${u.name}`}
                  checked={u.is_active}
                  disabled={u.id === me?.id}
                  onChange={() => run.mutate(() => api(`/api/v1/users/${u.id}/${u.is_active ? "deactivate" : "activate"}`, { method: "POST" }))}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
