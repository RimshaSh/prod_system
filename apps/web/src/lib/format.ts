import type { Health, IncidentStatus, Severity } from "./types";

/** DSH-TC-17: 3900 -> "1h 05m", null -> "—". */
export function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return "—";
  const s = Math.max(0, Math.round(seconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (h > 0) return `${h}h ${String(m).padStart(2, "0")}m`;
  if (m > 0) return `${m}m`;
  return `${s}s`;
}

export function formatTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString();
}

export function isOverdue(due: string | null, status: string): boolean {
  if (!due || status === "DONE" || status === "CANCELLED") return false;
  return due < new Date().toISOString().slice(0, 10);
}

export const severityClass: Record<Severity, string> = {
  SEV1: "bg-red-700 text-white",
  SEV2: "bg-orange-600 text-white",
  SEV3: "bg-yellow-500 text-black",
  SEV4: "bg-blue-600 text-white",
};

export const statusClass: Record<IncidentStatus, string> = {
  INVESTIGATING: "bg-red-100 text-red-800",
  IDENTIFIED: "bg-orange-100 text-orange-800",
  MONITORING: "bg-blue-100 text-blue-800",
  RESOLVED: "bg-green-100 text-green-800",
};

export const healthClass: Record<Health, string> = {
  OPERATIONAL: "bg-green-100 text-green-800",
  DEGRADED: "bg-yellow-100 text-yellow-800",
  PARTIAL_OUTAGE: "bg-orange-100 text-orange-800",
  MAJOR_OUTAGE: "bg-red-100 text-red-800",
};

export const healthRank: Record<Health, number> = {
  OPERATIONAL: 0,
  DEGRADED: 1,
  PARTIAL_OUTAGE: 2,
  MAJOR_OUTAGE: 3,
};

export const severityRank: Record<Severity, number> = { SEV1: 1, SEV2: 2, SEV3: 3, SEV4: 4 };

export function describeEntry(type: string, p: Record<string, unknown>): string {
  switch (type) {
    case "INCIDENT_DECLARED":
      return `Declared incident (${p.severity})`;
    case "STATUS_CHANGED":
      return `Status ${p.from} → ${p.to}${p.override ? ` (override: ${p.reason})` : ""}`;
    case "INCIDENT_REOPENED":
      return "Reopened the incident";
    case "SEVERITY_CHANGED":
      return `Severity ${p.from} → ${p.to}`;
    case "SERVICES_CHANGED":
      return "Changed affected services";
    case "INCIDENT_EDITED":
      return `Edited ${p.field}`;
    case "INCIDENT_ACKNOWLEDGED":
      return "Acknowledged the incident";
    case "PARTICIPANT_JOINED":
      return `${p.user_name} joined as ${p.role}`;
    case "PARTICIPANT_LEFT":
      return `${p.user_name} ${p.removed ? "was removed" : "left"}`;
    case "PARTICIPANT_ROLE_CHANGED":
      return `${p.user_name}: ${p.from} → ${p.to}`;
    case "COMMANDER_CHANGED":
      return `${p.to_user_name} is now Incident Commander`;
    case "STATUS_UPDATE_POSTED":
      return `Posted ${String(p.visibility).toLowerCase()} update: ${p.message}`;
    case "NOTE":
      return String(p.message);
    case "NOTE_DELETED":
      return "Deleted a note";
    default:
      if (type.startsWith("ACTION_ITEM")) return `Action item “${p.title}” ${type.slice(12).toLowerCase().replace("_", " ")}`;
      return type;
  }
}
