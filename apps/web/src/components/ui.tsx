import type { ReactNode } from "react";
import { healthClass, severityClass, statusClass } from "../lib/format";
import type { Health, IncidentStatus, Severity } from "../lib/types";

export function SeverityBadge({ severity }: { severity: Severity }) {
  return <span className={`rounded px-2 py-0.5 text-xs font-bold ${severityClass[severity]}`}>{severity}</span>;
}

export function StatusBadge({ status }: { status: IncidentStatus }) {
  return <span className={`rounded px-2 py-0.5 text-xs font-medium ${statusClass[status]}`}>{status}</span>;
}

export function HealthBadge({ health }: { health: Health }) {
  return (
    <span className={`rounded px-2 py-0.5 text-xs font-medium ${healthClass[health]}`}>
      {health.replace("_", " ")}
    </span>
  );
}

export function Card({ title, children, actions }: { title?: string; children: ReactNode; actions?: ReactNode }) {
  return (
    <section className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      {(title || actions) && (
        <div className="mb-3 flex items-center justify-between">
          {title && <h2 className="font-semibold text-slate-800">{title}</h2>}
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

export function ErrorText({ error }: { error: unknown }) {
  if (!error) return null;
  const msg = error instanceof Error ? error.message : String(error);
  return (
    <p role="alert" className="text-sm text-red-700">
      {msg}
    </p>
  );
}

export const btn = "rounded bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-50";
export const btnLight = "rounded border border-slate-300 bg-white px-3 py-1.5 text-sm hover:bg-slate-100 disabled:opacity-50";
export const input = "w-full rounded border border-slate-300 px-2 py-1.5 text-sm";
